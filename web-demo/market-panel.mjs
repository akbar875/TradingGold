const panel = document.getElementById('market-bot');
const decisionText = {BUY: 'BIAS BUY', SELL: 'BIAS SELL', WAIT: 'TUNGGU'};
const trendText = {UP: 'naik', DOWN: 'turun', FLAT: 'datar'};
const reasons = {
  NOT_CONFIGURED: 'Sumber data dan penyimpanan bot belum terhubung.',
  NO_SNAPSHOT: 'Belum ada pembaruan dari penjadwal bot.',
  STALE: 'Periode berlaku data terakhir sudah habis.',
  PRICE_UNAVAILABLE: 'Candle XAU/USD terbaru belum tersedia atau sudah kedaluwarsa.',
  CALENDAR_UNAVAILABLE: 'Kalender ekonomi AS belum bisa diverifikasi.',
  HIGH_IMPACT: 'Rilis ekonomi AS berdampak tinggi. Status masuk ditahan.',
  NEWS_UNAVAILABLE: 'Berita terbaru atau analisis AI belum bisa diverifikasi.',
  NO_ALIGNMENT: 'Tren harga dan konteks berita belum searah.',
  ALIGNED: 'Tren candle M1 dan konteks berita menunjukkan arah yang sama.',
  OFFLINE: 'Pembaruan bot sedang tidak tersedia.',
};
const dateFormat = new Intl.DateTimeFormat('id-ID', {
  timeZone: 'Asia/Jakarta', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit',
});
let expiryTimer;

function render(data) {
  clearTimeout(expiryTimer);
  const remaining = data.expiresAt - Date.now();
  if (Number.isFinite(remaining) && remaining <= 0) data = {decision: 'WAIT', reason: 'STALE'};
  const decision = remaining > 0 && ['BUY', 'SELL'].includes(data.decision) ? data.decision : 'WAIT';
  const decisionNode = document.getElementById('market-bot-decision');
  if (panel.dataset.decision !== decision) decisionNode.textContent = decisionText[decision];
  panel.dataset.decision = decision;

  document.getElementById('market-bot-reason').textContent =
    `${reasons[data.reason] ?? reasons.OFFLINE}${data.event ? ` ${data.event}` : ''}`;
  const details = document.getElementById('market-bot-details');
  details.hidden = !data.trend;
  details.textContent = data.trend
    ? `Tren ${trendText[data.trend.direction]} · Penutupan M1 ${data.trend.close.toLocaleString('id-ID')} · ${dateFormat.format(data.trend.candleClosedAt)} WIB · Twelve Data` : '';
  const news = document.getElementById('market-bot-news');
  news.hidden = !data.news;
  news.textContent = data.news ? `${data.news.summary} · ${data.news.model || 'AI'} · Trading Economics · ${dateFormat.format(data.news.publishedAt)} WIB` : '';
  if (Number.isFinite(remaining) && remaining > 0) expiryTimer = setTimeout(() => render({reason: 'STALE'}), remaining);
}

async function poll() {
  try {
    const response = await fetch('/api/market', {cache: 'no-store', signal: AbortSignal.timeout(5000)});
    if (!response.ok) throw new Error('Unavailable');
    render(await response.json());
  } catch {
    render({reason: 'OFFLINE'});
  } finally {
    setTimeout(poll, 15_000);
  }
}

poll();
