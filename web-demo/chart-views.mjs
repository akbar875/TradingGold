const buttons = document.querySelectorAll('[data-chart-view]');
const widget = document.getElementById('tradingview-widget');
const status = document.getElementById('tradingview-status');
let script;

function loadTradingView() {
  if (script) return;
  status.hidden = true;
  script = document.createElement('script');
  script.src = 'https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js';
  script.async = true;
  script.textContent = JSON.stringify({
    autosize: true,
    symbol: 'OANDA:XAUUSD',
    interval: '1',
    timezone: 'Asia/Jakarta',
    theme: 'dark',
    style: '1',
    locale: 'id',
    allow_symbol_change: false,
    hide_side_toolbar: true,
    support_host: 'https://www.tradingview.com',
  });
  script.addEventListener('error', () => {
    script.remove();
    script = null;
    status.hidden = false;
  });
  widget.append(script);
}

for (const button of buttons) {
  button.addEventListener('click', () => {
    for (const item of buttons) {
      const selected = item === button;
      item.setAttribute('aria-pressed', String(selected));
      document.getElementById(item.getAttribute('aria-controls')).hidden = !selected;
    }
    const view = button.dataset.chartView;
    document.getElementById('desk-view').hidden = view === 'exness';
    document.getElementById('paper-actions').hidden = view === 'exness';
    document.getElementById('market-bot').hidden = view !== 'paper';
    if (view === 'tradingview') loadTradingView();
    document.dispatchEvent(new CustomEvent('aurum:chart-view', {detail: view}));
  });
}

loadTradingView();
