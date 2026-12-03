# [AU-020] Model registry, calibration dan quality gate

- Status: DONE (registry dan inferensi terverifikasi offline)
- Priority: P0
- Epic / label: area:ml, priority:P0, type:feature
- Dependencies: AU-019
- Publication: [GitHub #20](https://github.com/akbar875/TradingGold/issues/20)
- PR/commit: [PR #52](https://github.com/akbar875/TradingGold/pull/52),
  implementasi `4a2a53e`.

## Latar belakang

Model tidak aktif bila kedaluwarsa atau kualitas buruk.

## Scope dan deliverable

Kalibrasi dari prediksi walk-forward pengembangan, gate final holdout,
registry JSON berversi SHA-256, expiry, deteksi drift, retrain manual dan
pemilihan versi eksplisit. CLI `predict` memeriksa satu candle M15 tertutup
dan menghasilkan diagnostik lokal. Lihat
[kontrak AU-020](../ML_METHODOLOGY.md#registry-dan-inferensi-au-020).

## Tasks

- [x] Verifikasi AU-019 dan kontrak histori, model, serta keluaran diagnostik.
- [x] Implementasikan kalibrasi, registry, prediksi serta reason code fail-closed.
- [x] Uji fit RF sintetis, parity probabilitas, mutasi holdout, rollback dan penolakan.
- [x] Perbarui dokumentasi, konfigurasi, serta bukti di docs/TEST_REPORT.md.
- [x] Review acceptance dan tautkan PR/commit.

## Acceptance criteria

- [x] Model invalid atau hilang memberi `WAIT` tanpa probabilitas pada Python,
  termasuk saat `require_ai=true`. Validasi transport dan keputusan EA mengikuti
  AU-021/AU-022.
- [x] Input invalid memberi `NOT_READY`, exit 1 dan reason code.
- [x] Suite offline **PASS** dengan 268 tes. MetaEditor, histori broker dan
  forward demo **NOT RUN**, di luar verifikasi offline ini. Lihat
  [laporan tes](../TEST_REPORT.md#au-020--registry-dan-inferensi-offline-3-desember-2026).
- [x] Dokumentasi menjelaskan provenance, data sintetis, dan batas verifikasi.

## Skenario tes

Mutasi final holdout menjaga temperatur dan Brier kalibrasi pengembangan.
Tes prediksi memeriksa versi hilang, hash rusak, schema dan source mismatch,
expiry, data stale, drift, probabilitas invalid, serta pemilihan ulang versi.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
