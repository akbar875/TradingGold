# TradingGold — Aurum Expert AI MT5

Fondasi pengembangan Aurum v3 untuk XAUUSD pada MetaTrader 5 Windows.
**Status: scaffolding fase A, belum siap trading atau rilis produk.**

Lihat [handoff kandidat fondasi](docs/RELEASE_HANDOFF.md) untuk versi, arsip
sumber yang dapat dibangun ulang, cara verifikasi, dan status gate pengujian.

Default `SIGNAL_ONLY=true`, `AutoTrade=false`, `DemoOnly=true`. EA
menampilkan snapshot indikator M15/H1/H4, market regime, dan hasil diagnostik
setup M15. Kandidat teknikal BUY/SELL memiliki ID dan rincian skor heuristik.
Jika kalkulasi lolos, EA menampilkan zona entry, SL, TP tunggal, R:R estimasi,
dan waktu kedaluwarsa. Untuk rencana harga yang valid, EA memeriksa lot, margin,
dan leverage aktual, lalu menampilkan hasil sizing indikatif atau alasan penolakan.
Aurum juga memeriksa batas risiko akun, dengan baseline ekuitas dan status limit
harian yang disimpan menurut hari broker.
Panel menampilkan keputusan `BUY`, `SELL` atau `WAIT` dengan alasan terurut.
Mode default signal-only menampilkan rencana yang lolos gate tanpa mengirim order.
EA memiliki jalur opt-in khusus akun demo dengan pemeriksaan broker, SL/TP,
rekonsiliasi persisten, dan pengelolaan stop bagi posisi miliknya.
Python dan dashboard tetap read-only terhadap broker.
Guard entry memeriksa sesi simbol broker, rollover, spread/ATR, dan kalender
USD high-impact. News dan AI yang diwajibkan memblokir entry saat statusnya
belum valid.
Chart menampilkan tipe akun, status order, dan `LIVE: DISABLED`.
Lihat [safeguards dan gate review](docs/RISK_MANAGEMENT.md#safeguards-live-dan-manual-review-au-033).
Lihat [aturan strategi](docs/STRATEGY_RULES.md) dan
[kontrak eksekusi demo](docs/RISK_MANAGEMENT.md#eksekusi-demo-au-014) serta
[manajemen posisi](docs/RISK_MANAGEMENT.md#manajemen-posisi-au-015) serta
[guard pasar](docs/RISK_MANAGEMENT.md#guard-pasar-au-016).

## Mulai di Windows

Pasang Python 3.11+ 64-bit, lalu jalankan dari root repo dengan PowerShell:

```powershell
.\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe -m aurum.cli show-config
.\scripts\test_offline.ps1
```

Setup membuat `.venv`, memasang extra `dev`, `ml`, dan `dashboard`, lalu menjalankan doctor
offline. Jika launcher `py` tidak menemukan Python, jalankan setup dengan
`-Python 'C:\path\ke\python.exe'` memakai lokasi interpreter yang terpasang.
Untuk memasang EA, memilih simbol broker, dan memeriksa panel di akun demo,
ikuti [panduan MT5](docs/INSTALL_WINDOWS_MT5.md). Lihat [FAQ](docs/TROUBLESHOOTING.md)
jika setup atau diagnostik berhenti.

`scripts/test_offline.ps1` menjalankan pemeriksaan yang sama dengan CI.
Di Linux gunakan `python scripts/test_offline.py` setelah memasang extras di atas.
Laporan pytest dan coverage tersedia di `reports/`.

`doctor --offline` memeriksa konfigurasi tanpa menghubungi broker, dengan status
`OFFLINE / BROKER_NOT_CHECKED`. Untuk diagnostik koneksi opsional:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[mt5]"
.\.venv\Scripts\python.exe -m aurum.cli doctor --symbol XAUUSDm
```

Gunakan nama simbol broker persis dan terminal demo yang sudah login. Doctor
memeriksa koneksi, akun masked, izin, properti simbol dan margin, tick, history
M15/H1/H4, serta keberadaan folder Common Files. Lihat
[kontrak diagnostik dan data](docs/INSTALL_WINDOWS_MT5.md#diagnostik-dan-history-python).

```powershell
.\.venv\Scripts\python.exe -m aurum.cli fetch-data --symbol XAUUSDm --timeframe M15 --bars 2
```

`fetch-data` memvalidasi candle tertutup dan mencetak JSON ke stdout. Untuk
history yang melewati jeda pasar, masukkan jadwal penutupan UTC broker melalui
`--config`. Gap yang belum dijelaskan menghasilkan exit 1 tanpa candle.
Jangan commit keluaran yang berisi data broker atau informasi akun. Lihat
[kontrak kualitas data](docs/INSTALL_WINDOWS_MT5.md#kualitas-candle-dan-snapshot-utc).

## Dashboard monitoring

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dashboard]"
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

Dashboard read-only menampilkan keputusan final, alasan, dan status gate dari
snapshot EA opsional. Tab riset membaca laporan backtest lokal, menampilkan
jurnal trade simulasi, perbandingan empat strategi, dan kurva ekuitas serta
drawdown. Lihat [setup dashboard dan kontrak input](docs/DASHBOARD_GUIDE.md).

## Demo web di Vercel

Hubungkan proyek Vercel ke repo ini, gunakan root repo sebagai **Root
Directory**, dan pilih `main` sebagai branch produksi. `vercel.json` memilih
preset **Other**, melewati instalasi dependensi, dan menyalin halaman serta
modul simulasi dari `web-demo/` ke `build/vercel/`. Vercel menyajikan demo
paper trading di `/`.

Halaman membuka **TradingView** dengan `OANDA:XAUUSD` sebagai referensi harga
pasar dan interval awal 1 menit, di dalam layout akun paper yang sama.
Saldo dan histori posisi paper dipakai bersama oleh tab TradingView dan
Simulasi paper. Order di tab TradingView memakai Bid/Ask OANDA yang dikonfigurasi
atau harga chart yang dimasukkan secara manual. Tab Simulasi paper memakai
Bid/Ask sintetis. Panel riset di bawah chart TradingView menampilkan
evaluasi historis deep learning dan baseline pada arsip tick Exness.
Lihat [metode riset](docs/VERCEL_EXNESS_CHART.md#riset-deep-learning-di-tab-tradingview).
Tab **Exness** menampilkan candle Bid 15 detik
dan Bid/Ask dalam USD. **Lihat data screenshot** memuat arsip publik XAUUSDm
pada 10 Desember 2026, sementara pemilih CSV membaca arsip Exness lain di
browser. Tab **Simulasi paper** menampilkan feed sintetis dan akun latihan.
Lihat [aktivasi feed Exness](docs/VERCEL_EXNESS_CHART.md).

Panel **Monte Carlo** menghitung ulang 2.048 lintasan setiap candle demo 1 menit
tutup. Tiap lintasan mengambil satu rentang 15 perubahan harga berurutan dari
maksimal 240 perubahan harga terakhir. Panel menampilkan persentase lintasan
yang berakhir naik, turun, atau datar. Untuk BUY dan SELL, panel menampilkan
entry, SL, TP, rasio imbalan/risiko, serta persentase lintasan yang mencapai TP
lebih dulu, SL lebih dulu, atau tidak mencapai keduanya. Perhitungan level
memakai pergerakan harga terkini dan spread simulasi dengan target imbalan
sekitar 1,5 kali jarak SL. Pemilihan timeframe chart hanya mengubah tampilan.

Di atas chart, status scalping demo menampilkan **BOLEH MASUK BUY**,
**BOLEH MASUK SELL**, atau **TUNGGU**. Status memakai rata-rata hasil lintasan
setelah spread demo, dibagi jarak entry ke SL (1 R). Simulasi memakai quote
pertama yang melewati SL atau TP, atau quote terakhir pada menit ke-15 jika
keduanya belum tersentuh. Status masuk perlu rata-rata minimal +0,10 R dan
keunggulan minimal 0,05 R atas sisi lain. Ambang ini adalah parameter demo
yang belum divalidasi dengan data broker.

Klik **Use BUY levels** atau **Use SELL levels** untuk menyalin SL dan TP
ke formulir. Posisi paper baru dibuka setelah pengguna menekan BUY atau SELL.
Demo memakai feed sintetis di browser. Dashboard monitoring MT5 dijalankan
secara lokal sesuai panduan di atas.

Panel **Bot AI · Pemantauan XAU/USD** membaca snapshot tren dan berita yang
diperbarui oleh penjadwal dengan Qwen terkelola atau worker Qwen/Ollama di
host yang terus aktif. Lihat [setup bot](docs/VERCEL_MARKET_BOT.md).

Jika URL branch `*-git-main-*.vercel.app` meminta login, buka deployment dengan
akun yang punya akses ke proyek. Gunakan domain produksi untuk akses publik
setelah memastikan deployment dari commit terbaru sudah dipromosikan.

## Struktur

```text
python/aurum/       konfigurasi, kontrak tipe, validator closed-bar, doctor dan history MT5
mt5/               EA closed-bar, proteksi akun, jalur demo opt-in, preset signal-only
dashboard/         Streamlit read-only
config/            default aman dan kontrak JSON Schema bridge
tests/             tes offline fondasi dan kasus negatif
scripts/           setup, lint/test, compile MT5, publisher issue
.github/           CI Windows/Linux dan issue templates
docs/              audit, arsitektur, panduan, status dan 33 issue lokal
data/logs/models/  direktori runtime; isinya diabaikan Git
```

Dokumen asli dan baseline tetap di root, tanpa perubahan. `README_ID.md` adalah
panduan **v2 historis**; file yang disebut di sana belum tentu tersedia.
`aurum_ai.py` belum dimigrasikan ke v3 dan tidak dijalankan oleh CLI baru.
`xauusd-trading-demo.html` menyimpan demo paper trading historis.
Lihat [audit](docs/BASELINE_AUDIT.md) dan [arsitektur](docs/ARCHITECTURE.md).

Audit EA dan bridge Python bisa diekspor secara lokal ke CSV atau JSONL.
Lihat [panduan jurnal audit](docs/AUDIT_JOURNAL.md) untuk filter dan korelasi ID.

## Pekerjaan berikutnya

Builder fitur historis Python memakai candle M15/H1/H4 tertutup dan
menyertakan versi schema serta reason code per baris. Lihat
[kontrak AU-017](docs/ML_METHODOLOGY.md#kontrak-fitur-au-017).
Label training offline memakai triple-barrier M15 dengan horizon yang dapat
dikonfigurasi. Lihat [kontrak AU-018](docs/ML_METHODOLOGY.md#kontrak-label-au-018).

`train` dan `evaluate` menjalankan baseline Random Forest offline dari manifest
histori dan replay rules-only lokal. Keduanya menghasilkan laporan JSON per fold
dan final holdout. Lihat [format input dan contoh](docs/ML_METHODOLOGY.md#training-dan-evaluasi-au-019).

Gunakan `train --register` untuk menyimpan kandidat yang lolos quality gate.
`predict --history ... --model-version ...` memeriksa versi yang dipilih dan
menghasilkan diagnostik probabilitas untuk M15 tertutup terbaru. Lihat
[kalibrasi, registry, dan cara menjalankan prediksi](docs/ML_METHODOLOGY.md#registry-dan-inferensi-au-020).

`run --once` memeriksa terminal demo dan menerbitkan prediksi untuk M15 tertutup
ke Common Files. EA menerapkan validasi bridge, membandingkan prediksi dengan
arah teknikal, dan menampilkan sumber keputusan di panel. Tanpa pin model,
mode default memakai `RULES_ONLY`. Lihat
[kontrak, input EA, dan perintah bridge](docs/SIGNAL_SCHEMA.md).

Jalankan `backtest --dataset data/backtest.json --output reports/backtest.json`
untuk simulasi M15 offline, jurnal trade, dan metrik setelah biaya.
`evaluate --include-oos` menghasilkan keputusan ML per bar yang dapat dicek
oleh backtest melalui `--oos`. Lihat [panduan backtest](docs/BACKTEST_GUIDE.md).

`benchmark --dataset data/benchmark.json --output reports/benchmark.json`
membandingkan strategi pada fold OOS dan final holdout, dengan stress biaya,
hasil per regime/sesi, rolling performance, dan bootstrap trade.
Lihat [kontrak benchmark AU-025](docs/BACKTEST_GUIDE.md#benchmark-oos-stress-biaya-dan-monte-carlo-au-025).

`export-signals --oos reports/oos.json --output reports/replay.csv` mengekspor
satu fold prediksi OOS untuk Strategy Tester lokal dalam mode signal-only. Lihat
[kontrak dan setup replay](docs/BACKTEST_GUIDE.md#replay-prediksi-oos-di-strategy-tester-au-024).
33 seed issue tersedia di [backlog](docs/ISSUES_BACKLOG.md).

```powershell
.\.venv\Scripts\python.exe scripts/publish_issues.py --dry-run --provider auto
# Publikasi setelah review dengan CLI provider yang sudah terautentikasi
.\.venv\Scripts\python.exe scripts/publish_issues.py --publish --provider auto
.\scripts\compile_mql5.ps1 -MetaEditor 'C:\Program Files\MetaTrader 5\metaeditor64.exe'
```

Publisher membaca `origin` dan memilih `gh` untuk github.com atau `glab` untuk
gitlab.com, termasuk proyek dalam subgroup GitLab. Provider eksplisit harus cocok
dengan remote. Dry-run default berjalan tanpa jaringan dan memvalidasi seluruh
33 berkas seed. Publikasi membaca body dari Markdown, melewati marker AU yang
sudah ada di issue terbuka atau tertutup, dan melaporkan jumlah dibuat serta
dilewati. Marker ganda di remote menghentikan publikasi sebelum pembuatan issue.
Jika run melaporkan `INCOMPLETE`, jalankan ulang secara berurutan agar inventaris
dibaca ulang. Jalankan satu publisher per repo karena API tidak menyediakan
pembuatan issue yang atomik berdasarkan marker AU.

`--label` opsional dan dapat diulang untuk setiap label pada issue yang baru
dibuat. GitHub memerlukan label yang sudah ada. GitLab dapat membuat label proyek
yang belum ada ketika memberi label pada issue baru. Publikasi seed melewati
issue yang sudah ada beserta label dan statusnya.
Penyelesaian issue milik akun sendiri melalui publisher memerlukan
`--complete AU-031 --pull-request <nomor> --publish` pada GitHub. Tanpa
`--publish`, penyelesaian tetap dry-run. Publisher memverifikasi PR sudah merged
ke `main` repo ini dan memiliki
baris `Issue: #<issue>` (atau closing keyword GitHub). Issue milik orang lain ditolak.

Runner compile memakai workspace unik di `reports/mql5/`, timeout default
120 detik, dan exit 0/1/2 untuk PASS/FAIL/NOT RUN. Path log serta EX5 dicatat
di `reports/mql5-status.txt`; lihat panduan instalasi sebelum menyalin hasilnya
ke terminal. Tes compiler mock tidak menjadi bukti compile MetaEditor nyata.

Lihat [laporan tes](docs/TEST_REPORT.md), [instalasi MT5](docs/INSTALL_WINDOWS_MT5.md),
dan [aturan risiko](docs/RISK_MANAGEMENT.md). Leverage adalah pengaturan broker.
Untuk observasi broker demo, gunakan [checklist forward dan checker bukti](docs/DEMO_FORWARD_TEST.md).
Belum ada hasil training v3 dengan histori broker, backtest broker, atau forward demo terverifikasi.
Lisensi distribusi belum ditetapkan pemilik repo.
