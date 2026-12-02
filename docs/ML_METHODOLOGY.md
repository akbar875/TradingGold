# Metodologi ML

Scaffold belum melatih model v3. Baseline aurum_ai.py tetap terpisah untuk audit.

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

## Training dan registry

RandomForest seed 42, chronological walk-forward dengan purge minimal horizon,
embargo yang eksplisit dan holdout final terpisah dari tuning.

Artifact wajib punya schema fitur/hash dataset/config, broker, rentang waktu,
model version, metrics, expiry dan quality. Metrik klasifikasi bukan profitabilitas
atau win rate trading. Tidak ada angka akurasi nyata yang dilaporkan pada scaffold.
Pemilihan model/threshold dan ablation biaya dilakukan pada data yang sumbernya
tercatat; fixture sintetis hanya untuk tes. Joblib pihak asing tidak boleh dimuat.
