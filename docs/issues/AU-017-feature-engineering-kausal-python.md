# [AU-017] Feature engineering kausal Python

- Status: OPEN
- Priority: P0
- Epic / label: area:ml, priority:P0, type:feature
- Dependencies: AU-006
- Publication: [GitHub #17](https://github.com/akbar875/TradingGold/issues/17)

## Latar belakang

Fitur machine learning bebas look-ahead.

## Scope dan deliverable

Builder historis Python menghasilkan 27 fitur berversi untuk keputusan
penutupan M15. Alignment H1/H4 memakai waktu tutup dan spread/ATR memakai
point broker. Batch mencatat metadata sumber dan reason code untuk baris
yang gagal. Lihat [kontrak AU-017](../ML_METHODOLOGY.md#kontrak-fitur-au-017).

## Tasks

- [ ] Verifikasi dependensi issue dan kontrak input/output.
- [ ] Implementasikan scope di atas dengan reason code dan fail-closed path.
- [ ] Tambahkan kasus positif, negatif, dan regression yang relevan.
- [ ] Perbarui dokumentasi, konfigurasi, serta bukti di docs/TEST_REPORT.md.
- [ ] Review acceptance dan tautkan PR/commit sebelum menandai DONE.

## Acceptance criteria

- [ ] Tests memastikan perubahan future candles tidak mengubah fitur masa lalu.
- [ ] Input invalid tidak menghasilkan sinyal/order/hasil sukses palsu.
- [ ] Tes yang relevan PASS; tes yang tidak tersedia ditulis NOT RUN dengan alasan.
- [ ] Dokumentasi menyebut perilaku aktual dan keterbatasan, tanpa klaim profit.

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
