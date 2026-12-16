let framesBuffer = [];
let paused = false;
let serialPort = null;
let serialWriter = null;
let activeSampleRate = 200;

const logEl = document.getElementById('serial-log');
const statusEl = document.getElementById('conn-status');
const statsEl = document.getElementById('channel-stats');

async function postApi(path, payload) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok || !data.ok) throw new Error(data.error || 'API hatası');
  return data.result;
}

function appendLog(line) {
  const lines = logEl.textContent ? logEl.textContent.split('\n') : [];
  lines.push(line);
  if (lines.length > 80) lines.splice(0, lines.length - 80);
  logEl.textContent = lines.join('\n');
  logEl.scrollTop = logEl.scrollHeight;
}

function drawScope() {
  const canvas = document.getElementById('scope-canvas');
  const ctx = canvas.getContext('2d');
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  const pad = { l: 48, r: 16, t: 18, b: 28 };
  const pw = w - pad.l - pad.r;
  const ph = h - pad.t - pad.b;

  // Osiloskop ızgarası
  ctx.strokeStyle = '#142238';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 8; i++) {
    const x = pad.l + (pw * i) / 8;
    ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, h - pad.b); ctx.stroke();
  }
  for (let j = 0; j <= 4; j++) {
    const y = pad.t + (ph * j) / 4;
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
  }

  if (framesBuffer.length < 2) return;

  const ch1Vals = framesBuffer.map((f) => Number(f.channels.ch1 ?? Object.values(f.channels)[0] ?? 0));
  const ch2Vals = framesBuffer.map((f) => Number(f.channels.ch2 ?? 0));
  const allVals = [...ch1Vals, ...ch2Vals];
  let vmin = Math.min(...allVals);
  let vmax = Math.max(...allVals);
  if (vmax - vmin < 0.2) { vmin -= 0.5; vmax += 0.5; }
  const margin = (vmax - vmin) * 0.1;
  vmin -= margin;
  vmax += margin;

  const plotTrace = (vals, color) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    vals.forEach((v, idx) => {
      const x = pad.l + (idx / (vals.length - 1)) * pw;
      const y = pad.t + ((vmax - v) / (vmax - vmin)) * ph;
      idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    });
    ctx.stroke();
  };

  plotTrace(ch2Vals, '#f59e0b');
  plotTrace(ch1Vals, '#38bdf8');

  ctx.fillStyle = '#94a3b8';
  ctx.font = '11px monospace';
  ctx.fillText(`${vmax.toFixed(2)}V`, 4, pad.t + 10);
  ctx.fillText(`${vmin.toFixed(2)}V`, 4, h - pad.b);
}

function renderStats(stats) {
  if (!stats) return;
  const cards = [];
  for (const [chName, st] of Object.entries(stats)) {
    cards.push(
      `<div class="stat-box"><span>${chName.toUpperCase()} Vpp / RMS</span><strong>${st.vpp.toFixed(3)} V / ${st.rms.toFixed(3)} V</strong></div>`,
      `<div class="stat-box"><span>${chName.toUpperCase()} Min..Max</span><strong>${st.min.toFixed(2)}..${st.max.toFixed(2)} V</strong></div>`,
      `<div class="stat-box"><span>${chName.toUpperCase()} Tahmini Frekans</span><strong>${st.est_freq_hz.toFixed(2)} Hz</strong></div>`,
    );
  }
  statsEl.innerHTML = cards.join('');
}

async function analyzeAndRefresh() {
  if (paused) return;
  drawScope();
  const ch1 = framesBuffer.map((f) => Number(f.channels.ch1 ?? Object.values(f.channels)[0] ?? 0));
  if (ch1.length >= 4) {
    try {
      const ch1Stats = await postApi('/api/analyze', { samples: ch1, sample_rate_hz: activeSampleRate });
      renderStats({ ch1: ch1Stats });
    } catch {
      // Sessizce geç
    }
  }
}

document.getElementById('btn-sim-run').addEventListener('click', async () => {
  paused = false;
  activeSampleRate = Number(document.getElementById('sim-fs').value) || 200;
  try {
    const res = await postApi('/api/simulate', {
      waveform: document.getElementById('sim-wave').value,
      freq_hz: Number(document.getElementById('sim-freq').value),
      sample_rate_hz: activeSampleRate,
      noise: Number(document.getElementById('sim-noise').value),
      count: 240,
    });
    framesBuffer = res.frames;
    drawScope();
    renderStats(res.stats);
    res.frames.slice(-15).forEach((f) => appendLog(`RX: ${f.raw}`));
    statusEl.textContent = `Demo Aktif (${res.waveform}, ${res.sample_rate_hz} Hz)`;
  } catch (err) {
    statusEl.textContent = 'Hata: ' + err.message;
  }
});

document.getElementById('btn-pause').addEventListener('click', (e) => {
  paused = !paused;
  e.target.textContent = paused ? '▶ Devam' : '⏸ Duraklat';
});

document.getElementById('btn-export-csv').addEventListener('click', async () => {
  if (!framesBuffer.length) return;
  const res = await postApi('/api/export-csv', { frames: framesBuffer });
  const blob = new Blob([res.csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'webserial_telemetry.csv';
  a.click();
  URL.revokeObjectURL(url);
});

document.getElementById('btn-parse-raw').addEventListener('click', async () => {
  const lines = document.getElementById('raw-parse-input').value.split('\n').filter((l) => l.trim());
  const res = await postApi('/api/parse', { lines });
  framesBuffer = res.frames;
  paused = false;
  await analyzeAndRefresh();
  statusEl.textContent = `Özel veri ayrıştırıldı (${framesBuffer.length} kare)`;
});

async function sendSerialCommand(cmd) {
  const clean = cmd.trim();
  if (!clean) return;
  appendLog(`TX: ${clean}`);
  if (serialWriter) {
    const encoded = new TextEncoder().encode(clean + '\n');
    await serialWriter.write(encoded);
  }
}

document.getElementById('btn-send-cmd').addEventListener('click', () => {
  const inp = document.getElementById('tx-input');
  sendSerialCommand(inp.value);
  inp.value = '';
});
document.querySelectorAll('.quick-cmd').forEach((b) => {
  b.addEventListener('click', () => sendSerialCommand(b.dataset.cmd));
});

document.getElementById('btn-serial-connect').addEventListener('click', async () => {
  if (!('serial' in navigator)) {
    statusEl.textContent = 'Web Serial API desteklenmiyor (Chrome/Edge kullanın)';
    return;
  }
  try {
    serialPort = await navigator.serial.requestPort();
    const baudRate = Number(document.getElementById('baud-rate').value) || 115200;
    await serialPort.open({ baudRate });
    serialWriter = serialPort.writable.getWriter();
    statusEl.textContent = `Bağlı (${baudRate} baud)`;
    framesBuffer = [];

    const decoder = new TextDecoderStream();
    serialPort.readable.pipeTo(decoder.writable);
    const reader = decoder.readable.getReader();
    let partial = '';
    let batch = [];

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      partial += value;
      const lines = partial.split(/\r?\n/);
      partial = lines.pop() || '';
      for (const ln of lines) {
        if (!ln.trim()) continue;
        appendLog(`RX: ${ln}`);
        if (!ln.startsWith('#')) batch.push(ln);
      }
      if (batch.length >= 6) {
        try {
          const parsed = await postApi('/api/parse', { lines: batch.splice(0, batch.length) });
          framesBuffer.push(...parsed.frames);
          if (framesBuffer.length > 260) framesBuffer = framesBuffer.slice(-260);
          await analyzeAndRefresh();
        } catch {
          batch = [];
        }
      }
    }
  } catch (err) {
    statusEl.textContent = 'Bağlantı durdu: ' + err.message;
  }
});

// Açılışta örnek demo sinyalini hemen yükle
document.getElementById('btn-sim-run').click();
