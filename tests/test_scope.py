"""WebSerial Scope telemetri ayrıştırma, analiz ve API testleri."""

from __future__ import annotations

import json
import math
import threading
import unittest
import urllib.request

from webserial_scope.server import create_server
from webserial_scope.telemetry import (
    analyze_channel,
    generate_simulated_frames,
    parse_telemetry_line,
    records_to_csv,
)


class TelemetryTests(unittest.TestCase):
    def test_parse_formats(self) -> None:
        kv = parse_telemetry_line("t=125,ch1=2.45,ch2=1.10")
        self.assertEqual(kv["t_ms"], 125.0)
        self.assertAlmostEqual(kv["channels"]["ch1"], 2.45)

        js = parse_telemetry_line('{"t":50,"vbat":3.82,"temp":29.1}')
        self.assertEqual(js["t_ms"], 50.0)
        self.assertAlmostEqual(js["channels"]["vbat"], 3.82)

        csv_row = parse_telemetry_line("1.11, 2.22, 3.33", default_time_ms=40.0)
        self.assertEqual(csv_row["t_ms"], 40.0)
        self.assertAlmostEqual(csv_row["channels"]["ch3"], 3.33)

    def test_analyze_channel_frequency_and_rms(self) -> None:
        fs = 400.0
        f0 = 10.0
        samples = [1.5 + math.sin(2.0 * math.pi * f0 * (i / fs)) for i in range(400)]
        stats = analyze_channel(samples, sample_rate_hz=fs)
        self.assertAlmostEqual(stats["vpp"], 2.0, delta=0.05)
        self.assertAlmostEqual(stats["est_freq_hz"], f0, delta=0.5)
        self.assertAlmostEqual(stats["ac_rms"], 1.0 / math.sqrt(2.0), delta=0.02)

    def test_simulate_and_csv_export(self) -> None:
        sim = generate_simulated_frames("sine", freq_hz=5.0, sample_rate_hz=200.0, count=100, noise=0.0, seed=42)
        self.assertEqual(len(sim["frames"]), 100)
        csv_text = records_to_csv(sim["frames"][:3])
        lines = csv_text.strip().splitlines()
        self.assertEqual(lines[0], "t_ms,ch1,ch2")
        self.assertEqual(len(lines), 4)


class ScopeServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_simulate_and_parse_api(self) -> None:
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/simulate",
            data=json.dumps({"waveform": "square", "freq_hz": 4, "count": 80}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data["ok"])
            self.assertEqual(len(data["result"]["frames"]), 80)

        req2 = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/parse",
            data=json.dumps({"lines": ["ch1=1.2,ch2=3.4"]}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req2) as resp2:
            data2 = json.loads(resp2.read().decode("utf-8"))
            self.assertTrue(data2["ok"])
            self.assertAlmostEqual(data2["result"]["frames"][0]["channels"]["ch2"], 3.4)


if __name__ == "__main__":
    unittest.main()
