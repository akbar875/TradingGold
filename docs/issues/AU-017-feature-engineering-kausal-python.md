# [AU-017] Feature engineering kausal Python

- Status: DONE (fitur historis terverifikasi offline)
- Priority: P0
- Epic / label: area:ml, priority:P0, type:feature
- Dependencies: AU-006
- Publication: [GitHub #17](https://github.com/akbar875/TradingGold/issues/17)
- PR/commit: [PR #49](https://github.com/akbar875/TradingGold/pull/49),
  implementasi `c5aeef6`.

## Latar belakang

Fitur machine learning bebas look-ahead.

## Scope dan deliverable

Builder historis Python menghasilkan 27 fitur berversi untuk keputusan
penutupan M15. Alignment H1/H4 memakai waktu tutup dan spread/ATR memakai
point broker. Batch mencatat metadata sumber dan reason code untuk baris
yang gagal. Lihat [kontrak AU-017](../ML_METHODOLOGY.md#kontrak-fitur-au-017).

## Tasks

- [x] Verifikasi dependensi AU-006 dan kontrak input/output.
- [x] Implementasikan fitur berversi dengan reason code dan fail-closed path.
- [x] Tambahkan kasus positif, negatif, dan regresi yang relevan.
- [x] Perbarui dokumentasi, konfigurasi, dan bukti tes.
- [x] Review acceptance dan tautkan PR/commit.

## Acceptance criteria

- [x] Mutasi masa depan masing-masing M15/H1/H4 tidak mengubah vektor,
  waktu sumber, atau status baris pada cutoff sebelumnya.
- [x] Input invalid ditolak atau menghasilkan baris tanpa vektor fitur.
- [x] Suite offline **PASS** dengan 220 tes. Integrasi broker, parity buffer
  MT5, dan MetaEditor **NOT RUN** pada verifikasi offline ini. Lihat
  [laporan tes](../TEST_REPORT.md#au-017--fitur-historis-kausal-2-desember-2026).
- [x] Metodologi mendokumentasikan formula, satuan, jendela dan batas kontrak.

## Skenario tes

Prefix invariance saat candle masa depan M15, H1, atau H4 dimutasi, batas
tutup dan stale HTF, gap sesi, metadata bercampur, warm-up, nilai non-finite,
RSI naik/turun/datar, serta spread/ATR dengan dua nilai point.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
