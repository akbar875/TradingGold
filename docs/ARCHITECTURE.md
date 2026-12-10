# Arsitektur fondasi

Scope permintaan saat ini: inspeksi seluruh berkas awal dan scaffolding fase A.
PRD v3 menjadi target produk; master prompt adalah referensi pengembangan, bukan
status implementasi. README v2 dan HTML simulasi tidak menjadi spesifikasi runtime.

Alur target: broker MT5 -> Python data -> data quality -> fitur -> training dan
registry -> inference -> atomic bridge Common Files -> EA technical/risk gates.
EA menjadi satu-satunya pemilik pengiriman order; logs/journal -> dashboard
read-only. Riset/backtest terpisah dari jalur broker.

Alur yang tersedia: YAML -> Settings tervalidasi -> CLI/show-config/doctor/fetch-data.
Adapter mengimpor MT5 secara lazy. Doctor memeriksa snapshot M15/H1/H4 pada
waktu tutup M15. Fetch-data memvalidasi candle MT5 tertutup sebelum mencetak
JSON dan mengonversi spread points memakai point simbol. Offline mode
tidak menginisialisasi MT5. EA membaca snapshot indikator M15/H1/H4 dari terminal
MT5, mengklasifikasikan market regime, mengevaluasi setup M15, dan menampilkan
aksi WAIT dengan alasan terurut pada mode default. Kandidat teknikal memiliki ID dan rincian skor
heuristik. EA menghitung rencana indikatif entry, SL, dan TP memakai snapshot
yang sama, quote Bid/Ask, dan properti simbol. Evaluator sizing memakai rencana
harga itu dan snapshot ekuitas, free margin, leverage, serta batas volume broker.
Proteksi akun menggunakan ekuitas pada tick, riwayat deal, posisi aktif, dan
file harian eksklusif di MT5 Common Files. Evaluasi akun berjalan terpisah
dari pembentukan kandidat berbasis candle tertutup.
Jalur demo-auto EA memegang lock akun sambil memvalidasi tick eksekusi,
menyimpan reservasi dan mengirim request. Callback mencatat hasil broker dan
memicu pemeriksaan ulang pada tick, sementara timer juga memproses rekonsiliasi
tanpa mengirim order. File Common Files menyimpan intent dan hasil per akun.
Manajemen posisi demo memakai lock akun yang sama. Jurnal entry dan riwayat
deal membuktikan asal posisi, fill dan SL awal. Tail file lock menyimpan
intent modifikasi dan partial close sebelum request, lalu menyimpan
penyelesaian berdasarkan bukti broker. Timer merekonsiliasi tanpa mengirim order.
Guard pasar memakai kalender USD dengan cache dalam memori yang diperbarui oleh
timer. Evaluasi entry membaca sesi broker dan spread tick yang dibandingkan
dengan ATR historis. Jalur demo mengulang pemeriksaan market safety setelah
reservasi, tepat sebelum submit. Strategy Tester dapat memakai fixture kalender
sintetis melalui evaluator yang sama.
EA menggabungkan kandidat teknikal dengan hasil bridge AU-021 melalui
`SignalDecision.mqh`. Keputusan chart memerlukan rencana dan sizing valid.
Jalur demo membaca ulang prediksi setelah reservasi dan membatalkan entry
jika gate berubah. Timer menangani expiry panel tanpa mengirim order.
EA dapat mempublikasikan snapshot keputusan final ke file terminal yang
terpisah dari bridge AI. Dashboard memvalidasi usia, identitas simbol, gate,
serta rencana sebelum menampilkan keputusan. Jalur riset dashboard membaca
laporan AU-023 dan memvalidasi seri ekuitas, jurnal, serta konsistensi metrik.
Modul fitur Python menerima histori M15/H1/H4 berprovenance dan membentuk
baris fitur historis berversi pada setiap penutupan M15.
Labeler offline memakai snapshot histori yang sama dan mengembalikan target
training serta timestamp horizon di luar vektor fitur.
Jalur riset `train`/`evaluate` memuat manifest lokal, melatih Random Forest per
fold, dan membandingkan empat baseline pada sampel evaluasi yang sama.

Preview Vercel memiliki panel pemantauan XAU/USD yang read-only. Penjadwal
memanggil fungsi refresh dengan otorisasi server. Fungsi menggabungkan candle
M1 tertutup, kalender ekonomi AS, dan ringkasan AI, lalu menyimpan snapshot
berumur pendek di Redis untuk dibaca oleh browser. Chart paper memakai
data sintetis. Lihat [kontrak dan aktivasi](VERCEL_MARKET_BOT.md).

## Kontrak dan peta pengembangan

| Modul | Kontrak / tanggung jawab | Status / issue |
|---|---|---|
| config.py | Settings immutable, validasi key YAML dan nilai | Tersedia, signal-only dipaksakan |
| contracts.py | Bar UTC, HistorySeries, FeatureBatch, Action, Decision, FeatureBuilder, Predictor | Kontrak fondasi |
| mt5_client.py | Diagnostik broker/akun/simbol dengan masking dan pembacaan closed bars M15/H1/H4 | AU-005, terverifikasi offline |
| data_quality.py | Validasi OHLCV/spread, overlap, outlier, gap sesi UTC, snapshot closed-bar kausal | AU-006, fondasi |
| features.py | 27 fitur dari M15/H1/H4 tertutup, schema berversi, reason code | AU-017, terverifikasi offline |
| labels.py | Triple-barrier M15, mask horizon/data invalid, metadata untuk purge | AU-018 |
| research_input.py, walk_forward.py, train.py | Manifest offline, purge/embargo, RF deterministik, perbandingan dan laporan OOS | AU-019, histori broker belum diverifikasi |
| model_quality.py, model_registry.py, predict.py | Kalibrasi OOS, registry JSON berversi, quality/expiry/drift gate dan inferensi closed-bar | AU-020, jalur offline read-only |
| bridge.py, SignalBridge.mqh | Publikasi CSV atomik dan validasi integritas, TTL, model, akun, server, simbol, dan candle | AU-021 |
| SignalDecision.mqh, EA | Pemetaan M15 ke UTC, persetujuan AI, fallback rules-only, keputusan chart dan revalidasi demo | AU-022 |
| costs.py, backtest_input.py, backtest.py | Validasi replay M15 offline, biaya, fill konservatif, jurnal, dan equity curve | AU-023 |
| benchmark.py | Ablation walk-forward dan holdout, stress biaya/setup, tabel regime/sesi, rolling dan bootstrap trade | AU-025, jalur riset offline |
| tester_replay.py, TesterReplay.mqh | Ekspor fold OOS dan pembacaan prediksi closed-bar di Strategy Tester signal-only | AU-024 |
| journal.py, AuditJournal.mqh | Jurnal audit termasking, korelasi Python–EA, rotasi dan ekspor offline | AU-027, lihat [kontrak jurnal](AUDIT_JOURNAL.md) |
| forward_report.py | Pemeriksaan manifest dan bukti lokal dari sesi demo, status dan reason code dalam JSON | AU-030, lihat [checklist forward](DEMO_FORWARD_TEST.md) |
| mt5/Experts dan Include | Indikator, regime, setup, skor, reason codes, deduplikasi diagnostik, rencana entry/SL/TP, sizing, proteksi akun, guard pasar, entry dan manajemen posisi demo opt-in | AU-007 sampai AU-016 |
| DashboardSnapshot.mqh, monitoring.py, dashboard/app.py | Snapshot EA termasking, validasi fail-closed, perbandingan backtest dan jurnal simulasi read-only | AU-026 |

Modul yang belum dikerjakan dicatat di tabel; tidak dibuat sebagai file kosong
yang terlihat seolah implementasi tersedia. Antarmuka CLI yang belum tersedia
selalu exit 2. [Kontrak bridge](SIGNAL_SCHEMA.md) mendefinisikan transport CSV,
sedangkan JSON Schema mendeskripsikan payload logis.

## Keputusan safety dan konfigurasi

Tidak ada kredensial broker, dataset privat, artifact model atau log akun di Git.
Default dipusatkan pada config/default.yaml untuk Python. MQL5 membaca input/preset
sendiri; tes parity menjaga nilai default bersama. Perubahan YAML tidak otomatis
mengubah input EA. Settings Python menerima signal-only sesuai kontrak
read-only. Preset EA juga tetap signal-only. Jika demo-auto dipilih secara
eksplisit di EA, akun harus benar-benar demo dan gate news/AI yang diwajibkan
harus valid.

Loader Python menolak key YAML duplikat (termasuk benturan hasil merge), key
non-string, key asing, dan nilai di luar kontrak. CLI menerapkan `--symbol`
ke Settings dengan validasi yang sama sebelum menampilkan konfigurasi efektif
atau mengakses diagnostik MT5. Nama simbol dengan suffix broker dipertahankan
persis. Simbol kosong atau berisi whitespace, karakter kontrol, garis miring,
atau koma ditolak.

Baseline dipertahankan di root agar provenance tetap jelas; modul v3 tidak
mengimpor aurum_ai.py. Lisensi tidak diasumsikan. CI hanya menjalankan tes offline;
tidak mengakses broker. Compile native dan verifikasi broker demo dicatat
terpisah di [laporan tes](TEST_REPORT.md).
