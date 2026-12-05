# Bridge sinyal 1.0

AU-021 menyediakan perintah Python `run --once` dan reader `AurumBridgeRead`
untuk MQL5. EA memakai hasil tervalidasi untuk keputusan chart dan jalur demo.
Default EA tetap signal-only, auto-trade nonaktif, dan demo-only.

## Publikasi dari terminal demo

```powershell
.\scripts\run_ai.ps1 -Symbol XAUUSDm -History data/history.json -ModelVersion '<sha256-model>'
```

Wrapper memanggil `python -m aurum.cli run --once`. Gunakan bentuk input
`predict` untuk histori M15/H1/H4 dan versi model tervalidasi
dari AU-020. Jalankan sekali setelah M15 tutup dan histori tersedia. Saat
publikasi, Python meminta bar M15 shift 1 dari terminal demo, mencocokkan
identitas sumber dan nilai candle dengan histori inferensi, lalu memeriksa ulang
candle, akun, server, dan direktori terminal sebelum mengganti file. Output CLI
melaporkan `PUBLISHED` atau `NOT_READY` dengan reason code dan exit nonzero.
Nomor akun hanya digunakan di bridge lokal. Publikasi lewat terminal real ditolak.

## Format dan transaksi file

- Lokasi adalah `TerminalInfo.commondata_path/Files` dari terminal yang terhubung.
  Nama final `Aurum_ml_v1_<hex>.csv` memakai SHA-256 dari UTF-8 login, server, dan
  simbol bersufiks, dipisahkan LF. String identitas dibandingkan persis.
- Maksimum 4.096 byte. CSV UTF-8 tanpa BOM berisi header persis sesuai urutan
  `required` pada [JSON Schema](../config/signal.schema.json), satu record data,
  dan LF setelah tiap record. Field yang memuat koma atau kutip memakai quoting
  CSV minimal dengan kutip ganda, dan kutip internal digandakan. Karakter kontrol
  ASCII dilarang dalam field.
- SHA-256 lowercase meliputi **byte record data sebelum koma pemisah checksum**.
  Header, koma pemisah, checksum, dan LF akhir berada di luar hash. Kedua runtime
  membaca hash dari representasi yang sama, termasuk bentuk desimal, notasi
  ilmiah, dan quoting UTF-8. Checksum memeriksa integritas file lokal.
- Writer mengunci file `.lock` per konteks dengan lock OS lalu membuat marker
  `.blocked` sebelum inferensi. File sementara unik di direktori yang sama
  di-flush dan di-fsync sebelum `os.replace`. Windows mendapat retry singkat
  bila reader menahan handle. Marker baru dihapus setelah file berhasil diganti
  dan masih valid. Kegagalan setelah marker dibuat mempertahankan marker.
  Proses berikutnya bisa mengambil lock setelah proses sebelumnya keluar dan
  mengganti payload; file final lama yang masih ada diblokir selama marker ada.
  Jika writer gagal mendapat akses bahkan untuk membuat marker, ia melaporkan
  kegagalan I/O. Reader tetap memeriksa freshness pada setiap pembacaan.

## Konteks validasi MQL5

`AurumBridgeRead` membaca maksimal satu file final dengan `FILE_COMMON`, memeriksa
marker, panjang, UTF-8, bentuk CSV dan hash, lalu mengisi hasil hanya pada
`BRIDGE_VALID`. Reader menerima konteks tepercaya dari caller: identitas account,
server, simbol, UTC saat ini dan open M15 tertutup yang diharapkan, versi model
yang dipin, expiry model, dan TTL. EA memetakan waktu server ke UTC dengan
`TimeTradeServer()` dan `TimeGMT()`. Pemetaan memerlukan quote yang masih segar
sesudah penutupan candle. Offset dalam kelipatan 15 menit harus cocok dalam
toleransi dua detik. EA mengulang pemeriksaan konteks setelah membaca file.
Pemetaan hanya untuk M15 tertutup terakhir. Strategy Tester melewati bridge
live karena jamnya disimulasikan. Mode replay Tester membaca CSV berpinned hash
dari Common Files dengan kontrak terpisah. Lihat [replay AU-024](BACKTEST_GUIDE.md#replay-prediksi-oos-di-strategy-tester-au-024).
CSV v2 `aurum_ai.py` tidak didukung.

Timestamp wire adalah bilangan bulat detik UTC. Untuk M15 berlaku
`bar_open + 900 <= generated <= now < expiry`. Expiry juga dibatasi oleh
`bar_open + 900 + TTL`, candle berikutnya, dan expiry model. Dengan TTL default
120 detik, pengulangan publikasi tidak memperpanjang jendela dari waktu close.
Model harus cocok dengan pin SHA-256, quality harus `VALID`. Probabilitas finite
berada di [0,1], jumlah bertoleransi 1e-6, dan action mengikuti kelas terbesar
AU-020, dengan tie menghasilkan `WAIT`. `WAIT` yang valid merupakan hasil model.
Input tidak valid menghasilkan reason code dan hasil reader kosong.

## Input EA dan fallback

- `InpAIModelVersion` memin versi SHA-256 lowercase dari registry. Kosong adalah
  default dan memberi status `ML_NOT_CONFIGURED`.
- `InpAIModelExpiryUtc` memakai expiry efektif model dalam detik Unix UTC,
  yaitu nilai terkecil dari `expires_utc` pada artefak registry dan
  `data_end_utc + model_ttl_seconds`. Perbarui bersama pin saat model diganti.
- `InpAISignalTtlSeconds` menetapkan TTL EA sejak waktu tutup candle, dengan
  rentang 1–900 detik dan default 120. Samakan dengan konfigurasi Python.
- `InpRequireAI=true` mengubah status bridge/model yang gagal menjadi `WAIT`.
  `false` mengizinkan fallback `RULES_ONLY` berlabel saat prediksi tidak layak.
  Forecast yang valid tetap mengikuti `ML_WAIT` atau `ML_DISAGREES` bila
  kelasnya WAIT atau berlawanan arah. Probabilitas kelas hanya ditampilkan
  untuk payload valid.
