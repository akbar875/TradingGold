# Risiko dan batas tahap fondasi

EA fondasi tidak memiliki OrderSend/CTrade atau manajemen posisi. Semua input
auto ditolak. Preset Demo_Conservative sengaja tetap non-eksekusi hingga AU-014
dan seluruh dependensi selesai. Jangan memasang scaffold sebagai pengelola posisi.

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
  Aksi EA tetap `WAIT`. SL/TP server-side dan revalidasi pada tick eksekusi
  mengikuti AU-014.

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
lokal. SL/TP broker tetap bergantung pada broker. Pengiriman order, reservasi slot
lintas chart, revalidasi tepat sebelum kirim, dan pengelolaan SL mengikuti AU-014
dan AU-015. MetaEditor, Strategy Tester, DST broker, dan SL existing pada terminal
demo memerlukan verifikasi native.
