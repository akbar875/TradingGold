# Dashboard monitoring lokal AU-026

Jalankan dari root repo dengan Python 3.11+.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dashboard]"
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.address 127.0.0.1
~~~

Tab **Monitor EA** memperbarui snapshot setiap lima detik. Tab **Riset offline**
membaca laporan saat aplikasi dimuat dan saat tombol muat ulang ditekan. Semua
angka harga di kartu sinyal berasal dari rencana indikatif EA. Dashboard
membaca file lokal dan tidak memanggil terminal atau API trading.

## Snapshot EA

1. Gunakan EA di chart demo dengan `InpSignalOnly=true`,
   `InpEnableAutoTrade=false` dan `InpDemoOnly=true`. Aktifkan hanya
   `InpDashboardSnapshot`. Default snapshot tetap `false` pada kedua preset.
2. Di log **Experts**, cari `AURUM_DASHBOARD | Common Files | Aurum\dashboard_…json`.
   Tentukan path absolut file itu di folder MT5 Common Files. `aurum doctor`
   dapat melaporkan lokasi Common Files saat dijalankan terhadap terminal demo.
3. Atur environment PowerShell sebelum menjalankan Streamlit. Dengan simbol
   bersuffix, pakai nama broker persis. Tanpa override, monitor memakai simbol
   dari `config/default.yaml`.

~~~powershell
$env:AURUM_DASHBOARD_SNAPSHOT = 'C:\path\Terminal\Common\Files\Aurum\dashboard_example.json'
$env:AURUM_DASHBOARD_SYMBOL = 'XAUUSDm'
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.address 127.0.0.1
~~~

Setiap instance chart memiliki path sendiri. Arahkan dashboard secara eksplisit
ke instance yang diinginkan. Setelah chart dibuka ulang, periksa kembali path
yang dilaporkan. Snapshot tidak diterbitkan di Strategy Tester. EA mencoba
menghapus file ketika dilepas. Snapshot tersisa setelah crash kedaluwarsa
dalam 30 detik.

| Field JSON v1 | Kontrak |
|---|---|
| `kind`, `schema_version`, `timeframe` | `aurum-dashboard`, `1`, `M15` |
| `symbol`, `observed_utc` | Simbol broker persis dan waktu observasi epoch detik UTC |
| `connected`, `account`, `mode` | Status terminal, jenis akun, leverage, login dan server termasking, serta `SIGNAL_ONLY` atau `DEMO_AUTO` |
| `action`, `reasons` | Keputusan EA dan reason codes terurut |
| `decision_utc`, `expiry_utc`, `plan` | Penutupan candle dan expiry eksklusif. Plan hanya tersedia pada keputusan arah, dengan entry, zona, SL, TP, R:R, lot, estimasi risiko dan margin |
| `ai`, `safety`, `market` | Kesiapan AI, probabilitas bila valid, guard akun, sesi, spread, news, regime, setup, skor, dan indikator yang tersedia |

EA menulis JSON UTF-8 ke file sementara lalu memindahkannya ke path snapshot.
Dashboard hanya menampilkan rencana jika file dapat dibaca, schema dan simbol
cocok, usia snapshot maksimal 30 detik, sinyal belum kedaluwarsa, serta field
keselamatan konsisten dengan arah. Keputusan `WAIT`, file hilang, schema rusak,
atau waktu kedaluwarsa menyembunyikan rencana. Sinyal arah memerlukan candle
tertutup dan pemetaan UTC yang lolos pemeriksaan. Probabilitas dari bridge AI
adalah bagian diagnostik snapshot. Keputusan akhir tetap berasal dari EA.

## Laporan riset

~~~powershell
.\.venv\Scripts\python.exe -m aurum.cli backtest --dataset data/backtest.json --output reports/backtest.json
# Opsional untuk membaca path selain reports/backtest.json
$env:AURUM_DASHBOARD_BACKTEST = 'D:\TradingGold\reports\backtest.json'
~~~

Gunakan laporan CLI AU-023 dengan `status: BACKTESTED` dan schema `1.0`.
Lihat [kontrak backtest](BACKTEST_GUIDE.md#membaca-laporan). Dashboard memberi
label **SIMULASI OFFLINE**, memeriksa struktur metrik, rekonsiliasi P/L, dan urutan
serta batas waktu kurva. Drawdown mengikuti puncak berjalan ekuitas yang
dimulai dari ekuitas awal. Nilai metrik `null` ditampilkan sebagai `—`, termasuk
profit factor tanpa rugi dan win rate tanpa trade. Hash input adalah metadata
dari laporan. Provenance broker dan histori tetap bergantung pada input
backtest pengguna. File yang hilang atau rusak menghasilkan
`NO VALIDATED BACKTEST`.

Jurnal di tab riset berisi trade simulasi. Jurnal operasional terstruktur,
audit events, dan alert tersedia melalui [jurnal AU-027](AUDIT_JOURNAL.md).
Dashboard saat ini menampilkan
status gate posisi, tanpa daftar posisi broker atau tombol eksekusi. QA dengan
akun demo memerlukan terminal dan data broker yang berizin.
