const $ = id => document.getElementById(`tv-${id}`);
const labels = {BUY: 'WAKTUNYA BELI · SIMULASI', SELL: 'WAKTUNYA JUAL · SIMULASI', WAIT: 'TUNGGU'};
const reasons = {
  NOT_CONFIGURED: 'Sambungkan API OANDA untuk menjalankan simulasi pasar.',
  CONFIG_INVALID: 'Konfigurasi API OANDA perlu diperiksa.',
  OFFLINE: 'Data candle OANDA sedang tidak tersedia.',
  INVALID_DATA: 'Data candle atau spread tidak lolos validasi.',
  STALE: 'Candle terbaru kedaluwarsa. Menunggu pembaruan OANDA.',
  INSUFFICIENT_HISTORY: 'Menunggu sedikitnya 120 candle M1 tertutup yang berurutan.',
  LOW_RETURN: 'Rata-rata hasil terbaik belum mencapai +0,10 R setelah spread.',
  CLOSE_RESULTS: 'Selisih hasil BUY dan SELL kurang dari 0,05 R.',
  LOW_AGREEMENT: 'Arah unggulan belum didukung oleh 99% skenario.',
  ALIGNED: 'Arah skenario dan rata-rata hasil setelah spread mendukung satu setup.',
};
const clock = new Intl.DateTimeFormat('id-ID', {timeZone: 'Asia/Jakarta', dateStyle: 'medium', timeStyle: 'short'});
const decimal = new Intl.NumberFormat('id-ID', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const whole = new Intl.NumberFormat('id-ID');
let expiryTimer;

function render(result) {
  clearTimeout(expiryTimer);
  const remaining = result.expiresAt - Date.now();
  if (Number.isFinite(remaining) && remaining <= 0) result = {decision: 'WAIT', reason: 'STALE'};
  const {plan, directions, samples, closedAt, horizon, environment} = result;
  const valid = remaining > 0 && directions && Number.isInteger(samples) && samples > 0;
  const decision = valid && plan && ['BUY', 'SELL'].includes(result.decision) ? result.decision : 'WAIT';
  $('signal').dataset.decision = decision;
  if ($('decision').textContent !== labels[decision]) $('decision').textContent = labels[decision];
  $('reason').textContent = reasons[result.reason] ?? reasons.OFFLINE;
  $('plan').hidden = decision === 'WAIT';
  $('evidence').hidden = !valid;
  if (!valid) return;

  const share = count => `${decimal.format(100 * count / samples)}%`;
  $('time').textContent = `${whole.format(samples)} skenario · ${horizon} menit ke depan · Candle tutup ${clock.format(closedAt)} WIB · OANDA ${environment === 'live' ? 'live' : 'practice'}`;
  $('up').textContent = `Naik ${share(directions.up)}`;
  $('down').textContent = `Turun ${share(directions.down)}`;
  $('flat').textContent = `Datar ${share(directions.flat)}`;
  if (decision !== 'WAIT') {
    for (const level of ['entry', 'sl', 'tp']) $(level).textContent = `${decimal.format(plan[level])} USD`;
    $('outcomes').textContent = `TP dulu ${share(plan.hits.tp)} · SL dulu ${share(plan.hits.sl)} · Belum kena ${share(plan.hits.neither)} · Rata-rata ${decimal.format(plan.averageR)} R`;
  }
  expiryTimer = setTimeout(() => render({decision: 'WAIT', reason: 'STALE'}), remaining);
}

async function poll() {
  try {
    const response = await fetch('/api/tradingview-signal', {signal: AbortSignal.timeout(8500)});
    render(await response.json());
  } catch {
    render({decision: 'WAIT', reason: 'OFFLINE'});
  } finally {
    setTimeout(poll, 15_000);
  }
}

poll();
