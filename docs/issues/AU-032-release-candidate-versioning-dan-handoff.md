# [AU-032] Release candidate, versioning dan handoff

- Status: DONE (handoff fondasi)
- Priority: P1
- Epic / label: area:docs, priority:P1, type:feature
- Dependencies: AU-030, AU-031
- Publication: [GitHub #32](https://github.com/akbar875/TradingGold/issues/32)
- PR/commit: [PR #63](https://github.com/akbar875/TradingGold/pull/63), implementasi `9d79092`.

## Latar belakang

Paket siap diteruskan ke pengujian pengguna.

## Scope dan deliverable

Changelog dan [runbook RC](../RELEASE_HANDOFF.md) memuat catatan rilis, risiko,
gate PRD, format manifest dan prosedur arsip instalasi sumber.

## Tasks

- [x] Verifikasi AU-030 dan AU-031, dengan status forward broker demo `NOT RUN`.
- [x] Implementasikan build dan verifikasi ZIP dari byte commit Git, dengan manifest versi dan hash.
- [x] Uji paket yang valid, input invalid, dan regresi preset non-eksekusi.
- [x] Perbarui dokumentasi, versi Python, changelog, CI, dan laporan tes.
- [x] Review acceptance dan tautkan bukti pada PR.

## Acceptance criteria

- [x] All P0 complete or explicitly blocked; artefacts reproducible; no profit claims.
- [x] Input invalid tidak menghasilkan sinyal/order/hasil sukses palsu.
- [x] Tes yang relevan PASS; tes yang tidak tersedia ditulis NOT RUN dengan alasan.
- [x] Dokumentasi menyebut perilaku aktual dan keterbatasan, tanpa klaim profit.

## Skenario tes

Dua build dari commit yang sama menghasilkan SHA-256 yang sama. Verifikasi
menolak ZIP berbeda, versi invalid, file wajib hilang, dan hash baseline yang
berubah. Pemeriksaan dari ekstraksi serta batas verifikasi broker tercatat
di [laporan AU-032](../TEST_REPORT.md#au-032--handoff-kandidat-fondasi).

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
