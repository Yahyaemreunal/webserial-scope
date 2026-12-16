"""ESP32/Arduino/STM32 seri port telemetri ayrıştırma, istatistik ve simülasyon motoru."""

from __future__ import annotations

import csv
import io
import json
import math
import random
import re
from typing import Any

KV_PAIR_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*(-?\d+(?:\.\d+)?)")


def parse_telemetry_line(line: str, default_time_ms: float = 0.0) -> dict[str, Any]:
    """JSON, anahtar=değer (ch1=2.4,ch2=1.1) veya CSV formatındaki seri port satırını ayrıştırır."""
    raw = line.strip()
    if not raw:
        raise ValueError("Boş telemetri satırı.")

    channels: dict[str, float] = {}
    timestamp_ms = float(default_time_ms)

    if raw.startswith("{") and raw.endswith("}"):
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError("JSON telemetri nesne olmalıdır.")
        for key, val in obj.items():
            if key in ("t", "ts", "time", "ms") and isinstance(val, (int, float)):
                timestamp_ms = float(val)
            elif isinstance(val, (int, float)) and not isinstance(val, bool):
                channels[str(key)] = float(val)
    else:
        kv_matches = KV_PAIR_RE.findall(raw)
        if kv_matches:
            for key, val_str in kv_matches:
                num = float(val_str)
                if key.lower() in ("t", "ts", "time", "ms"):
                    timestamp_ms = num
                else:
                    channels[key] = num
        else:
            parts = [p.strip() for p in re.split(r"[\s,;]+", raw) if p.strip()]
            nums: list[float] = []
            for p in parts:
                try:
                    nums.append(float(p))
                except ValueError as exc:
                    raise ValueError(f"Sayısal olmayan telemetri verisi: {raw}") from exc
            for idx, num in enumerate(nums, start=1):
                channels[f"ch{idx}"] = num

    if not channels:
        raise ValueError("Satır içinde en az bir sayısal kanal değeri bulunmalıdır.")

    return {"t_ms": timestamp_ms, "channels": channels}


def analyze_channel(samples: list[float], sample_rate_hz: float = 100.0) -> dict[str, Any]:
    """Bir kanal örnek dizisi için Vpp, RMS, ortalama, min/max ve tahmini frekans hesaplar."""
    if not samples:
        raise ValueError("Analiz için en az bir örnek gerekir.")
    fs = float(sample_rate_hz)
    if fs <= 0:
        raise ValueError("Örnekleme frekansı pozitif olmalıdır.")

    vals = [float(x) for x in samples]
    n = len(vals)
    vmin = min(vals)
    vmax = max(vals)
    mean = sum(vals) / n
    rms = math.sqrt(sum(v * v for v in vals) / n)
    ac_rms = math.sqrt(sum((v - mean) ** 2 for v in vals) / n)
    vpp = vmax - vmin

    # Ortalama eksenini yukarı yönlü geçiş sayısıyla yaklaşık frekans tahmini
    crossings: list[float] = []
    for i in range(1, n):
        prev = vals[i - 1] - mean
        curr = vals[i] - mean
        if prev < 0 <= curr:
            denom = curr - prev
            frac = (-prev / denom) if denom != 0 else 0.0
            crossings.append((i - 1) + frac)

    est_freq_hz = 0.0
    if len(crossings) >= 2 and vpp > 1e-6:
        avg_period_samples = (crossings[-1] - crossings[0]) / (len(crossings) - 1)
        if avg_period_samples > 0:
            est_freq_hz = fs / avg_period_samples

    return {
        "count": n,
        "min": round(vmin, 5),
        "max": round(vmax, 5),
        "mean": round(mean, 5),
        "vpp": round(vpp, 5),
        "rms": round(rms, 5),
        "ac_rms": round(ac_rms, 5),
        "est_freq_hz": round(est_freq_hz, 3),
    }


def generate_simulated_frames(
    waveform: str = "mixed",
    freq_hz: float = 5.0,
    amplitude: float = 1.65,
    offset: float = 1.65,
    sample_rate_hz: float = 200.0,
    count: int = 200,
    noise: float = 0.04,
    seed: int | None = None,
) -> dict[str, Any]:
    """Gerçek donanım olmadan test/demo amaçlı çok kanallı telemetri üretir."""
    wf = waveform.strip().lower()
    fs = max(10.0, min(5000.0, float(sample_rate_hz)))
    f0 = max(0.1, min(fs * 0.45, float(freq_hz)))
    amp = float(amplitude)
    off = float(offset)
    n = max(20, min(2000, int(count)))
    rng = random.Random(seed)

    frames: list[dict[str, Any]] = []
    ch1_list: list[float] = []
    ch2_list: list[float] = []

    for i in range(n):
        t_sec = i / fs
        phase = (t_sec * f0) % 1.0
        n1 = rng.gauss(0.0, noise) if noise > 0 else 0.0
        n2 = rng.gauss(0.0, noise * 0.5) if noise > 0 else 0.0

        if wf == "sine":
            v1 = off + amp * math.sin(2.0 * math.pi * f0 * t_sec) + n1
            v2 = off + 0.6 * amp * math.cos(2.0 * math.pi * f0 * t_sec) + n2
        elif wf == "square":
            v1 = off + (amp if phase < 0.5 else -amp) + n1
            v2 = off + (amp * 0.5 if phase < 0.25 else -amp * 0.5) + n2
        elif wf == "triangle":
            tri = 4.0 * abs(phase - 0.5) - 1.0
            v1 = off + amp * tri + n1
            v2 = off + amp * 0.5 * math.sin(2.0 * math.pi * f0 * t_sec) + n2
        elif wf == "rlc_ring":
            env = math.exp(-4.0 * t_sec)
            v1 = off + amp * env * math.sin(2.0 * math.pi * f0 * t_sec) + n1
            v2 = off + amp * env + n2
        elif wf == "mixed":
            v1 = off + amp * (0.75 * math.sin(2.0 * math.pi * f0 * t_sec) + 0.25 * math.sin(6.0 * math.pi * f0 * t_sec)) + n1
            v2 = off + amp * (0.6 if phase < 0.35 else -0.6) + n2
        else:
            raise ValueError("Desteklenen dalga şekilleri: sine, square, triangle, rlc_ring, mixed")

        v1_r = round(v1, 4)
        v2_r = round(v2, 4)
        ch1_list.append(v1_r)
        ch2_list.append(v2_r)
        frames.append({
            "t_ms": round(t_sec * 1000.0, 2),
            "channels": {"ch1": v1_r, "ch2": v2_r},
            "raw": f"t={round(t_sec * 1000.0, 1)},ch1={v1_r},ch2={v2_r}",
        })

    return {
        "sample_rate_hz": fs,
        "waveform": wf,
        "frames": frames,
        "stats": {
            "ch1": analyze_channel(ch1_list, fs),
            "ch2": analyze_channel(ch2_list, fs),
        },
    }


def records_to_csv(frames: list[dict[str, Any]]) -> str:
    """Telemetri karelerini standart CSV metnine dönüştürür."""
    if not frames:
        raise ValueError("Dışa aktarılacak telemetri kaydı yok.")

    channel_names: list[str] = []
    for frame in frames:
        for key in frame.get("channels", {}).keys():
            if key not in channel_names:
                channel_names.append(key)

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["t_ms", *channel_names])
    for frame in frames:
        ch = frame.get("channels", {})
        writer.writerow([frame.get("t_ms", 0.0), *[ch.get(name, "") for name in channel_names]])
    return buf.getvalue()
