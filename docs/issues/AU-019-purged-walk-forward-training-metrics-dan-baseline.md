# [AU-019] Purged walk-forward training, metrics dan baseline

- Status: DONE (training dan evaluasi terverifikasi offline)
- Priority: P0
- Epic / label: area:ml, priority:P0, type:feature
- Dependencies: AU-018
- Publication: [GitHub #19](https://github.com/akbar875/TradingGold/issues/19)
- PR/commit: [PR #51](https://github.com/akbar875/TradingGold/pull/51),
  implementasi `7562ee3`.

## Latar belakang

Akurasi AI diuji pada data out-of-sample.

## Scope dan deliverable

`aurum.cli train` dan `evaluate` menjalankan Random Forest deterministik dengan
purged expanding walk-forward, embargo, dan final holdout. Laporan offline
menggunakan replay rules-only dengan provenance yang cocok dan membandingkan
rules-only, ML-only, rules + ML, dan WAIT pada bar yang sama.
Lihat [kontrak AU-019](../ML_METHODOLOGY.md#training-dan-evaluasi-au-019).

## Tasks

- [x] Verifikasi dependensi AU-018 dan kontrak input/output.
- [x] Implementasikan splitter, evaluator, manifest lokal, dan reason code.
- [x] Tambahkan tes protokol, kasus negatif, dan regresi kebocoran label.
- [x] Perbarui dokumentasi, opsi CLI, dependensi CI, dan bukti pengujian.
- [x] Review acceptance dan tautkan PR/commit.

## Acceptance criteria

- [x] Seed tetap, purge horizon aktual termasuk batas yang sama, embargo pada
  timeline asli, dan final holdout terisolasi dari pengembangan.
- [x] Input invalid menolak evaluasi dengan `NOT_READY`, tanpa laporan parsial.
- [x] Suite offline **PASS** dengan 247 tes. MetaEditor, histori broker, replay EA,
  dan forward demo **NOT RUN**. Lihat [laporan tes](../TEST_REPORT.md#au-019--evaluasi-purged-walk-forward-3-desember-2026).
- [x] Metodologi menjelaskan manifest, replay, metrik, biaya asumsi, dan batas riset.

## Skenario tes

Mutasi final holdout, reproducibility, embargo melintasi gap sesi, purge pada
batas identik, label validasi yang menyeberang fold, tiga kelas training,
JSON duplikat, mismatch provenance, dan replay yang tidak lengkap. Kasus
ambiguitas label diperiksa oleh AU-018. Expiry dan quality gate masuk AU-020.

Offline dengan extra `dev,ml` memakai `scripts/test_offline.ps1` atau runner
Python yang sama dengan CI. Verifikasi MetaEditor dan broker di luar tes riset ini.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
