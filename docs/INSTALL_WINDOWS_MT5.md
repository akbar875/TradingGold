# Instalasi Windows dan MT5

## Siapkan Python dan terminal

1. Ambil repo dan jalankan [setup PowerShell](../README.md#mulai-di-windows) dari
   root repo. Doctor harus keluar dengan kode `0`, `OFFLINE / BROKER_NOT_CHECKED`,
   `action=WAIT` dan `execution_available=false`. Periksa [FAQ](TROUBLESHOOTING.md)
   jika setup berhenti.
2. Buka MetaTrader 5 Desktop dari broker, login ke akun **demo**, lalu buka
   **Market Watch** (`Ctrl+M`). Buka **Symbols** dari menu klik kanan jika emas
   belum terlihat, pilih simbol yang tersedia, dan tampilkan di Market Watch.
   Gunakan nama persis, misalnya `XAUUSDm` jika itulah nama di broker, untuk chart
   dan `--symbol` di Python. Chart untuk verifikasi memakai M15.
3. Di terminal yang akan diuji pilih **File > Open Data Folder**. Catat lokasi
   folder data ini untuk `MQL5\Experts` dan `MQL5\Include`. Bridge memakai
   `Files` di bawah `commondata_path`. Di terminal, pilih **File > Open Shared
   Data Folder** untuk membuka folder `Common`, lalu buka `Files`. Lihat
   [panduan MetaQuotes](https://www.mql5.com/en/book/common/files) dan
   [kontrak bridge](SIGNAL_SCHEMA.md#format-dan-transaksi-file).

## Compile dan pasang EA

Jalankan dari root repo. Ganti lokasi MetaEditor sesuai instalasi broker dan
masukkan path folder data yang dibuka pada langkah sebelumnya.

```powershell
$dataFolder = Read-Host 'Path dari File > Open Data Folder'
$metaEditor = 'C:\Program Files\MetaTrader 5\metaeditor64.exe'
.\scripts\compile_mql5.ps1 -MetaEditor $metaEditor -StandardInclude (Join-Path $dataFolder 'MQL5\Include')
```

Script menyalin source dan Include ke workspace unik
`reports/mql5/<run-id>/MQL5/`, lalu memakai `/compile`, `/include` dan `/log`
sesuai [CLI resmi MetaEditor](https://www.metatrader5.com/en/metaeditor/help/beginning/integration_ide).
Runner mengambil standard library dari `MQL5/Include` di samping executable.
Jika data terminal berada di direktori profil Windows, gunakan
`-StandardInclude <folder-data-terminal>/MQL5/Include`.
Untuk compile satu file, MetaEditor dapat mengembalikan proses exit 1.
Runner memeriksa ringkasan compiler dan EX5 baru sebelum melaporkan PASS.
Tidak menginstal atau menjalankan terminal, tidak mengubah EX5 lama di source,
dan tidak menyalin hasil build ke terminal. Lokasi log dan EX5 hasil build
dicetak pada `reports/mql5-status.txt`; setelah PASS, salin EX5 tersebut ke
folder `MQL5/Experts` terminal secara manual.

Runner exit `0` / `PASS` membutuhkan proses MetaEditor exit `0` atau `1`, tepat
satu ringkasan log dengan 0 errors dan 0 warnings, serta EX5 baru yang tidak
kosong. Log UTF-16 dengan BOM didukung. Ringkasan ambigu, error, warning,
log hilang, dan artifact lama/kosong
menghasilkan exit 1 / FAIL dengan reason code. Compiler tidak tersedia
menghasilkan exit 2 / NOT RUN (`COMPILER_UNAVAILABLE`). Status lama dibatalkan
sebelum validasi atau peluncuran, sehingga launch failure tidak mempertahankan
PASS sebelumnya. Timeout default 120 detik (rentang 1..600) menghentikan proses
compiler yang diluncurkan runner dan menghasilkan `COMPILER_TIMEOUT` / exit 1.

Tes Windows memakai compiler fixture; PASS tes tersebut hanya membuktikan
kontrak runner, bukan kompilasi EA oleh MetaEditor. Kompilasi nyata tetap
NOT RUN bila MetaEditor tidak tersedia.

`METAEDITOR_PATH` dapat ditentukan melalui environment. Gunakan input EA atau
file `.set` untuk pengaturan MT5 dan YAML untuk pengaturan Python.

## Verifikasi pada chart demo

1. Setelah `COMPILE_VERIFIED`, gunakan path `artifact` pada `reports/mql5-status.txt`
   untuk menyalin EX5 ke `MQL5\Experts` di folder data terminal. Di **Navigator**,
   klik kanan **Expert Advisors > Refresh**, lalu pasang Aurum pada chart M15
   simbol emas yang dipilih di Market Watch.
2. Di tab **Inputs**, pilih **Load**, buka
   [`Signal_Only.set`](../mt5/Presets/Signal_Only.set), lalu periksa tiga nilai
   berikut sebelum menekan OK.

   | Input | Nilai |
   |---|---|
   | `InpSignalOnly` | `true` |
   | `InpEnableAutoTrade` | `false` |
   | `InpDemoOnly` | `true` |

   [`Demo_Conservative.set`](../mt5/Presets/Demo_Conservative.set) saat ini memakai
   nilai input yang sama. Untuk sesi awal, biarkan tombol **Algo Trading** dan
   opsi **Allow Algo Trading** pada EA tetap mati. Pertahankan `InpRequireNewsFilter=true`,
   `InpTesterNewsFixture=false`, `InpProvisionDemoExecutionState=false` dan `InpPartialTp=false`.
3. Periksa nama simbol di header. Saat history dan tick siap, tunggu penutupan
   M15 dan periksa waktu bar sumber, keputusan dan alasannya. `WAIT` pada warmup
   atau saat gate memblokir entry adalah hasil yang sah. Panel juga dapat
   menampilkan `BUY` atau `SELL` sebagai rencana indikatif di signal-only. News
   unknown yang diwajibkan harus memblokir keputusan arah. AI yang diwajibkan
   dan belum valid harus menghasilkan `WAIT`. Default AI opsional dapat menampilkan
   `RULES_ONLY` dengan gate lain tetap aktif. [Kontrak AI](SIGNAL_SCHEMA.md#input-ea-dan-fallback)
4. Bandingkan tab **Trade** dan **History** sebelum dan sesudah sesi, serta periksa
   tab **Experts** dan **Journal**. Catat versi build, simbol, timeframe, mode,
   keputusan atau reason code, dan jumlah order/deal Aurum baru yang harus nol.
   Gunakan waktu sesi untuk membatasi pemeriksaan dan mask identitas akun di bukti.
   Jika terminal, akun demo, tick atau history tidak tersedia, catat skenario
   yang tertunda sebagai `NOT RUN` dengan alasannya.

Chart menampilkan tipe akun, `LIVE: DISABLED` dan status order pada baris atas.
Pertahankan `InpLiveTradingConfirmation` kosong. Pengujian chart dan broker
menggunakan akun demo. [Safeguards AU-033](RISK_MANAGEMENT.md#safeguards-live-dan-manual-review-au-033)

### Sesi demo-auto terpisah

Jika menjadwalkan sesi eksekusi demo, gunakan satu mesin per akun dan ikuti
[prosedur AU-014](RISK_MANAGEMENT.md#eksekusi-demo-au-014). Untuk akun demo baru,
provision jurnal dalam signal-only sampai `EXECUTION_STATE_READY`, lalu kembalikan
input provision ke `false`. Jalur eksekusi memeriksa izin Algo Trading global,
izin EA, izin akun untuk trading dan Expert Advisor, serta mode demo aktual.
Gunakan [FAQ](TROUBLESHOOTING.md) untuk gate yang memblokir dan retcode yang ambigu.
Strategy Tester dapat memeriksa diagnostik closed-bar; bukti eksekusi broker
memerlukan terminal demo.
Untuk observasi lintas sesi dan pencatatan bukti per skenario, gunakan
[checklist forward demo](DEMO_FORWARD_TEST.md).

## Diagnostik dan history Python

Pasang ekstra `[mt5]` sesuai README. Gunakan terminal demo yang sudah login dan
nama simbol persis, misalnya `XAUUSDm`. Adapter memakai sesi yang ditemukan
terminal melalui `initialize()`. Pemilihan simbol bisa menambahkannya ke Market
Watch. Keluaran CLI tetap memakai `action=WAIT` dan `execution_available=false`.

```powershell
.\.venv\Scripts\python.exe -m pip install -e '.[mt5]'
$symbol = Read-Host 'Nama persis simbol emas di Market Watch'
.\.venv\Scripts\python.exe -m aurum.cli doctor --symbol $symbol
.\.venv\Scripts\python.exe -m aurum.cli fetch-data --symbol $symbol --timeframe M15 --bars 2
```

Dengan izin Algo Trading mati, `doctor` dapat melaporkan `MT5_TRADE_NOT_ALLOWED`.
Gunakan `fetch-data` untuk memeriksa pembacaan history tanpa mengaktifkan izin trading.

- `doctor --offline` melaporkan `OFFLINE / BROKER_NOT_CHECKED`, exit 0.
- `doctor --symbol XAUUSDm` melaporkan koneksi, izin terminal/akun/simbol,
  snapshot akun dengan login masked, mata uang, leverage dan margin aktual,
  properti simbol sesuai broker, serta bid/ask dan spread dalam points. Login
  satu atau dua digit ditutup seluruhnya. Leverage 1:2000 hanya dilaporkan
  sebagai kecocokan pada mode signal-only.
- Doctor meminta dua candle dari posisi 1 per timeframe M15/H1/H4 dan memeriksa keberadaan
  direktori `Files` di `commondata_path` tanpa menulis atau mencetak path tersebut.
  Tick harus berumur 0–120 detik dan memiliki bid positif serta ask minimal
  sebesar bid. Quote dengan ask sama seperti bid dilaporkan sebagai spread nol.
  Doctor mengembalikan exit 0 dengan `CONNECTED / DIAGNOSTICS_ONLY` jika
  pemeriksaan tersebut siap. Exit 1 dengan `NOT_READY` menyertakan reason code
  dan status per pemeriksaan yang sempat berjalan. Freshness model belum
  tersedia dan tetap dilaporkan sebagai `NOT_IMPLEMENTED`.
- `fetch-data --symbol XAUUSDm --timeframe M15 --bars 2` menerima
  M15/H1/H4 dan 1–100.000 bar. Default M15 dan 10.000 bar. Exit 0
  mengembalikan `READY`, metadata sumber/simbol/timeframe/point, dan candle
  OHLC, tick volume, `spread` dalam broker points dan `spread_price` dalam satuan
  harga. Field `time` adalah timestamp open UTC dalam detik Unix. Data ini bisa dibaca saat izin
  trading dimatikan. Argumen invalid exit 2, kegagalan baca/validasi exit 1
  tanpa kumpulan candle parsial.

### Kualitas candle dan snapshot UTC

- Kedua perintah memeriksa ulang penutupan candle dan identitas sesi. Candle
  duplikat atau mundur, interval overlap, OHLC invalid, tick volume negatif
  atau noninteger, dan spread negatif, pecahan atau nonfinite ditolak.
  Harga yang menyimpang dari close sebelumnya atau memiliki range terhadap
  open melebihi `history_max_bar_move_percent` menghasilkan `DATA_BAR_OUTLIER`.
  Default heuristik mutu data ini 10%. Candle pertama memakai open sebagai
  referensi harga. Ambang berlaku juga setelah penutupan sesi.
- `history_session_closures_utc` berisi pasangan `[mulai, selesai]` dalam detik
  Unix UTC untuk simbol broker yang sedang diaudit. Urutkan interval menurut
  waktu dan gabungkan interval yang bersinggungan. Jadwal default kosong.
  Tambahkan jadwal broker yang sudah diverifikasi melalui `--config`,
  termasuk libur, jeda harian dan perubahan DST yang relevan dengan history.
  Gap menjadi `SCHEDULED_CLOSURE` bila seluruh rentangnya tercakup. Gap lain
  menjadi `UNKNOWN` dan menghasilkan `NOT_READY / DATA_GAP_UNEXPLAINED`.
  `history.gaps` memuat awal gap dan waktu open berikutnya.
  `gap_timestamps_utc` tetap memuat waktu open sesudah gap. Batas history
  bergantung pada broker dan **Max. bars in chart**.
- Formula spread history adalah `spread_price = spread × point`. Spread nol
  diekspor dengan `spread_price: null` karena biaya historisnya tidak diketahui.
  Snapshot dengan spread nol pada candle M15 terbaru menghasilkan
  `DATA_SPREAD_UNAVAILABLE`. Quote bid sama dengan ask tetap bisa dilaporkan
  untuk diagnostik koneksi.
- Doctor melaporkan `closed_snapshot` hanya saat data lolos pemeriksaan.
  Waktu keputusan adalah waktu tutup candle M15. H1/H4 dengan waktu tutup
  setelah batas itu dikeluarkan sebelum nilai OHLCV dipakai, sehingga
  `evaluated_bars` bisa lebih kecil dari `received_bars`. Waktu tutup
  dihitung sebagai open UTC ditambah durasi nominal timeframe. Snapshot
  mengembalikan `WARMUP` bila jumlah bar yang tersedia belum mencapai
  minimum yang diminta pemanggil. Pengambilan history yang terlalu pendek
  tetap mengembalikan `HISTORY_INSUFFICIENT`.
- History dianggap `DATA_STALE` ketika umur penutupan terakhir mencapai satu
  interval timeframe. Fetch memakai waktu baca UTC. Konfirmasi H1/H4 di doctor
  memakai waktu keputusan M15. Pasar yang sedang tutup tetap bisa menghasilkan
  `DATA_STALE`. Snapshot merupakan input untuk engine sinyal fase berikutnya.
  [Referensi MetaQuotes tentang posisi bar dan batas history](https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesfrompos_py).
