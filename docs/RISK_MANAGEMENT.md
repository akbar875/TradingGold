# Risiko dan batas tahap fondasi

EA memakai signal-only pada kedua preset, termasuk Demo_Conservative.
Eksekusi entry tersedia melalui pilihan eksplisit demo-auto, dengan kontrak
di bawah, termasuk kontrak pengelolaan posisi demo AU-015.

Default target: risiko 0,25% ekuitas, lot cap 0,05, daily loss 2%, entry/hari 3,
posisi/symbol 1, margin 15% free margin, loss beruntun 3. Break-even 1R,
trailing 1,5R, stop maksimum 3 ATR, planned RR minimum 2. Partial TP OFF.
## Sizing dan margin indikatif (AU-012)

EA mengevaluasi sizing setelah rencana harga AU-011 valid. Inputnya adalah arah
dan simbol kandidat, entry, zona, SL, kedaluwarsa, biaya tambahan rencana, serta
ekuitas, free margin, leverage aktual dan spesifikasi volume broker.

| Pengaturan EA | Default | Pemakaian |
|---|---:|---|
| `InpRiskPercentPerTrade` | 0,25 | Anggaran kerugian sebagai persentase dari ekuitas |
| `InpMaxLot` | 0,05 | Cap volume, diterapkan bersama maksimum broker |
| `InpMaxMarginUseOfFreeMarginPercent` | 15,0 | Batas margin sebagai persentase dari free margin |
| `InpRequireLeverage2000` | true | Leverage aktual selain 2000 menghasilkan `LEVERAGE_MISMATCH` |

- Estimasi konservatif dalam zona memakai entry tertinggi untuk BUY dan terendah
  untuk SELL dengan SL dari rencana yang sama. Biaya pulang-pergi tambahan
  dalam satuan harga menggeser exit ke arah rugi. Bid/Ask yang digunakan dalam
  rencana sudah mencerminkan spread quote. Estimasi ini memakai asumsi zona dan
  biaya tersebut. Gap, pelebaran spread, slippage di luar zona dan biaya di
  luar asumsi bisa memperbesar kerugian aktual.
- `OrderCalcProfit` mengestimasi rugi minimum lot dalam mata uang akun. EA
  menolak minimum lot di atas anggaran, membatasi volume pada cap, membulatkan
  ke bawah sesuai step broker dan memeriksa kembali rugi pada volume akhir.
  Leverage aktual hanya dipakai sebagai gate opsional.
- `OrderCalcMargin` memakai volume akhir, arah dan harga entry indikatif saat ini.
  Di atas batas free margin, hasilnya `INSUFFICIENT_MARGIN`. Estimasi API memakai
  asumsi order berdiri sendiri. Nilai margin nol diperlakukan sebagai hasil
  kalkulasi yang tidak valid untuk fondasi XAUUSD ini.
- Panel dan Journal menampilkan sizing indikatif atau reason code. Rencana
  kedaluwarsa, metadata invalid dan kegagalan API menghasilkan penolakan.
  Aksi EA tetap `WAIT` dalam mode signal-only. AU-014 memeriksa kembali
  rencana, sizing dan proteksi pada tick pengiriman.

## Proteksi akun AU-013

| Input EA | Default | Reason code saat terblokir |
|---|---:|---|
| `InpMaxDailyLossPercent` | 2,0 | `DAILY_LOSS_LIMIT` |
| `InpMaxEntriesPerDay` | 3 | `DAILY_ENTRY_LIMIT` |
| `InpMaxOpenPositionsPerSymbol` | 1 | `POSITION_LIMIT` |
| `InpMaxConsecutiveLosses` dan `InpLossCooldownMinutes` | 3 dan 60 menit | `LOSS_COOLDOWN` |
| `InpEmergencyKillSwitch` | false | `KILL_SWITCH` |
| `InpRiskMagic` | 260013 | `POSITION_OWNERSHIP_AMBIGUOUS` jika kepemilikan tidak bisa direkonsiliasi |

- Hari risiko mengikuti tanggal server broker pada tick tanpa offset UTC
  atau Jakarta tetap. Baseline memakai ekuitas akun termasuk P/L mengambang.
  EA menangkapnya pada detik pertama hari broker bila riwayat hari itu masih
  kosong. Di luar detik tersebut, bootstrap hanya boleh saat akun flat
  dan riwayat hari itu kosong. Posisi carry dengan rollover terlewat atau
  aktivitas yang sudah terjadi menghasilkan `RISK_BASELINE_UNAVAILABLE`
  sampai hari yang dapat direkonsiliasi.
- Ambang daily loss inklusif. Ekuitas pada atau di bawah baseline dikali
  `(1 - batas/100)` mengunci gate untuk sisa hari broker, termasuk saat
  ekuitas pulih. File harian di MT5 Common Files memakai kunci hash akun
  dan server, dengan akses eksklusif lintas chart dan terminal di mesin yang
  sama. File menyimpan baseline, kebijakan risiko, penanda limit, dan jumlah
  entry tertinggi yang sudah dilihat. Riwayat yang menyusut, perubahan
  kebijakan pada hari yang sama, data rusak, dan kegagalan akses menghasilkan
  WAIT. Strategy Tester memakai state dalam memori yang terisolasi per run.
- Entry harian menghitung tiket order unik dengan opening fill dan magic
  Aurum pada hari broker tersebut, lintas simbol. Partial fill dari tiket
  yang sama dihitung sekali per hari. Order yang terisi di dua hari dihitung
  pada masing-masing hari. Posisi hedging milik Aurum dihitung per simbol
  berdasarkan asal entry. Di netting, posisi asing memblokir simbol dan
  posisi Aurum existing menghabiskan slot. Ownership campuran, reversal,
  dan riwayat lifecycle yang tidak lengkap pada posisi Aurum memblokir entry.
- Loss streak memakai posisi Aurum yang sudah tutup penuh. P/L bersih
  menjumlahkan profit, komisi, swap, dan fee dari deal posisi. Partial close
  masuk perhitungan saat posisi akhirnya flat. Hasil nol atau positif mereset
  streak. Loss pada atau di atas ambang streak memulai cooldown dari waktu
  deal penutup. Kemenangan berikutnya tidak mempersingkat cooldown. Riwayat
  diulang saat startup, setelah event trade, pada hari baru, dan setiap 30
  detik waktu tick saat terhubung. Riwayat yang gagal dibaca atau urutannya
  ambigu memblokir entry.
- Penyesuaian saldo atau deal non-trade pada hari aktif menghasilkan
  `RISK_CASH_FLOW` untuk hari itu. Broker dengan komisi yang dibukukan sebagai
  deal terpisah perlu divalidasi karena dapat memicu gate ini.

Gate mengevaluasi izin entry dan menampilkan reason code pada alur WAIT.
Kill switch mendahului analisis sinyal. Pemeriksaan akun tetap membaca state
saat kill aktif. Jalur risiko hanya membaca posisi dan deal serta menulis state
lokal. AU-014 memperbarui gate ini di bawah lock akun sebelum pengiriman.
MetaEditor, Strategy Tester, DST broker, dan SL existing pada terminal demo
memerlukan verifikasi native.

## Eksekusi demo AU-014

- Default kedua preset adalah `InpSignalOnly=true`, `InpEnableAutoTrade=false`,
  `InpDemoOnly=true`. Mode demo-auto memerlukan pemilihan eksplisit
  `InpSignalOnly=false` dan `InpEnableAutoTrade=true`. EA juga memeriksa
  mode akun demo aktual, koneksi dan izin EA, terminal serta akun.
  Akun real dan contest serta Strategy Tester diblokir di jalur kirim.
  News unknown atau AI invalid saat diwajibkan tetap memblokir entry.
  Kalender bawaan mengikuti AU-016 dan kebijakan AI mengikuti AU-022.
- Sebelum entry, EA membaca ulang signal bar tertutup, quote, plan dan sizing,
  memperbarui AU-013, memeriksa exposure, dan menjalankan `OrderCheck`.
  Request market CTrade sinkron memuat SL dan TP sekaligus. Deviation dalam
  points default 0, dan plan menguji ujung deviation yang merugikan terhadap
  zona, risiko dan target R:R. EA memakai FOK bila didukung dan IOC pada
  Market/Exchange yang hanya mendukung IOC. Request/Instant memakai FOK.
  Broker dapat menerapkan harga market berdasarkan execution mode dan
  likuiditas. Deviation dan proyeksi risiko tetap estimasi.
- Sesudah reservasi, EA memeriksa ulang exposure, guard pasar, bridge AI,
  proteksi akun AU-013, budget, dan konteks order. Pemeriksaan akun membaca ulang
  ekuitas dan riwayat di bawah lock akun, sehingga sentuhan ambang daily loss
  pada quote chart yang sama menghasilkan `DAILY_LOSS_LIMIT`. Gate yang gagal
  sebelum submit membatalkan percobaan dengan menyelesaikan reservasi.
  Invalidasi AI dan news memblokir entry baru sesuai kebijakan. Rekonsiliasi
  dan proteksi posisi milik EA tetap berjalan pada jalurnya.
- Satu lock eksklusif per akun dan server mencakup seluruh simbol pada
  terminal lokal yang berbagi Common Files. Jurnal persisten merekam niat
  sebelum kirim, ID sinyal, bar, magic, percobaan, retcode dan tiket.
  Satu request yang masih ambigu mereservasi slot akun. EA menyimpan floor
  entry harian AU-013 sebelum melepas reservasi yang sudah menghasilkan fill.
  Entry berikutnya memerlukan riwayat risiko yang diperbarui. Jurnal menolak kandidat berulang
  dan kandidat lain pada bar simbol yang sudah diklaim. Pengujian dan
  deployment memakai satu mesin eksekusi per akun.
- Untuk akun demo baru, jurnal dibuat sekali dalam mode signal-only dengan
  `InpProvisionDemoExecutionState=true`. EA memeriksa bahwa magic belum
  mempunyai posisi, order aktif atau riwayat transaksi sebelum membuat state.
  Setelah Journal mencatat `EXECUTION_STATE_READY`, kembalikan input tersebut
  ke `false`. Demo-auto memerlukan kedua berkas sejak awal dan menolak
  membuat ulang berkas yang hilang.
- Retry dibatasi sekali untuk requote atau price changed yang eksplisit,
  tanpa tiket atau retcode eksternal, pada quote baru dan bar yang sama
  setelah seluruh gate diperiksa ulang dan riwayat tidak menunjukkan order.
  Timeout, hasil ambigu, atau respons dengan tiket menunggu rekonsiliasi.
  Order aktif dan posisi netting asing di simbol yang sama memblokir kirim.
  Deal, ownership, volume dan proteksi diperiksa dari riwayat dan posisi
  broker. Ketika posisi sudah flat, rekonsiliasi membutuhkan bukti close
  dan SL/TP di riwayat order. Status fill parsial menunggu bukti volume akhir.
- Saat restart, EA membaca ulang jurnal dan mencocokkan order/deal lewat
  ticket atau komentar ID sinyal, dengan pemeriksaan magic, simbol, arah dan
  waktu. Bila broker mengubah komentar sebelum tiket sempat tersimpan, atau
  riwayat belum lengkap, reservasi tetap terkunci hingga bukti dapat dibaca.
  Timer memeriksa recovery termasuk saat chart sedang tanpa tick.
  `EXECUTION_PROTECTION_MISSING`, `EXECUTION_STATE_MISSING`, `EXECUTION_STATE_UNAVAILABLE` dan
  ownership yang ambigu menghasilkan alert kritis dan blokir entry baru.
  Ketika ini terjadi, gunakan kill switch dan periksa order, deal, dan posisi
  pada terminal demo. Pertahankan kedua berkas `Aurum_execution_v1_*.lock`
  dan `Aurum_execution_v1_*.bin` di Common Files. Pulihkan state dari salinan
  yang diketahui lengkap dan cocok dengan bukti broker. Opsi provision
  dikhususkan untuk akun demo baru. Fase ini belum memiliki prosedur reset.
- Journal terminal mencatat retcode, tiket serta respons `OnTradeTransaction`.
  Hasil broker dapat tertunda. Bukti fill tercatat setelah rekonsiliasi.
  Verifikasi compile dan perilaku broker tercantum di
  [laporan tes AU-014](TEST_REPORT.md#au-014--eksekusi-demo-1-desember-2026).

[Referensi filling dan execution mode MT5](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants) ·
[Referensi transaksi MT5](https://www.mql5.com/en/docs/event_handlers/ontradetransaction)

## Safeguards live dan manual review AU-033

EA fase A hanya dapat mengeksekusi pada akun demo yang terhubung dan mengizinkan
trading otomatis. `InpSignalOnly=true`, `InpEnableAutoTrade=false` dan
`InpDemoOnly=true` tetap default. Field `InpLiveTradingConfirmation` di EA
serta `live_trading_confirmation` di YAML disediakan untuk kontrak konfigurasi.
Keduanya harus kosong. Pada EA, `InpDemoOnly=false` atau konfirmasi nonkosong
menolak inisialisasi dengan `EXECUTION_LIVE_DISABLED`. Nilai konfirmasi tidak
ditulis ke jurnal. Python dan dashboard tetap read-only.

Baris atas chart menampilkan tipe akun, `LIVE: DISABLED`, dan status order.
Signal-only masih dapat menampilkan sinyal analitis pada akun real. Bila
demo-auto dipilih pada akun selain demo, EA menampilkan
`WAIT | EXECUTION_DEMO_REQUIRED` sebelum evaluasi sinyal. Label
`DEMO AUTO | ENTRY GATES APPLY` berarti tipe akun dan izin cocok. Gate news,
AI, risiko, dan broker tetap harus lolos pada tick eksekusi.

`InpEmergencyKillSwitch=true` memblokir entry baru dan mutasi posisi EA.
Jika gate aktif ketika entry sudah direservasi tetapi belum dikirim, jalur
submit mencatat pembatalan. Reservasi yang dibatalkan tetap tercatat setelah
restart. Rekonsiliasi tetap dapat membaca hasil broker dan SL/TP server-side
yang sudah terpasang tetap berlaku.

### Gate review manual

Pemilik repo mencatat keputusan review pada issue atau PR release sebelum
perubahan yang memberi izin live dipertimbangkan. Catatan memuat reviewer,
tanggal, commit/build yang diperiksa, rujukan bukti, keputusan, dan alasan.
Identifikasi lingkungan broker secara termasking bila relevan.

- Periksa compile dari source rilis, regresi safety dan nol submit pada akun
  non-demo sintetis, termasuk kill switch sebelum dan setelah reservasi.
- Review bukti forward demo untuk fill, reject, SL/TP server-side, stop-entry,
  restart, serta rekonsiliasi, menggunakan [checklist demo](DEMO_FORWARD_TEST.md).
- Catat temuan terbuka dan keputusan pemilik atas setiap gate. Bukti yang
  hilang, hasil gagal, atau perubahan pada build atau guard yang direview
  mengharuskan review ulang sebelum izin live dipertimbangkan.

Build fase A mempertahankan blokir akun real pada setiap hasil review. Setiap
perubahan kebijakan runtime memerlukan perubahan source yang direview melalui
release tersendiri.

## Manajemen posisi AU-015

- Mutasi hanya berjalan pada tick dalam mode demo-auto dengan akun demo aktual,
  koneksi dan izin trading aktif. Posisi wajib cocok dengan akun/server,
  simbol, magic, tiket terkini, dan order pembuka yang tercatat di jurnal
  AU-014. History posisi harus menunjukkan satu order pembuka yang tervalidasi
  dan volume yang cocok. Penambahan posisi dari order lain, reversal, dan
  history ambigu memblokir aksi. EA memeriksa proteksi server-side dan mencatat
  alert saat SL atau TP hilang.
- `R` memakai jarak antara harga rata-rata tertimbang fill pembuka dan SL
  awal yang dibuktikan oleh deal dan order broker. Pemicu memakai Bid untuk BUY
  dan Ask untuk SELL. Pada +1R, SL mengunci buffer harga sebesar nilai terbesar
  antara satu tick dan `InpPlanRoundTripCostPrice`, dibulatkan ke arah profit.
  Buffer adalah estimasi biaya yang dikonfigurasi. Default satu tick belum
  tentu mencakup komisi, swap, atau slippage broker.
- Pada +1,5R, trailing memakai close M15 terakhir dikurangi/ditambah
  `InpTrailingAtrMultiplier` kali ATR M15 shift 1, dan ekstrem terjauh dari
  tiga bar M15 tertutup. Untuk SELL, level berbasis Bid diterjemahkan ke Ask
  memakai spread snapshot. EA memilih jarak yang lebih longgar dari kedua
  komponen, dengan break-even sebagai batas minimum proteksi. Jika data
  trailing belum siap, break-even dapat dievaluasi dari basis posisi dan
  quote yang valid. EA mempertahankan TP dan hanya memperketat SL setelah
  pembulatan tick dan pemeriksaan stop/freeze untuk SL/TP.
- Partial TP OFF secara default. Opt-in demo hedging mencoba satu pengurangan
  setelah SL mencapai break-even, pada +1,5R dan 50% volume secara default.
  Volume close dibulatkan turun ke step broker. Volume close dan sisa posisi
  harus memenuhi volume minimum, volume close dibatasi maksimum broker,
  dan request harus mendukung FOK. Mode netting, IOC-only, dan posisi yang
  pernah dikurangi dilewati. TP server-side tetap melindungi sisa posisi.
- Sebelum setiap kirim, EA menjalankan `OrderCheck`, menyimpan intent ke file
  lock, dan membaca ulang konteks akun, posisi, quote dan order aktif.
  Journal mencatat reason code dan retcode. SL dikonfirmasi saat level yang
  diminta dan TP terlihat pada posisi. Partial TP dikonfirmasi dari order
  dan deal close serta volume posisi yang cocok. Timeout atau hasil ambigu
  menunggu rekonsiliasi dan memblokir entry saat posisi terkait masih aktif.
  Penolakan SL yang definitif boleh dievaluasi ulang pada quote yang lebih
  baru, berjarak setidaknya satu detik. Intent partial yang sudah ditulis
  memakai satu jatah posisi, termasuk ketika broker menolak.
- Entry gates news/AI, leverage dan daily loss tetap berlaku untuk entry.
  Pengelolaan posisi berjalan saat gate tersebut memblokir entry. Kill
  switch menghentikan mutasi, dan timer hanya mencatat rekonsiliasi.
  SL/TP yang sudah ada tetap berada di server broker.
- File AU-014 dengan header lock asli dapat dibuka langsung. Catatan AU-015
  ditambahkan ke file lock saat aksi pertama. Simpan file `.lock` dan
  `.bin` sebagai pasangan dan hentikan EA lama sebelum memasang build baru.
  Jalankan satu mesin eksekusi per akun. Hindari penulis lain atau perubahan
  manual saat request posisi masih pending karena lock hanya mencakup instance
  Aurum yang memakai Common Files yang sama. Bila bukti broker ambigu,
  periksa Journal dan history di terminal demo sambil mempertahankan kedua
  file. Pengujian native tercatat di [laporan tes](TEST_REPORT.md).

[Properti deal MT5](https://www.mql5.com/en/docs/constants/tradingconstants/dealproperties) ·
[Stop dan freeze](https://www.mql5.com/en/book/automation/symbols/symbols_spreads_levels)

## Guard pasar AU-016

Entry harus berada di sesi aktif dan di jadwal trading simbol broker. Preset
memakai sesi aktif 0–1440 menit pada jam dinding server broker. Awal inklusif
dan akhir eksklusif. Nilai awal yang lebih besar dari akhir melintasi tengah
malam. EA membaca hari server dan detik dalam hari tersebut, lalu mencocokkan
jadwal trading yang sudah diterjemahkan terminal ke zona broker, termasuk sesi
hari sebelumnya yang masih berjalan. Dengan definisi jam dinding ini, broker
menentukan transisi DST. Jam yang muncul dua kali mengikuti aturan yang sama
pada kedua kemunculan. Jam yang dilompati tidak dievaluasi. Pengguna yang ingin
menjaga jam UTC atau jam bursa tertentu perlu menyesuaikan input sesi saat
hubungan zonanya berubah. Jadwal mingguan broker dapat melewatkan pengecualian
hari libur. Jalur demo tetap menjalankan pemeriksaan broker.

Default rollover memblokir pukul 23:45:00 sampai 00:15:00 waktu broker, dengan
akhir eksklusif. Jam rollover dan lebar window sebelum/sesudahnya dapat
disesuaikan untuk broker. Input sesi atau rollover yang tidak valid ditolak saat
inisialisasi. Alasan entry mencakup `SESSION_INACTIVE`, `SESSION_CLOSED`,
`SESSION_UNKNOWN`, dan `ROLLOVER_BLOCK`.

Guard spread membandingkan `(Ask - Bid) / prior_atr_mean` dengan ambang regime
(default 0,25). Ambang persis memblokir dengan `REGIME_SPREAD_TOO_WIDE`.
Tick basi, future, kosong, spread nonpositif atau ATR invalid memblokir
dengan `SPREAD_QUOTE_INVALID`. Guard spread candle AU-008 juga berlaku.

Timer membaca kalender MT5 untuk mata uang USD. Metadata event menentukan
`CALENDAR_IMPORTANCE_HIGH`. Default window inklusif dari 30 menit sebelum
hingga 15 menit sesudah event, dalam waktu server. Event terjadwal yang masuk
window memblokir dengan `NEWS_BLOCK`. Saat filter diwajibkan, timeout, respons
parsial, event high-impact tanpa jam pasti dalam hari yang dicakup, metadata
gagal, atau cache yang belum valid/kedaluwarsa menghasilkan `NEWS_UNKNOWN`.
Respons kosong hanya dianggap clear setelah katalog USD dapat diverifikasi.
Upaya refresh dijarakkan 30 detik. Cache berlaku paling lama 60 detik, terikat
pada konteks akun dan simbol, serta dibatalkan jika clock broker meloncat
terhadap waktu monotonik atau terminal terputus. Perubahan kalender di antara
refresh baru terlihat pada pembacaan berikutnya. Menonaktifkan
`InpRequireNewsFilter` secara eksplisit melewati gate kalender.

Panel menampilkan reason entry. EA demo mengulang pemeriksaan dengan tick
eksekusi dan memeriksa ulang waktu server, kondisi pasar dan konteks quote
setelah reservasi. Jika kondisi berubah, jalur pembatalan mencatat reservasi
selesai tanpa submit. Rekonsiliasi dan proteksi posisi existing tetap diproses
sesuai aturan AU-014/015. YAML mendokumentasikan nilai referensi, sementara
EA mengambil input dari preset MT5.

[Jadwal trading simbol](https://www.mql5.com/en/book/automation/symbols/symbols_sessions)
· [Kalender MT5](https://www.mql5.com/en/docs/calendar/calendarvaluehistory)

### Replay kalender di Strategy Tester

1. Pilih EA, simbol XAUUSD broker, M15 dan periode 14–15 Januari 2025 menurut
   waktu server. Gunakan riwayat yang cukup untuk warm-up indikator dan model
   tick yang mencakup batas waktu yang ingin diamati.
2. Muat preset `Signal_Only`. Biarkan `InpRequireNewsFilter=true`, lalu aktifkan
   `InpTesterNewsFixture=true` di Tester. Fixture sintetis tertanam di EA;
   sumbernya tidak memerlukan file kalender atau koneksi broker.
3. Event contoh USD high-impact pada 14 Januari pukul 14:30 dikenal mulai
   13:45. Cari `NEWS_BLOCK` sebagai alasan utama atau tambahan antara
   14:00:00 dan 14:45:00 inklusif. Event contoh USD berdampak rendah dan
   non-USD high-impact pada 15 Januari pukul 14:30 tidak memblokir berita.
   Cakupan fixture adalah 14 Januari 00:00 sampai 16 Januari 00:00, akhir
   eksklusif. Keputusan yang membutuhkan data di luar cakupan kembali
   `NEWS_UNKNOWN`.
4. Ulangi dengan fixture dinonaktifkan untuk skenario `NEWS_UNKNOWN`.
   Periksa reason pada tick yang tersedia. Pengujian ini mengamati gate
   entry dan tetap dalam mode signal-only.

[Kalender di Strategy Tester](https://www.mql5.com/en/book/advanced/calendar/calendar_cache_tester)
