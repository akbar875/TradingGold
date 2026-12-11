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
