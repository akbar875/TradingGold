const status = document.getElementById('research-status');
const names = {mlp: 'Deep MLP · 3 lapisan', logistic: 'Regresi logistik', majority: 'Kelas mayoritas'};
const number = new Intl.NumberFormat('id-ID', {maximumFractionDigits: 3});
const percent = new Intl.NumberFormat('id-ID', {style: 'percent', maximumFractionDigits: 2});

async function renderResearch() {
  try {
    const response = await fetch('./scalping-research.json');
    if (!response.ok) throw new Error('No research report');
    const report = await response.json();
    const metrics = document.getElementById('research-metrics');
    const rows = [];
    for (const [key, name] of Object.entries(names)) {
      const result = report.metrics[key];
      const row = document.createElement('tr');
      const values = [name, percent.format(result.accuracy), number.format(result.macroF1),
        number.format(result.logLoss), number.format(result.trades),
        result.netPerTrade === null ? '—' : number.format(result.netPerTrade)];
      for (const value of values) {
        const cell = row.insertCell();
        cell.textContent = value;
      }
      rows.push(row);
    }
    const {mlp, logistic} = report.metrics;
    status.textContent = mlp.macroF1 > logistic.macroF1
      ? 'MLP unggul atas regresi logistik pada macro-F1 di periode uji ini.'
      : 'MLP belum mengungguli regresi logistik pada macro-F1 di periode uji ini.';
    document.getElementById('research-period').textContent = `${report.source} · M1 · Horizon ${report.horizonMinutes} menit · Uji terpisah ${report.date}, ${report.holdoutWindowUtc.join('–')} UTC · ${number.format(report.holdoutSamples)} sampel`;
    metrics.replaceChildren(...rows);
    document.getElementById('research-results').hidden = false;
  } catch {
    status.textContent = 'Hasil riset historis belum tersedia.';
  }
}

renderResearch();
