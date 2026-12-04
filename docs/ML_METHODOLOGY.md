# Metodologi ML

Training v3 tersedia untuk riset offline. Baseline `aurum_ai.py` tersimpan untuk audit.

## Kontrak fitur AU-017

`aurum.features.CausalFeatureBuilder.build(history, as_of_utc=..., policy=...)`
menerima tiga `HistorySeries` dengan key `M15`, `H1`, dan `H4`. Setiap seri
membawa provider, server, simbol persis termasuk suffix, timeframe, broker
`point`, dan urutan `Bar`. Gunakan satu sumber dan satu point untuk ketiganya.
Jika memakai keluaran `fetch-data`, ambil hanya respons `READY`. Bentuk
`HistorySeries` dari metadata `source`, `symbol`, `timeframe`, dan `point`.
Bentuk `Bar` dari `time`, OHLC, `tick_volume`, dan `spread` dalam points.
Builder mengonversi spread dengan point tersebut. `Settings.history_policy()`
meneruskan aturan gap sesi UTC dan ambang outlier dari konfigurasi.

Batch berisi versi, urutan kolom, metadata sumber, dan satu baris per candle M15
yang sudah tutup pada `as_of_utc`. `bar_open_utc` adalah identitas candle dan
`decision_utc` adalah waktu tutupnya. Untuk tiap keputusan, candle H1/H4 terakhir
dipilih berdasarkan **waktu tutup** `open + durasi <= decision_utc`. Bar yang
tepat tutup pada cutoff ikut dihitung. HTF dengan usia tutup minimal satu durasi
timeframe ditolak. Batch ini untuk keputusan historis. Kesegaran M15 terhadap
jam inferensi menjadi tanggung jawab runtime.

Schema fitur `1.0` memiliki 27 kolom. Jendela tetap memakai 64 bar M15 dan
50 bar per HTF. Jika tersedia, satu bar pendahulu ikut divalidasi untuk memeriksa
gap dan pergerakan di batas kiri. Jendela tetap membuat fitur dapat dihitung
ulang tanpa perubahan seed saat histori lama ditambah atau dipotong di luar
jendela validasi.

| Kelompok | Definisi |
|---|---|
| Return dan tren M15 | Return close 1/3/5/8. Gap close ke EMA 20/50 dan perubahan EMA 20 selama 3 bar dibagi ATR. EMA diinisialisasi dengan mean periode awal. |
| Momentum dan volatilitas | RSI 14, ATR 14, dan ADX 14 memakai smoothing Wilder. RSI 100 saat hanya naik, 0 saat hanya turun, dan 50 jika keduanya nol. MACD 12/26/9 memakai sinyal EMA 9 dan histogram dibagi ATR. ATR dibagi close dan dibandingkan dengan mean 20 ATR sebelumnya. |
| Bentuk dan level candle | Body bertanda dan kedua wick dibagi range candle. Range nol memberi ketiganya nilai nol. Jarak close ke high/low 20 bar sebelumnya untuk breakout, serta 50 bar untuk key level, dinyatakan dalam ATR. |
| Spread, volume, dan waktu | Spread points × broker point / ATR. Tick volume dibandingkan mean 20 bar sebelumnya. Siklus sesi memakai sinus/cosinus waktu tutup UTC dalam satu hari. |
| H1 dan H4 | Gap close ke EMA 20 dan gap EMA 20 ke EMA 50, keduanya dibagi close HTF terpilih. |

`FEATURES_READY` menyertakan vektor hingga serta waktu tutup sumber.
Baris dengan warm-up, data stale, gap tak dijelaskan, atau OHLCV invalid
menyertakan reason code dan `values=None`. Spread nol pada candle keputusan
berarti tidak tersedia. ATR, baseline ATR, atau baseline volume nol, serta
aritmetika non-finite, juga memblokir vektor. Request dengan metadata
bercampur, timeframe hilang/salah, timestamp invalid, atau candle tertutup
duplikat/terbalik ditolak dengan `ValueError` berisi reason code. Untuk cutoff
tanpa candle M15 tertutup, reason code adalah `WARMUP`.

Urutan kolom resmi ada di `FEATURE_COLUMNS`. Ubah `feature_schema_version`
bersamaan dengan perubahan kolom, formula, periode, seed, atau semantik.
Indikator di atas adalah definisi fitur Python dengan seed tetap. Parity numerik
terhadap buffer indikator MT5 belum diverifikasi.

## Kontrak label AU-018

`aurum.labels.build_training_labels(history, as_of_utc=..., settings=...)`
menerima histori M15/H1/H4 yang sama dengan builder fitur. Gunakan `Settings`
dari YAML untuk override. Schema label `1.0` memakai default
`label_horizon_bars: 8` dan barrier simetris `label_barrier_atr: 1.5`.
Barrier dikunci pada close M15 keputusan ± multiplier × ATR14 harga keputusan.
ATR tersebut berasal dari `atr14_pct × close` pada fitur AU-017.

Evaluasi berjalan dari candle M15 tertutup berikutnya hingga candle ke-N,
inklusif. Sentuhan pertama ke atas memberi `BUY`, sentuhan pertama ke bawah
memberi `SELL`. Sentuhan tepat pada barrier dihitung. Jika candle penentu
menyentuh keduanya, hasil `WAIT` dengan `BARRIERS_AMBIGUOUS`. Aturan ini
juga berlaku saat open melompati satu barrier lalu range mencapai sisi lain.
Jika hanya satu sisi tercapai setelah gap harga, sisi itu dihitung sebagai
sentuhan. Harga fill dan P/L berada di luar kontrak label. Tanpa sentuhan
setelah horizon lengkap, hasil `WAIT` dengan `HORIZON_EXPIRED`.

Horizon dihitung sebagai jumlah candle yang benar-benar tutup. Penutupan sesi
yang tercakup dalam `HistoryPolicy` dapat dilewati. Gap histori tak terjelaskan,
OHLCV invalid, outlier, atau overlap dalam jendela memblokir target, termasuk
ketika ditemukan setelah sentuhan awal. Fitur yang gagal juga memblokir target.
Jika jumlah candle tertutup belum cukup, `target=None` dengan
`HORIZON_INCOMPLETE` berlaku sekalipun sudah terlihat sentuhan awal.

Batch menyimpan versi label, parameter efektif, `FeatureBatch`, dan satu
`LabelRow` per `FeatureRow` dengan identitas `bar_open_utc` dan `decision_utc`
yang sama. `event_utc` adalah waktu tutup candle penentu atau waktu expiry
untuk target valid. `horizon_end_utc` adalah waktu tutup aktual candle ke-N
bila tersedia, termasuk pada baris dengan jendela invalid. Untuk AU-019,
pertahankan batas ini saat memfilter target dan gunakan untuk purge kronologis.
Target dan timestamp masa depan dikhususkan untuk data training.

## Training dan evaluasi AU-019

Pasang extra `ml` dengan `pip install -e ".[ml]"`. Dari root repo, gunakan
manifest JSON lokal di `data/` dan simpan laporan di `reports/` jika diperlukan.

```powershell
python -m aurum.cli train --dataset data/research.json --symbol XAUUSDm
python -m aurum.cli evaluate --dataset data/research.json --symbol XAUUSDm
```

Kedua perintah menjalankan protokol fit dan evaluasi yang sama, mencetak JSON ke
stdout, dan menyelesaikan training dalam memori. Restart menjalankan fit ulang.
Status `EVALUATED` menandakan laporan lengkap, termasuk empat pembanding pada
setiap fold. Input yang ditolak menghasilkan `NOT_READY` dan exit 1. Output CLI
selalu menggunakan `WAIT` untuk jalur riset dan `execution_available=false`.

Manifest `schema_version: "1.0"` memakai key berikut.

| Key | Nilai |
|---|---|
| `as_of_utc` | Epoch detik UTC saat snapshot terakhir yang boleh dipakai |
| `history` | Objek dengan key `M15`, `H1`, `H4`. Setiap value adalah objek JSON lengkap `fetch-data` berstatus `READY`, dari provider, server, simbol, dan point yang sama |
| `rules_replay` | Objek dengan `source` berupa deskripsi/versi aturan, `provider`, `server`, `symbol` sesuai histori, serta `actions` berupa array objek `{"decision_utc": <epoch-tutup-M15>, "action": "BUY" \| "SELL" \| "WAIT"}` |
| `cost_assumptions` | Objek dengan `slippage_points_per_side`, `commission_round_trip_per_lot`, dan `currency`. Angka harus nonnegatif dan finite |

Sediakan replay dari aturan teknikal yang dibekukan dan memakai data yang sudah
tersedia pada waktu keputusan. Setiap decision yang dinilai harus memiliki row
replay eksplisit, termasuk ketika aturan memilih `WAIT`. Pipeline memvalidasi
provenance deklaratif, timestamp dan cakupan replay. Pembuatan replay dan parity
aturan terhadap EA berada di luar jalur ini. Simbol default diambil dari config,
atau dapat dioverride dengan `--symbol` menggunakan suffix broker yang persis.

Default memakai tiga fold, 256 bar M15 tertutup per fold, 256 bar di final holdout,
dan embargo sebanyak horizon label efektif. Opsi CLI `--folds`, `--validation-bars`,
`--holdout-bars`, dan `--embargo-bars` menerima bilangan bulat positif. Ukuran
window berlaku pada timeline candle sebelum masking. Untuk setiap split dengan
training expanding, embargo mengeluarkan N keputusan tepat sebelum evaluasi.
Purge mengeluarkan label training yang `horizon_end_utc`-nya mencapai atau
melampaui keputusan evaluasi pertama. Label validasi yang menyentuh awal window
berikutnya juga dikeluarkan, termasuk saat window tersebut adalah final holdout.
Gap sesi menggunakan timestamp akhir aktual AU-018. Bar ambigu tetap `WAIT`.
Bar dengan fitur atau label invalid dikeluarkan dan dihitung pada laporan.

Random Forest memakai parameter tetap dan `random_seed` dari settings (default
42). Training setiap split membutuhkan ketiga kelas. Final holdout dicadangkan
sejak awal dan dievaluasi dengan model yang dilatih pada data pengembangan yang
lolos purge dan embargo. Protokol ini memakai argmax dengan urutan kelas tetap
BUY, SELL, WAIT untuk tie. Tidak ada pencarian hyperparameter atau threshold.

Laporan mencatat identitas data, hash input dan settings, versi scikit-learn,
rentang dan jumlah bar, distribusi label, split, alasan masking, dan asumsi biaya.
Confusion matrix memakai baris kelas aktual dan kolom kelas prediksi, keduanya
berurutan BUY, SELL, WAIT. Precision dan recall tak terdefinisi dilaporkan `null`.
Balanced accuracy merata atas recall kelas yang hadir. `data_coverage` adalah
bar yang dinilai dibagi semua bar pada window. `directional_coverage` adalah
prediksi BUY/SELL dibagi bar yang dinilai. Multiclass Brier adalah rata-rata
jumlah kuadrat galat probabilitas untuk ketiga kelas.

Pembanding `rules_only` memakai replay, `ml_only` memakai argmax Random Forest,
`rules_plus_ml` mempertahankan arah yang disepakati dan memilih `WAIT` pada
ketidaksepakatan, dan `wait` selalu memilih `WAIT`. Biaya dicatat sebagai metadata
riset. Bukti saat ini memakai histori sintetis. `evaluate --include-oos` juga
mengekspor versi model per split dan keputusan ML dari fitur yang tersedia pada
setiap penutupan M15. Ekspor keputusan tidak memakai validitas target masa depan
sebagai masker. Lihat [kontrak replay AU-023](BACKTEST_GUIDE.md#manifest-json-10)
untuk simulasi P/L setelah biaya dan swap.

## Registry dan inferensi AU-020

```powershell
python -m aurum.cli train --register --dataset data/research.json --symbol XAUUSDm
python -m aurum.cli predict --once --history data/latest.json --symbol XAUUSDm --model-version <sha256>
```

`train --register` memakai protokol AU-019. Kandidat dipublikasikan ke
`models/` atau direktori `--registry` setelah gate lulus. Pakai
`model_version` dari hasil `REGISTERED` sebagai pilihan operator. Pengulangan
training pada manifest baru menghasilkan kandidat baru. Model lama tetap
tersedia dan bisa dipilih kembali selama lolos gate pada waktu inferensi.
Model baru tidak otomatis mengganti versi yang dipilih operator.

- Pilih temperature dari grid tetap 0,5–3 dengan Brier terendah pada
  prediksi out-of-sample fold pengembangan yang sudah dipurge. Pilihan seri
  memakai nilai terdekat ke 1. Final holdout menilai probabilitas mentah,
  probabilitas terkalibrasi, dan baseline distribusi label training.
- Gate default mewajibkan minimal 5 sampel untuk tiap kelas pada data
  kalibrasi dan final holdout, balanced accuracy minimal 0,42, coverage
  final holdout minimal 0,60, serta Brier terkalibrasi maksimal 0,65
  dan tidak melebihi baseline prior. Ambang ini dapat diubah melalui YAML.
  Angka tersebut adalah kebijakan awal riset. Bukti atas kecocokannya
  untuk histori broker masih diperlukan.
- Registry menulis JSON kanonis secara atomik. SHA-256 isi menjadi versi
  dan diverifikasi saat load. Artifact memuat hash dataset, konfigurasi dan
  schema fitur, source, rentang training, metrik, suhu kalibrasi, pohon RF,
  serta expiry dari cutoff data terakhir (default 7 hari). Pilih versi hasil
  run training tepercaya. Loader hanya menerima data JSON bertipe dan tidak
  menjalankan deserialisasi pickle/joblib.
- Prediksi membaca objek `schema_version` dan `history` dengan format AU-019.
  Gunakan snapshot M15/H1/H4 `READY` dari satu sumber. Satu pemanggilan
  memprediksi satu candle M15 yang baru tutup menurut jam UTC, dengan
  provenance provider, server, simbol suffix, timeframe, dan point yang sama.
  Deteksi drift membandingkan mean 32 vektor valid terkini dengan mean training
  per fitur. Deviasi di atas 6 simpangan baku (floor penyebut 1e-9) memblokir
  prediksi. Model expired atau drift memerlukan review dan retrain manual.
- Prediksi valid menghasilkan `p_buy`, `p_sell`, `p_wait` dan expiry yang
  dibatasi oleh TTL sinyal, expiry model, dan penutupan M15 berikutnya.
  Probabilitas mengacu pada kelas label triple-barrier. Seri pada peluang
  tertinggi menghasilkan `WAIT`. Kegagalan memberi exit 1, `NOT_READY`,
  `WAIT`, dan reason code tanpa field probabilitas.

CLI menghasilkan diagnostik lokal dengan `execution_available=false`.
`run --once` menerbitkan prediksi M15 tertutup ke Common Files sesuai
[kontrak AU-021](SIGNAL_SCHEMA.md). AU-022 menggabungkan hasil validasi bridge
dengan setup teknikal dan risk gate EA.
