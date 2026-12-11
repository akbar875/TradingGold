# Chart Exness 15 detik di Vercel

Chart Exness menampilkan harga USD dan menggunakan WIB untuk label waktu.
Candle dibentuk dari harga Bid. Ask dan spread tampil bersama Bid sebagai
quote dari tick yang sama dalam arsip, atau sebagai harga penutupan candle
yang sama dari API. Mode paper memakai chart sintetis sendiri.

Halaman membuka tab **TradingView** sebagai referensi harga pasar. Widget
resmi menampilkan `OANDA:XAUUSD`, dengan interval awal 1 menit. Candle dan
quote pada widget mengikuti feed OANDA. Untuk membandingkan harga akun,
gunakan tab **Exness** dan cocokkan simbol, waktu, serta jenis harga Bid/Ask.
TradingView di dalam Exness Terminal menyediakan fitur chart pada platform
Exness. [Cakupan widget TradingView](https://www.tradingview.com/widget-docs/markets/worldwide/) ·
[Panduan chart Exness](https://get.exness.help/hc/en-us/articles/360013671560-Exness-Terminal-Trading-guide)

## Harga order paper di tab TradingView

Atur `OANDA_API_TOKEN`, `OANDA_ACCOUNT_ID`, dan `OANDA_ENV=practice` di variabel
server preview Vercel lalu redeploy untuk memakai Bid/Ask dari endpoint harga
`XAU_USD`. Opsi `OANDA_ENV=live` memilih host harga live untuk permintaan GET
saja. Widget TradingView dan API akun bisa menampilkan waktu pembaruan atau
jenis quote yang berbeda. [Endpoint harga OANDA](https://developer.oanda.com/rest-live-v20/pricing-ep/)

Jika API belum tersambung, buka **Masukkan harga chart secara manual** dan
masukkan harga tengah yang terlihat di widget. Simulator menambahkan spread
paper 0,320 USD, sehingga harga BUY dan SELL berjarak ±0,160 USD dari angka itu.
Kutipan manual kedaluwarsa setelah 60 detik. Kutipan OANDA kedaluwarsa setelah
20 detik. BUY masuk di Ask dan SELL di Bid. Kolom TP/SL kosong dihitung dari
jarak SL yang dipilih dengan target 1,5 kali jarak itu. Posisi dinilai dan
ditutup memakai sumber harga saat posisi dibuat. Jika sumber kedaluwarsa,
nilai terakhir tetap ditampilkan dan penutupan menunggu kutipan baru. Pemicu
otomatis mengevaluasi kutipan selama halaman terbuka dan simulasi berjalan.
Semua fill dicatat sebagai order paper di browser.

## Riset deep learning di tab TradingView

Tab TradingView menampilkan evaluasi historis `XAUUSDm` dari Exness, sementara
widget menampilkan chart OANDA. Monte Carlo 2.048 skenario ada di tab
**Simulasi paper**. Panel riset berisi metrik historis dan tidak membuat sinyal
atau order untuk chart saat ini.

- Arsip Exness diubah menjadi candle M1 Bid/Ask. Model menerima return
  midpoint, range dan spread relatif dari 24 candle tertutup. Input dan label
  tidak menyeberangi menit yang hilang atau batas hari UTC.
- Deep MLP memiliki tiga lapisan tersembunyi berukuran 64, 32, 16. Skala fitur
  dipelajari dari training. Pembelajaran tanpa shuffle dengan early stopping
  berdasarkan log loss validasi. Regresi logistik dan kelas mayoritas dipakai
  sebagai pembanding pada sampel uji yang sama.
- Uji awal memakai satu sesi pada 10 Desember 2026. Data latih 00.00–07.00,
  validasi 07.00–10.00, dan uji 10.00–13.00 UTC. Jendela input dan label
  dibentuk di dalam masing-masing blok. Evaluasi menghitung akurasi,
  macro-F1, log loss, dan hasil per posisi.
  Ambang label BUY/SELL memakai hasil positif setelah spread saat masuk pada
  penutupan M1 berikutnya dan keluar 15 menit kemudian. Selain itu label WAIT.
  Perhitungan P/L menghindari posisi yang tumpang tindih. Sampel klasifikasi
  bisa bertumpang tindih. Komisi, slippage, dan eksekusi nyata belum diuji.
- Hanya ringkasan agregat yang dipublikasikan di Vercel. Untuk mengulang,
  simpan arsip ZIP Exness `XAUUSDm` tanggal 10 Desember 2026 dalam folder data
  yang diabaikan Git dan jalankan dengan dependensi proyek `[ml]`.

  ```powershell
  python scripts/research_scalping.py data/XAUUSDm-2026-12-10.zip web-demo/scalping-research.json
  ```

  [Exness Tick History](https://www.exness.com/tick-history/) ·
  [Validasi deret waktu](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html)

## Arsip tanpa kredensial

- **Lihat data screenshot** membuka arsip publik XAUUSDm tanggal 10 Desember
  2026, hingga tick 19:59:26,173 WIB. Pada tick itu Bid 3776.672 dan Ask
  3776.872. Tombol membaca ZIP langsung dari arsip Exness saat diklik.
- Untuk momen lain, unduh arsip harian dari [Exness Tick History](https://www.exness.com/tick-history/),
  ekstrak ZIP, dan pilih CSV yang berisi `Symbol`, `Timestamp`, `Bid`, `Ask`.
  Masukkan batas waktu WIB untuk mengulang chart historis hingga detik tertentu.
  Pemrosesan CSV berlangsung di browser. Data historis ditandai **ARSIP CSV**.
- Pilih simbol atau tipe akun yang sesuai. Exness menyediakan arsip berbeda
  untuk tipe akun yang berbeda. [Suffix Exness](https://get.exness.help/hc/en-us/articles/360014560220-Account-type-suffixes)

## Pembaruan otomatis dari akun Exness

Untuk akun yang memenuhi syarat, buat API key dengan scope **Trading Read-only**
di Exness Personal Area. Ikuti panduan Exness untuk mendapatkan Access Point
akun. Simpan konfigurasi sebagai environment variable server pada deployment
preview yang dilindungi. [Key Management Exness](https://www.exness-api.com/authentication/api-key-and-host-setup) ·
[Access Point discovery](https://www.exness-api.com/documentation/access-point-host-discovery)

| Variabel | Isi |
| --- | --- |
| `EXNESS_ACCESS_POINT` | URL HTTPS Access Point untuk akun yang dipilih |
| `EXNESS_ACCOUNT_ID` | ID akun yang diizinkan oleh API key |
| `EXNESS_API_KEY` | ID API key Trading Read-only |
| `EXNESS_PRIVATE_KEY_HEX` | Kunci privat Ed25519 128 karakter hex dari Exness |
| `EXNESS_SYMBOL` | ID instrumen emas persis seperti yang dikenali API akun |

Setelah redeploy, **Periksa feed** meminta candle `S15` melalui endpoint resmi
Exness dengan `price_type=both`. Saat aktif, browser meminta snapshot setiap
15 detik. Chart menampilkan candle yang sudah tutup. Harga saat candle baru
masih berjalan di aplikasi Exness dapat bergerak lebih dulu. Sumber ini
independen dari worker AI, dan akses server hanya memakai endpoint data harga.
[Referensi candle Exness](https://www.exness-api.com/reference/trading/get-candle-history)
