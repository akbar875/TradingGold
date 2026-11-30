# [AU-012] Position sizing dan margin gate 1:2000

- Status: DONE (fondasi terverifikasi offline, MetaEditor dan terminal NOT RUN)
- Priority: P0
- Epic / label: area:risk, priority:P0, type:feature
- Dependencies: AU-011
- Publication: [GitHub #12](https://github.com/akbar875/TradingGold/issues/12)
- PR/commit: [PR #44](https://github.com/akbar875/TradingGold/pull/44), implementasi `88fb611`.

## Latar belakang

Lot mengikuti risiko harga, bukan leverage maksimum.

## Scope dan deliverable

`PositionSizing.mqh` menghitung lot indikatif untuk rencana AU-011 yang valid.
Estimasi rugi memakai `OrderCalcProfit`, sisi terburuk zona entry, SL, dan biaya
tambahan rencana. Volume mengikuti min, step, max broker dan cap EA.
`OrderCalcMargin` memeriksa volume akhir pada entry saat ini. Panel dan Journal
menampilkan estimasi dalam mata uang akun atau reason code. Keputusan entry
tetap WAIT.

## Tasks

- [x] Verifikasi dependensi dan kontrak input/output.
- [x] Implementasikan sizing, margin, dan leverage gate dengan reason code.
- [x] Tambahkan fixture BUY/SELL, jalur gagal, dan regresi default preset.
- [x] Dokumentasikan aturan dan tambahkan default margin pada kedua preset.
- [x] Catat bukti verifikasi dan referensi PR.

## Acceptance criteria

- [x] Minimum lot di atas anggaran menghasilkan `RISK_TOO_HIGH`. Saat opsi
  leverage wajib aktif, mismatch menghasilkan `LEVERAGE_MISMATCH`.
- [x] Input invalid atau kegagalan kalkulasi mengosongkan hasil sizing.
- [x] Suite offline **PASS**. MetaEditor dan terminal **NOT RUN** karena
  compiler dan terminal pengujian tidak tersedia. Lihat [laporan tes](../TEST_REPORT.md#au-012--position-sizing-dan-margin-30-november-2026).
- [x] [Aturan risiko](../RISK_MANAGEMENT.md#sizing-dan-margin-indikatif-au-012)
  mendokumentasikan batas volume, asumsi harga dan biaya, serta cakupan margin.

## Skenario tes

Fixture MQL5 dengan stub terminal mencakup BUY/SELL, sisi terburuk zona,
biaya, step pecahan, cap EA, maksimum broker, batas budget dan margin, opsi
leverage aktif/nonaktif, kegagalan API, metadata invalid, serta hasil kosong
setelah penolakan. Pemeriksaan reason code menjaga urutan news dan AI.
Persistensi akun setelah restart mengikuti AU-013, revalidasi eksekusi AU-014,
SL monotonic AU-015 dan kalender news AU-016.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
