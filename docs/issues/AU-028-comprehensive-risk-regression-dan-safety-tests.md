# [AU-028] Comprehensive risk regression dan safety tests

- Status: DONE (regresi offline dan compile MetaEditor)
- Priority: P0
- Epic / label: area:risk, priority:P0, type:feature
- Dependencies: AU-014, AU-015, AU-021
- Publication: [GitHub #28](https://github.com/akbar875/TradingGold/issues/28)
- PR/commit: [PR #59](https://github.com/akbar875/TradingGold/pull/59), implementasi `d72048a`.

## Latar belakang

Bug yang merugikan dicegah oleh test.

## Scope dan deliverable

Test suite min lot, no margin, bad spread, stale AI, daily loss, restart, netting, stop freeze.

File/modul terkait: mt5/Include/Aurum/, config/default.yaml, tests/test_risk.py. Nama modul yang belum tersedia adalah target
implementasi, bukan klaim source sudah lengkap.

## Tasks

- [x] Verifikasi kontrak AU-014, AU-015 dan AU-021 serta alur keputusan AU-022.
- [x] Baca ulang proteksi akun setelah reservasi dan pertahankan reason code fail-closed.
- [x] Uji kontrol positif, skenario penolakan dan restart melalui fungsi produksi EA dengan broker sintetis.
- [x] Perbarui panduan risiko dan [bukti pengujian](../TEST_REPORT.md#au-028--regresi-risiko-dan-keselamatan-ea-6-desember-2026). Tes preset memeriksa default signal-only, auto OFF dan demo-only.
- [x] Review acceptance dan tautkan PR serta commit.

## Acceptance criteria

- [x] Skenario negatif teruji memblokir submit. Auto OFF menghasilkan nol panggilan order walaupun rencana BUY valid.
- [x] Fixture memeriksa reason code, sizing invalid, dan hasil ambigu yang tetap menunggu rekonsiliasi.
- [x] Regresi offline dan MetaEditor PASS. Strategy Tester serta broker demo NOT RUN pada AU-028, dengan batas bukti dicatat di laporan pengujian.
- [x] Dokumentasi menjelaskan perilaku aktual dan batas verifikasi sintetis.

## Skenario tes

Min lot over budget, margin gagal, leverage mismatch, news unknown, restart dan SL monotonic.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
