# Pemantauan XAU/USD di Vercel

Panel browser membaca `/api/market` setiap 15 detik. Fungsi
`/api/market-refresh` membuat snapshot tanpa bergantung pada tab browser.
Panel menampilkan **BIAS BUY**, **BIAS SELL**, atau **TUNGGU**, waktu tutup
candle dalam WIB, dan ringkasan berita jika tersedia. Status bersifat
indikatif. Batas fase A dan default signal-only EA tetap berlaku.

## Worker 24 jam dengan Qwen dan Ollama

Jalur self-hosted memakai **Qwen3-4B** (`qwen3:4b`) dengan thinking mode
dan validasi hasil JSON. Model dijalankan di server sendiri. Vercel hanya
membaca hasil dari Redis. Worker menjalankan satu siklus segera saat mulai,
lalu mencoba setiap 60 detik selama host aktif. Jika suatu siklus lebih lama
dari 60 detik, siklus berikutnya menunggu siklus tersebut selesai. Docker
menjalankan ulang worker jika proses berhenti dan memulainya kembali saat
Docker aktif setelah reboot, kecuali layanan dihentikan manual. Kualitas dan
latensi model belum dibandingkan dengan GPT-6.2 Sol pada data berita proyek.
[Kartu model Apache 2.0](https://huggingface.co/Qwen/Qwen3-4B) ·
[Thinking di Ollama](https://docs.ollama.com/capabilities/thinking)

1. Di server yang tetap menyala, siapkan Docker Compose dan file lokal
   `.env.market-worker` berisi `TWELVE_DATA_API_KEY`, `TRADING_ECONOMICS_API_KEY`,
   `UPSTASH_REDIS_REST_URL`, dan `UPSTASH_REDIS_REST_TOKEN`. `OLLAMA_MODEL`
   opsional. Gunakan Redis yang sama di Vercel; hanya dua variabel Upstash
   diperlukan di Vercel untuk jalur ini. Gunakan satu penulis snapshot dan
   nonaktifkan penjadwal Vercel untuk Redis tersebut.
2. Jalankan Ollama, ambil bobot model, lalu jalankan worker.

   ```sh
   docker compose -f compose.market-worker.yaml up -d ollama
   docker compose -f compose.market-worker.yaml exec ollama ollama pull qwen3:4b
   docker compose -f compose.market-worker.yaml up -d market-worker
   docker compose -f compose.market-worker.yaml logs --tail 20 market-worker
   ```

   Jika `OLLAMA_MODEL` diubah, sesuaikan nama model pada perintah `pull`.
   Bobot model sekitar 2,5 GB pada Ollama. Docker membatasi Ollama hingga
   5 GiB dan dua CPU, serta proses worker hingga 192 MiB dan setengah CPU.
   Ollama membatasi satu model dan satu inferensi serentak. Model dapat
   dilepas dari RAM setelah 90 detik idle. Sediakan ruang tambahan untuk
   image Docker. Jalankan pengukuran latensi di host sebelum
   mengandalkan interval satu menit. Jika inferensi lewat 75 detik atau
   hasilnya tidak valid, worker menghasilkan **TUNGGU**.
   [Distribusi model Ollama](https://ollama.com/library/qwen3:4b)

3. Periksa log `UPDATED` dan waktu candle di panel. Perintah
   `docker compose -f compose.market-worker.yaml stop` menghentikan layanan.
   Saat worker berhenti atau server mati, snapshot kedaluwarsa dan web
   beralih ke **TUNGGU**. Panel ini hanya baca dan tidak menggunakan kunci broker.

## Qwen terkelola tanpa host sendiri

Dalam jalur ini, penjadwal menjalankan fungsi Vercel yang memakai
Qwen3.6-27B melalui OpenRouter. Browser hanya membaca snapshot. Bobot model
dan inferensi berada di penyedia, sehingga PC boleh dimatikan. Aktivasi
membutuhkan akses penyedia dan penjadwal. Periksa kuota serta biaya sebelum
mengaktifkan job setiap menit. Opsional, gunakan jalur OpenAI lama yang ada
di tabel berikut. [Model OpenRouter](https://openrouter.ai/qwen/qwen3.6-27b)

1. Di pengaturan proyek Vercel, tambahkan variabel berikut sebagai rahasia
   server. Pilih lingkungan Production untuk cron Vercel dan Preview jika
   halaman preview juga harus membaca snapshot.

   | Variabel | Kegunaan |
   | --- | --- |
   | `TWELVE_DATA_API_KEY` | Akses Twelve Data ke XAU/USD M1 |
   | `TRADING_ECONOMICS_API_KEY` | Akses berita global dan kalender AS |
   | `MARKET_AI_PROVIDER` | Gunakan `openrouter` untuk Qwen terkelola. Default lama `openai` |
   | `OPENROUTER_API_KEY` | Wajib untuk Qwen terkelola |
   | `OPENAI_API_KEY` | Wajib hanya untuk jalur OpenAI |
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
   tersebut. Feed tertunda bisa menghasilkan **TUNGGU**. Analisis AI memakai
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
  posisi paper di bawahnya memakai feed sintetis sendiri. Harga penutupan M1
  di panel pemantauan bisa berbeda dari Bid/Ask pada aplikasi broker, dan
  arah tren M1 bisa berbeda dari pergerakan candle 15 detik. Bot tidak mengirim order
  atau melakukan validasi keuntungan memakai biaya dan tick broker.
