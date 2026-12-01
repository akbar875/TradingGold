# [AU-013] Proteksi akun: drawdown, frekuensi, cooldown, kill switch

- Status: DONE (fondasi terverifikasi offline, MetaEditor dan terminal NOT RUN)
- Priority: P0
- Epic / label: area:risk, priority:P0, type:feature
- Dependencies: AU-012
- Publication: [GitHub #13](https://github.com/akbar875/TradingGold/issues/13)
- PR/commit: [PR #45](https://github.com/akbar875/TradingGold/pull/45), implementasi `697ada2`.

## Latar belakang

Kerugian dan frekuensi order dibatasi.

## Scope dan deliverable

Gate EA menyimpan baseline ekuitas hari broker, penanda daily loss, dan
jumlah entry harian tertinggi yang terlihat. Riwayat dan posisi broker
memasok hitungan entry, posisi, serta cooldown. Kill switch mendapat
prioritas sebelum analisis sinyal. [Kontrak risiko](../RISK_MANAGEMENT.md#proteksi-akun-au-013)
menjelaskan cakupan akun, rollover, ownership, dan kondisi fail-closed.

## Tasks

- [x] Verifikasi AU-012 sudah merged dan kontrak input/output gate.
- [x] Implementasikan gate dengan reason code dan jalur fail-closed.
- [x] Tambahkan fixture terminal offline dan regresi preset.
- [x] Perbarui konfigurasi, aturan risiko, arsitektur, dan laporan tes.
- [x] Review acceptance dan tautkan PR/commit beserta bukti tes.

## Acceptance criteria

- [x] Fixture offline menunjukkan status limit bertahan saat restart. Gate
  memblokir entry dan source EA bebas API mutasi posisi. SL server-side
  existing pada terminal demo **NOT RUN**.
- [x] Akun, file, riwayat, posisi, atau konfigurasi invalid menghasilkan WAIT.
- [x] Suite offline **PASS**, MetaEditor dan Strategy Tester **NOT RUN**.
  Lihat [laporan tes](../TEST_REPORT.md#au-013--proteksi-akun-1-desember-2026).
- [x] Dokumen risiko menyebut perilaku, keputusan rollover, dan keterbatasan.

## Skenario tes

Fixture mencakup baseline hilang/rusak, limit tepat di batas, restart
setelah equity pulih, file terkunci, rollover dengan posisi carry, partial
fill/close, riwayat menyusut, cooldown lintas restart, serta posisi manual
di hedging dan netting. Parity memastikan preset tetap signal-only.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
