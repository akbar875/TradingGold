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

## Gate akun dan eksekusi lanjutan

News unknown ketika wajib, data stale, AI invalid ketika wajib, spread berlebih,
state restart ambigu, kill switch dan daily gate harus memblokir entry baru.

Daily baseline harus persist berdasarkan hari broker, memasukkan floating loss,
dan tidak reset karena restart. Definisi rollover/timezone/DST harus terdokumentasi
dan diuji sebelum eksekusi diaktifkan. Ownership account/symbol/magic/ticket dan
reconciliation perlu diuji. SL tidak boleh dilonggarkan oleh trailing.

Gate akun dan eksekusi lanjutan mengikuti AU-013 sampai AU-016, AU-028 dan AU-033.
