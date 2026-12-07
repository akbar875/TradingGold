# Handoff fondasi Aurum 0.3.0rc1

Kandidat ini untuk pengujian instalasi dan observasi signal-only. Versi paket
Python dan runtime adalah `0.3.0rc1`. MetaEditor tetap menampilkan versi
properti EA `3.00`. Identitas build yang mengikat keduanya adalah SHA commit
Git lengkap di `release-manifest.json`. Gunakan [changelog](../CHANGELOG.md)
untuk perubahan dan [laporan tes](TEST_REPORT.md) untuk bukti per skenario.

## Bangun dan periksa arsip di Windows

Jalankan dari clone Aurum dengan Git dan Python 3.11+ yang tersedia. Gunakan
SHA commit lengkap dari run CI yang hendak direproduksi. CI Windows 3.12
mengunggah ZIP sumber dan checksum setelah suite offline lulus.

```powershell
$commit = git rev-parse HEAD
$zip = "reports/aurum-0.3.0rc1-source.zip"
python scripts/release_bundle.py build --ref $commit --archive $zip
python scripts/release_bundle.py verify --ref $commit --archive $zip
Get-FileHash -Algorithm SHA256 -LiteralPath $zip
```

`build` membaca file yang diizinkan dari commit Git dan memerlukan tujuan baru.
`verify` membangun ulang byte ZIP dan membandingkannya dengan arsip yang
diserahkan. Urutan file, metadata ZIP, dan timestamp ditetapkan; ZIP memakai
metode stored tanpa kompresi. Manifest memuat SHA-256 tiap file sumber dan
kedua versi. Perubahan working tree atau timestamp lokal tidak memengaruhi
hasil. Exit `0` berarti operasi lulus. Exit `1` menandai kegagalan seperti ref
atau versi invalid, file wajib hilang, baseline berubah, atau ZIP berbeda.

Penerima paket bisa membandingkan `Get-FileHash` dengan file `.sha256` dari run
CI tepercaya dan mencocokkan commit manifest dengan run tersebut. Ekstrak ke
folder kosong, buka PowerShell di folder hasil ekstraksi, lalu jalankan
`scripts/setup_windows.ps1` dan `scripts/test_offline.ps1`. Ikuti [panduan
instalasi](INSTALL_WINDOWS_MT5.md#compile-dan-pasang-ea) untuk menghasilkan EX5
baru dari source dan [panduan chart](INSTALL_WINDOWS_MT5.md#verifikasi-pada-chart-demo)
untuk pemeriksaan signal-only pada terminal demo.

## Risiko dan batas pengujian

| Risiko | Kontrol dan bukti |
| --- | --- |
| Source, ZIP, atau EX5 tertukar | Cocokkan commit dan SHA-256 sebelum ekstraksi. Build memakai daftar path Git yang diizinkan dan memeriksa enam hash baseline. Compile melalui runner yang memerlukan log baru berisi 0 error dan 0 warning serta EX5 baru. Paket sumber mengecualikan EX5 dan log compile. |
| Data pribadi terbawa saat handoff | Paket mencakup source, konfigurasi contoh, dokumentasi, preset, tes, dan enam baseline bersejarah. Dari direktori runtime, hanya placeholder `.gitkeep` yang masuk. Kredensial, histori broker, model, dan log observasi disimpan di luar arsip. Review daftar file manifest sebelum membagikan paket. |
| Order tak disengaja | Kedua preset memakai `SignalOnly=true`, `AutoTrade=false` dan `DemoOnly=true`. Biarkan algo trading terminal nonaktif untuk observasi default. Hanya EA memiliki jalur order demo opt-in. News unknown atau AI invalid ketika diwajibkan memblokir entry baru. [Kontrak risiko](RISK_MANAGEMENT.md) |
| Bukti sintetis dianggap hasil broker | Gunakan [checklist forward](DEMO_FORWARD_TEST.md) untuk sesi demo terpisah. Dashboard masih menampilkan empty states read-only. Kinerja broker dan hasil trading belum tervalidasi. |

Distribusi publik menunggu keputusan lisensi dari pemilik repo. Simpan bukti
pengujian akun secara lokal dengan masking sesuai runbook.

## Checklist gate

| Gate PRD | Status untuk handoff fondasi |
| --- | --- |
| R1 · Fondasi | Struktur, konfigurasi, 33 seed, dan suite offline tersedia. Cocokkan hasil CI dengan commit paket. |
| R2 · Signal-only | Default, gate, dan nol submit tercakup regresi offline. Observasi chart dan nol order pada feed demo `NOT RUN`. |
| R3 · Demo auto | Compile sumber kandidat tercatat `PASS` dengan log dan EX5 baru pada [laporan AU-032](TEST_REPORT.md#au-032--handoff-kandidat-fondasi). Fill, stop broker dan recovery pada sesi demo `NOT RUN`. |
| R4 · ML dan riset | Walk-forward, backtest biaya, bridge dan replay memiliki bukti offline atau fixture native. Evaluasi dengan histori broker dan replay end-to-end Strategy Tester `NOT RUN`. AU-026 masih `IN_PROGRESS`. |
| R5 · Handoff | Cocokkan manifest, checksum, dua build independen, smoke test dari ekstraksi dan laporan suite. Semua 25 P0 tercatat selesai pada [backlog](ISSUES_BACKLOG.md), dengan batas bukti per issue. AU-033 menerapkan safeguard fase A dan [gate manual review](RISK_MANAGEMENT.md#gate-review-manual). Live tetap OFF. |

Gunakan [gate PRD](../PRD_AURUM_EXPERT_AI_MT5_V3.md#195-release-gates) untuk
review lanjutan. Catat kegagalan sebagai `FAIL` dan tes yang belum dijalankan
sebagai `NOT RUN` beserta alasan. Gunakan [laporan verifikasi](TEST_REPORT.md)
untuk mengetahui bukti yang telah dikumpulkan.
