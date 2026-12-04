# Backtest Python offline — AU-023

`backtest` membaca manifest lokal, menyimulasikan empat pembanding pada satu
window kronologis, dan mencetak satu laporan JSON. `--output` juga menyimpan
laporan yang sama secara atomik. Buat direktori output terlebih dahulu.

```powershell
python -m aurum.cli backtest --dataset data/backtest.json --config config/default.yaml --output reports/backtest.json
python -m aurum.cli evaluate --dataset data/research.json --include-oos > reports/oos.json
python -m aurum.cli backtest --dataset data/backtest.json --oos reports/oos.json --output reports/backtest.json
```

Gunakan PowerShell 7 atau redireksi UTF-8 yang setara untuk keluaran `evaluate`.
Simbol dengan suffix broker harus sama persis dengan `--symbol` atau config.
Simpan histori broker berizin dan keluaran privat di direktori yang diabaikan Git.

## Manifest JSON 1.0

| Field | Isi |
|---|---|
| `kind`, `schema_version`, `timezone` | `aurum-backtest`, `1.0`, `UTC` |
| `initial_equity` | Ekuitas positif dalam mata uang laporan |
| `history` | Objek `fetch-data` M15 berstatus `READY`, dengan sumber, simbol, point, dan OHLC Bid tertutup pada grid M15 UTC |
| `broker` | `source` untuk provenance asumsi, `currency`, `tick_size`, `contract_size`, `stops_points`, `freeze_points`, `min_lot`, `max_lot`, `lot_step`, `leverage`, `margin_rate` |
| `costs` | `spread_points` (bilangan bulat positif atau `null`), `slippage_points_per_side`, `commission_round_trip_per_lot`, `swap_events` (array) |
| `replay` | `source`, `provider`, `server`, `symbol`, `strategy_version`, `fold`, `start_utc`, `end_utc`, `model`, `decisions` |

Gunakan epoch detik UTC untuk semua waktu. Awali `history` paling lambat
dengan candle yang tutup pada `start_utc`. Candle terakhir harus tutup tepat
pada `end_utc`. Sediakan satu keputusan untuk setiap candle yang tutup pada
`[start_utc, end_utc)`, termasuk WAIT. Jelaskan jeda sesi broker lewat
`history_session_closures_utc` di config. Gap yang belum dijelaskan, candle
yang overlap dengan penutupan, data malformed, dan mismatch identitas
ditolak. Untuk kalender tanpa jeda seperti fixture, daftar closure boleh kosong.

Setiap keputusan membawa data berikut.

```json
{
  "decision_utc": 900900,
  "available_utc": 900900,
  "expiry_utc": 901800,
  "rules": "BUY",
  "ml": "BUY",
  "news_status": "CLEAR",
  "ai_status": "VALID",
  "plans": {
    "BUY": {"zone_low": 99.5, "zone_high": 100.6, "stop": 99, "target": 102, "lots": 0.01}
  }
}
```

Waktu ketersediaan dan expiry mengikuti
`decision_utc <= available_utc < expiry_utc <= decision_utc + 900`.
Sediakan plan harga absolut AU-011 atau plan diagnostik dengan versi dan
provenance aturan yang dibekukan. Simulator memeriksa plan dan quote historis,
dan mencatat `PLAN_UNAVAILABLE` jika arah yang dipilih tidak memiliki plan.
Status news adalah `CLEAR`, `BLOCKED`, atau `UNKNOWN`. Status AI adalah
`VALID`, `INVALID`, atau `UNAVAILABLE`. AI selain `VALID` harus membawa
`ml: WAIT`. Check memakai config `require_news_filter` dan `require_ai`.
News yang diwajibkan harus CLEAR, dan AI yang diwajibkan harus VALID.

`model` boleh `null` untuk data tanpa AI valid. Untuk AI valid, masukkan
`version`, `seed`, dan `train_max_horizon_end_utc` yang mendahului awal
window secara ketat. `evaluate --include-oos` mengeluarkan
`oos_replay.model_version` dan arah ML per penutupan M15 di setiap split,
termasuk bar yang fitur validnya tersedia meski target masa depan belum
tersedia. Salin hasil split yang dipilih dan gabungkan dengan replay rules,
plan, kalender news, dan waktu ketersediaan yang sesuai. Dengan `--oos`,
simulator mencocokkan sumber data, batas split, versi model, seed, cutoff
training dan semua keputusan ML. Gunakan `evaluation_end_utc` sebagai batas
akhir maksimum agar fill/exit tidak menyeberang split. Tanpa `--oos`,
provenance berasal dari deklarasi manifest. Pengujian kausalitas generator
plan, keaslian histori yang diimpor, dan parity EA memerlukan bukti tersendiri.
`VALID` pada ekspor itu berarti fitur tersedia pada eksperimen OOS dengan
model fold terlatih. Gate registry produksi, bridge, dan replay MT5 memiliki
kontrak verifikasi terpisah.

## Harga eksekusi dan asumsi biaya

- Harga entry yang disimulasikan adalah open M15 pertama yang tersedia
  sesudah keputusan, selama sinyal sudah tersedia dan belum kedaluwarsa.
  Pada timestamp yang sama, replay mengurutkan penutupan dan keputusan
  sebelum quote open berikutnya. Jika sinyal terlambat, OHLC tanpa tick
  tidak memberi quote entry berikutnya dalam masa berlaku satu bar.
- Spread memakai asumsi tetap yang positif atau nilai dari candle tertutup
  sebelumnya yang kontigu. Setelah jeda sesi, mode spread histori menolak
  replay jika spread pada open tidak tersedia. Model spread konstan dalam
  satu bar. BUY masuk pada Ask dan keluar pada Bid. SELL memakai Bid dan Ask.
  Slippage bersifat merugikan pada kedua sisi dan fill dibulatkan ke tick
  secara merugikan.
- Komisi dibebankan sekali per round trip. Setiap `swap_events` berisi
  `time_utc`, `buy_per_lot`, dan `sell_per_lot`. Nilai cash positif adalah
  kredit. Susun event unik berurutan di batas M15 UTC, termasuk tanggal
  pengali swap bila berlaku. Swap berlaku pada posisi yang sudah terbuka
  saat event, termasuk selama penutupan sesi sebelum fill di open berikutnya.
  `[]` adalah asumsi eksplisit swap nol.
- Simulator memeriksa zona entry, stop/freeze level, tick size, batas dan
  langkah lot, leverage, margin, dan budget risiko. Estimasi margin memakai
  `lots * contract_size * entry * margin_rate / leverage`. Nilai harga,
  margin dan semua biaya cash mengasumsikan mata uang quote sama dengan mata
  uang akun yang dinyatakan. Simulator memakai satu posisi per pembanding,
  dengan spesifikasi simbol tetap per run. Tidak ada konversi mata uang,
  partial fill, trailing, stop-out broker, atau rekonstruksi tick.
- Gap stop memakai quote open yang tersedia, lalu slippage. Gap melewati TP
  dibatasi pada harga target sebelum slippage. Saat open tidak menentukan
  urutan dan SL serta TP tersentuh dalam candle yang sama, simulator memilih
  `AMBIGUOUS_STOP_FIRST`. Exit intrabar menyimpan waktu open candle dan waktu
  tutup saat hasil diketahui. Posisi tersisa ditutup pada akhir window dengan
  `END_OF_WINDOW`.

## Membaca laporan

Empat lengan memakai ekuitas awal dan histori yang sama. `rules_only` memakai
arah aturan, `ml_only` bersifat diagnostik, `rules_plus_ml` memerlukan
kesepakatan arah, dan `wait` selalu diam. Laporan memuat hash manifest dan
config, hash receipt OOS jika diberikan, model dan versi strategi, sumber dan
validasi data, setiap keputusan dan penolakan, jurnal per trade, dan jalur ekuitas.

Net P/L per trade adalah pergerakan harga Bid dikurangi dampak spread, slippage,
dan komisi, ditambah swap bertanda. R memakai estimasi risiko awal pada fill
stop setelah slippage dan komisi, tanpa memasukkan swap masa depan. Profit factor
adalah jumlah laba net dibagi nilai absolut rugi net. Saat penyebutnya nol,
hasilnya `null`. Expectancy R dan win rate memakai `null` jika tidak ada trade.
Drawdown memakai puncak ekuitas dari saldo awal dan mark-to-market tiap close
M15, dengan estimasi biaya likuidasi. Exposure adalah fraksi bar yang memiliki
posisi pada titik tertentu dalam bar, termasuk gap exit pada open.

Input yang ditolak menghasilkan `NOT_READY`, exit 1, dan tanpa laporan baru.
CLI riset selalu melaporkan `WAIT` dan `execution_available=false`. Laporan
fixture adalah bukti perilaku simulator. Belum ada hasil backtest broker atau
forward demo terverifikasi.

## Replay prediksi OOS di Strategy Tester (AU-024)

```powershell
python -m aurum.cli evaluate --dataset data/research.json --include-oos > reports/oos.json
python -m aurum.cli export-signals --oos reports/oos.json --fold holdout --output reports/replay.csv
```

Pakai konfigurasi dan simbol yang sama untuk kedua perintah. `--fold` memilih
`holdout` (default) atau satu `fold_N` dari laporan yang baru dibuat. Laporan lama
tanpa probabilitas per bar perlu dibuat ulang. Prediksi memakai Random Forest
yang dibekukan untuk fold tersebut, dengan label training selesai sebelum awal
fold. Probabilitas replay adalah output mentah model riset. Tie menghasilkan
`WAIT`. Bar yang fiturnya invalid menghasilkan baris `INVALID,WAIT` tanpa
probabilitas. Bar tetap diekspor saat label evaluasinya belum tersedia.

1. Pindahkan `reports/replay.csv` ke `Terminal/Common/Files` dengan nama
   `tester_file` yang dicetak CLI. Atur `InpTesterReplaySha256` ke `sha256` dari
   keluaran yang sama. SHA-256 memin seluruh isi file yang dibaca EA.
2. Di Strategy Tester pilih simbol persis, M15, periode di dalam fold, dan
   agen lokal tanpa optimisasi. Gunakan `Signal_Only`, set `InpRequireAI=true`,
   dan samakan `InpAISignalTtlSeconds` dengan `signal_ttl_seconds` saat ekspor.
   Biarkan news guard aktif. Tanpa data kalender fixture yang mencakup waktu
   tersebut, news wajib menghasilkan `NEWS_UNKNOWN` dan memblokir entry.
3. Set `InpTesterReplayServerOffsetMinutes` ke selisih **waktu server − UTC** yang
   diketahui dari histori broker untuk periode uji, misalnya `120` untuk UTC+2.
   Gunakan periode dengan offset tetap dan jalankan periode yang melintasi
   perubahan DST dalam run terpisah. Tester menyimulasikan `TimeGMT()` dengan
   waktu server, sehingga offset tidak dapat diverifikasi otomatis oleh EA.
4. Ambil entri `OOS_REPLAY|` dari Journal. Cocokkan `decision_utc`, versi model,
   status reader, aksi model, dan probabilitas dengan CSV. Log juga menyimpan
   keputusan EA dan reason code dipisah koma pada tick pertama yang diproses
   di tiap M15. Urutan kolom adalah `decision_utc|model_version|status|model_action|p_buy|p_sell|p_wait|ea_action|reasons`.
   Gunakan setelan, histori, model tick, dan file yang sama saat mengulang run.

Protokol `AURUM_OOS_1` memakai ASCII/LF (maksimum 8 MiB). Baris pertama berisi
versi schema, simbol, versi model, waktu akhir horizon training terakhir, dan
TTL. Header berikutnya adalah `decision_utc,ai_status,action,p_buy,p_sell,p_wait`.
Satu baris dibaca hanya untuk penutupan M15 yang cocok persis, pada tick yang
berada dalam TTL. Simbol atau checksum salah, isi malformed dan timestamp
duplikat menggagalkan inisialisasi. Bar yang hilang, invalid, atau sudah melewati
TTL menghasilkan status replay spesifik dan `WAIT`. Tidak ada akses Python live,
WebRequest, atau kalender MT5 dari jalur replay.

Paritas dengan `backtest --oos` berlaku pada aksi dan status ML untuk fold dan
waktu yang sama. Strategy Tester menjalankan gate EA terhadap tick dan spesifikasi
simbol lokal dalam signal-only. Simulasi Python memakai OHLC, biaya eksplisit, dan
SL-first saat urutan intrabar tidak diketahui. Jurnal trade, fill dan P/L dari
simulasi Python berada di luar perbandingan replay ini. [Waktu Strategy Tester](https://www.mql5.com/en/book/automation/tester/tester_time)
