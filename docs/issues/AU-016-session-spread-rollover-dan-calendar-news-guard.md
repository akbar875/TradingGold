# [AU-016] Session, spread, rollover dan calendar news guard

- Status: DONE (fondasi terverifikasi offline, verifikasi native NOT RUN)
- Priority: P0
- Epic / label: area:risk, priority:P0, type:feature
- Dependencies: AU-008
- Publication: [GitHub #16](https://github.com/akbar875/TradingGold/issues/16)
- PR/commit: [PR #48](https://github.com/akbar875/TradingGold/pull/48),
  implementasi `d2bba9d`.

## Latar belakang

Sistem tidak membuka posisi pada kondisi pasar tidak aman.

## Scope dan deliverable

EA memakai sesi aktif dan rollover yang dapat dikonfigurasi dalam waktu server,
jadwal trading simbol broker, spread tick terhadap ATR historis, dan kalender
MT5 untuk USD high-impact. Guard mengikuti waktu broker pada perubahan DST,
termasuk sesi lintas tengah malam. Kalender terverifikasi dapat meloloskan
gate. Kalender yang gagal diverifikasi memblokir saat filter diwajibkan.
Replay sintetis tersedia secara opt-in di Strategy Tester. Lihat
[kontrak dan cara replay](../RISK_MANAGEMENT.md#guard-pasar-au-016).

## Tasks

- [x] Verifikasi dependensi AU-008 dan kontrak jam, spread, dan kalender.
- [x] Implementasikan scope dengan reason code dan fail-closed path.
- [x] Tambahkan kasus positif, negatif, dan regresi.
- [x] Perbarui dokumentasi, konfigurasi dan bukti tes.
- [x] Review acceptance dan tautkan PR/commit.

## Acceptance criteria

- [x] News unavailable saat wajib menghasilkan WAIT. Fixture Strategy Tester
  dipakai dalam tes offline dan prosedur replay didokumentasikan.
- [x] Input invalid memblokir entry. Kandidat teknikal diagnostik tetap
  tunduk pada reason code. Guard akhir dievaluasi sesudah reservasi.
- [x] Suite offline **PASS**. MetaEditor, Tester dan broker demo **NOT RUN**
  karena compiler dan terminal tidak tersedia. Lihat
  [laporan tes](../TEST_REPORT.md#au-016--guard-pasar-dan-kalender-2-desember-2026).
- [x] Dokumentasi menyebut perilaku aktual dan keterbatasan.

## Skenario tes

Fixture offline mencakup sesi terpecah dan lintas tengah malam, perubahan
jadwal dan lompatan jam server, batas rollover/spread, tick invalid, kalender
parsial, timeout, metadata hilang, cache kedaluwarsa, batas window news dan
jangkauan replay. Regresi memastikan pemeriksaan akhir berada setelah reservasi
dan jalur pembatalan menyelesaikan jurnal sebelum submit.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
