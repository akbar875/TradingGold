# Pemantauan XAU/USD di Vercel

Panel browser membaca `/api/market` setiap 15 detik. Fungsi
`/api/market-refresh` membuat snapshot tanpa bergantung pada tab browser.
Panel menampilkan **BIAS BUY**, **BIAS SELL**, atau **TUNGGU**, waktu tutup
candle dalam WIB, dan ringkasan berita jika tersedia. Status bersifat
indikatif. Batas fase A dan default signal-only EA tetap berlaku.

## Aktivasi

1. Di pengaturan proyek Vercel, tambahkan variabel berikut sebagai rahasia
   server. Pilih lingkungan Production untuk cron Vercel dan Preview jika
   halaman preview juga harus membaca snapshot.

   | Variabel | Kegunaan |
   | --- | --- |
   | `TWELVE_DATA_API_KEY` | Akses Twelve Data ke XAU/USD M1 |
   | `TRADING_ECONOMICS_API_KEY` | Akses berita global dan kalender AS |
   | `OPENAI_API_KEY` | Klasifikasi dan ringkasan berita dengan Responses API |
   | `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` | Penyimpanan snapshot, cache AI, dan pengunci refresh |
   | `CRON_SECRET` | Rahasia acak untuk otorisasi permintaan refresh |
   | `OPENAI_MODEL` | Opsional. Default `gpt-4.1-mini` |

2. Redeploy agar fungsi menerima variabel. Untuk menjalankan tiap menit saat
   web ditutup, pilih salah satu penjadwal.

   - **Vercel Pro atau Enterprise**. Tambahkan
     `"crons": [{"path":"/api/market-refresh","schedule":"* * * * *"}]`
     sebagai properti top-level `vercel.json` dan deploy branch produksi.
     Cron bawaan berjalan hanya untuk deployment produksi. Untuk menampilkan
     snapshot produksi di preview, sambungkan preview ke Redis yang sama.
     [Batas cron](https://vercel.com/docs/schedules/cron-jobs/usage-and-pricing)
     [Perilaku deployment](https://vercel.com/docs/schedules/cron-jobs/manage-cron-jobs)
   - **Penjadwal HTTP eksternal**. Kirim `POST /api/market-refresh` setiap menit
     dengan header `Authorization: Bearer <CRON_SECRET>`. Jika URL preview
     dilindungi login, penjadwal juga memerlukan bypass automation dari pengaturan
     Vercel. Simpan rahasia sebagai header pada penjadwal.
     [Deployment Protection](https://vercel.com/docs/deployment-protection/methods-to-bypass-deployment-protection/protection-bypass-automation)

3. Periksa respons `UPDATED` pada fungsi refresh dan waktu candle di panel.
   Verifikasi paket penyedia mendukung feed yang dibutuhkan dan frekuensi
   tersebut. Feed tertunda bisa menghasilkan **TUNGGU**. Jalur OpenAI memakai
   cache hingga 10 menit untuk batch artikel yang sama. Panduan integrasi dan
   pembuatan API key tersedia di [OpenAI Developer Quickstart](https://developers.openai.com/api/docs/quickstart).

Cron satu menit sengaja belum dipasang pada config preview agar build tetap
kompatibel dengan Vercel Hobby. Deployment tanpa koneksi menampilkan **TUNGGU**.

## Aturan keputusan

- Harga memakai candle M1 UTC yang tertutup, EMA 9/21 dan momentum lima menit.
  Candle terakhir harus berumur kurang dari tiga menit dan histori harus kontigu.
- Kalender memakai rilis AS berpengaruh tinggi. Entry ditahan hingga 30 menit
  sesudah rilis dan sejak 30 menit sebelumnya. Rilis dengan jam perkiraan
  memblokir pada tanggal UTC terkait. Kalender gagal atau format invalid
  menghasilkan **TUNGGU**.
- AI hanya meringkas dan mengklasifikasi artikel makro relevan yang sudah terbit
  dalam enam jam terakhir. Hasil kosong, format invalid, atau layanan gagal
  menghasilkan **TUNGGU**. Bias muncul ketika tren dan konteks berita sama arah.
- Snapshot kedaluwarsa paling lambat dua menit setelah refresh dan lebih cepat
  bila harga, kalender, atau berita melewati batas kesegarannya. Feed XAU/USD
  dipakai untuk pemantauan. Chart, TP/SL, simulasi 2.048 lintasan, saldo, dan
  posisi paper di bawahnya memakai feed sintetis sendiri. Bot tidak mengirim order
  atau melakukan validasi keuntungan memakai biaya dan tick broker.
