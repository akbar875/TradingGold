import {INTERVAL, MAX_BARS, readTickCsv, unpackTickArchive} from './exness-data.mjs';

const $ = id => document.getElementById(`exness-${id}`);
const canvas = $('chart');
const ctx = canvas.getContext('2d');
const clock = new Intl.DateTimeFormat('id-ID', {timeZone: 'Asia/Jakarta', hour: '2-digit', minute: '2-digit', second: '2-digit'});
const calendar = new Intl.DateTimeFormat('id-ID', {timeZone: 'Asia/Jakarta', dateStyle: 'medium', timeStyle: 'medium'});
const price = value => value.toFixed(3);
const screenArchive = 'https://ticks.ex2archive.com/ticks/XAUUSDm/2026/12/10/Exness_XAUUSDm_2026_12_10.zip';
const screenTime = Date.parse('2026-12-10T19:59:26.173+07:00');
const messages = {
  NOT_CONFIGURED: 'Feed otomatis belum dikonfigurasi. Pilih CSV Tick History Exness untuk melihat harga broker.',
  RATE_LIMIT: 'Kuota data Exness sementara tercapai.',
  CONFIG_INVALID: 'Konfigurasi koneksi Exness perlu diperiksa.',
  NO_CANDLES: 'Belum ada candle Exness yang tutup dalam 20 menit terakhir.',
  OFFLINE: 'Feed Exness sedang tidak tersedia.',
};
let snapshot;
let generation = 0;
let refreshTimer;

function draw() {
  if (!snapshot) return;
  const {width, height} = canvas.getBoundingClientRect();
  if (width < 100 || height < 100) return;
  const scale = Math.min(devicePixelRatio || 1, 2);
  canvas.width = width * scale;
  canvas.height = height * scale;
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  const last = snapshot.candles.at(-1).time;
  const bars = snapshot.candles.filter(bar => bar.time >= last - (MAX_BARS - 1) * INTERVAL);
  const plot = {left: 12, right: width - 76, top: 14, bottom: height - 27};
  const minimum = Math.min(...bars.map(bar => bar.low));
  const maximum = Math.max(...bars.map(bar => bar.high));
  const margin = Math.max((maximum - minimum) * 0.08, 0.02);
  const span = maximum - minimum + 2 * margin;
  const y = value => plot.top + (maximum + margin - value) / span * (plot.bottom - plot.top);
  const first = bars[0].time;
  const step = (plot.right - plot.left) / ((last - first) / INTERVAL + 1);
  const x = timestamp => plot.left + (0.5 + (timestamp - first) / INTERVAL) * step;
  const candleWidth = Math.max(1, Math.min(12, step * 0.65));
  ctx.font = '11px system-ui';
  ctx.textBaseline = 'middle';
  for (let i = 0; i <= 4; i++) {
    const value = maximum + margin - span * i / 4;
    ctx.strokeStyle = '#2b3b4a';
    ctx.beginPath(); ctx.moveTo(plot.left, y(value)); ctx.lineTo(plot.right, y(value)); ctx.stroke();
    ctx.fillStyle = '#a9b8c9';
    ctx.fillText(price(value), plot.right + 6, y(value));
  }
  for (const bar of bars) {
    const column = x(bar.time);
    ctx.fillStyle = ctx.strokeStyle = bar.close >= bar.open ? '#67aaf9' : '#ff7489';
    ctx.beginPath(); ctx.moveTo(column, y(bar.high)); ctx.lineTo(column, y(bar.low)); ctx.stroke();
    ctx.fillRect(column - candleWidth / 2, y(Math.max(bar.open, bar.close)), candleWidth, Math.max(1, Math.abs(y(bar.open) - y(bar.close))));
  }
  ctx.fillStyle = '#a9b8c9';
  ctx.fillText(clock.format(first), plot.left, height - 12);
  if (last !== first) {
    ctx.textAlign = 'right';
    ctx.fillText(clock.format(last), plot.right, height - 12);
  }
}

async function loadExample() {
  clearTimeout(refreshTimer);
  const request = ++generation;
  $('file').value = '';
  show(null, 'csv', 'Mengambil arsip XAUUSDm dari Exness…');
  try {
    const response = await fetch(screenArchive, {credentials: 'omit', signal: AbortSignal.timeout(25_000)});
    if (!response.ok) throw new Error('Archive unavailable');
    const zip = await response.arrayBuffer();
    if (zip.byteLength > 5 * 1024 * 1024) throw new Error('Archive too large');
    const data = readTickCsv(await unpackTickArchive(zip), screenTime);
    if (request === generation) show(data, 'csv', 'Arsip XAUUSDm · 10 Desember 2026 · Kutipan yang cocok dengan screenshot.');
  } catch {
    if (request === generation) show(null, 'csv', 'Arsip tidak bisa dibuka otomatis. Unduh Tick History dan pilih CSV-nya.');
  }
}

function show(data, source, message) {
  snapshot = data;
  $('status').textContent = message;
  $('source').textContent = source === 'csv' ? 'ARSIP CSV' : 'EXNESS';
  $('meta').textContent = `${data ? `${data.symbol} · ` : ''}Candle 15 detik · Bid`;
  canvas.hidden = $('quotes').hidden = !data;
  $('empty').hidden = Boolean(data);
  $('time').textContent = data ? `${source === 'csv' ? 'Tick terakhir' : 'Candle terakhir tutup'} ${calendar.format(data.quote.time)} WIB` : '';
  if (!data) return;
  $('bid').textContent = price(data.quote.bid);
  $('ask').textContent = price(data.quote.ask);
  $('spread').textContent = price(data.quote.ask - data.quote.bid);
  draw();
}

async function loadFeed() {
  clearTimeout(refreshTimer);
  const request = ++generation;
  try {
    const response = await fetch('/api/exness-chart', {signal: AbortSignal.timeout(6500)});
    const data = await response.json();
    if (request !== generation) return;
    if (data.status === 'READY') {
      const stale = Date.now() - data.quote.time >= 3 * INTERVAL;
      show(data, 'api', stale ? 'Candle Exness terakhir sudah lebih dari 45 detik. Harga ditampilkan sebagai riwayat.' : 'Bid/Ask pada penutupan candle Exness. Diperbarui setiap 15 detik.');
    } else {
      show(null, 'api', messages[data.status] ?? messages.OFFLINE);
    }
    if (data.status !== 'NOT_CONFIGURED' && data.status !== 'CONFIG_INVALID') {
      refreshTimer = setTimeout(loadFeed, data.status === 'RATE_LIMIT' ? 60_000 : INTERVAL);
    }
  } catch {
    if (request !== generation) return;
    show(null, 'api', messages.OFFLINE);
    refreshTimer = setTimeout(loadFeed, INTERVAL);
  }
}

async function loadCsv() {
  const file = $('file').files[0];
  if (!file) return loadFeed();
  clearTimeout(refreshTimer);
  const request = ++generation;
  show(null, 'csv', 'Membaca arsip tick Exness…');
  try {
    if (file.size > 40 * 1024 * 1024) throw new Error('Pilih CSV harian berukuran maksimal 40 MB.');
    const input = $('cutoff').value;
    const cutoff = input ? Date.parse(`${input}+07:00`) : Infinity;
    const data = readTickCsv(await file.text(), cutoff);
    if (request === generation) show(data, 'csv', 'Arsip Exness · Quote terakhir pada waktu yang dipilih.');
  } catch (error) {
    if (request === generation) show(null, 'csv', error.message);
  }
}

$('file').addEventListener('change', loadCsv);
$('example').addEventListener('click', loadExample);
$('cutoff').addEventListener('change', () => { if ($('file').files.length) loadCsv(); });
$('refresh').addEventListener('click', () => { $('file').value = ''; loadFeed(); });
const switchView = document.getElementById('switch-view');
switchView.addEventListener('click', () => {
  const paper = !$('view').hidden;
  $('view').hidden = paper;
  document.getElementById('paper-view').hidden = !paper;
  document.getElementById('paper-actions').hidden = !paper;
  document.getElementById('view-caption').textContent = paper ? 'XAU/USD · Simulasi paper' : 'XAU/USD · Exness';
  switchView.textContent = paper ? 'Kembali ke chart Exness' : 'Buka simulasi paper';
  switchView.setAttribute('aria-pressed', String(paper));
});
new ResizeObserver(draw).observe(canvas);
loadFeed();
