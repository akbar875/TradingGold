# [AU-014] Order execution demo, retcode, idempotency

- Status: DONE (fondasi terverifikasi offline, verifikasi native NOT RUN)
- Priority: P0
- Epic / label: area:mql5, priority:P0, type:feature
- Dependencies: AU-013
- Publication: [GitHub #14](https://github.com/akbar875/TradingGold/issues/14)
- PR/commit: [PR #46](https://github.com/akbar875/TradingGold/pull/46), implementasi `ccc0dc2`.

## Latar belakang

Tidak ada double execution atau order tanpa SL.

## Scope dan deliverable

EA demo memakai CTrade, preflight broker, SL/TP pada request, deviation dan
filling broker, retry terbatas, OnTradeTransaction, dan jurnal persisten
berbasis ID sinyal. Pengaman news dan AI yang diwajibkan tetap fail-closed.
Lihat [kontrak eksekusi](../RISK_MANAGEMENT.md#eksekusi-demo-au-014).

## Tasks

- [x] Verifikasi AU-013 dan kontrak input/output admin EA, sinyal, sizing dan risiko.
- [x] Implementasikan eksekusi demo dan rekonsiliasi fail-closed dengan reason code.
- [x] Tambahkan fixture request, jurnal, retry dan rekonsiliasi serta regresi preset.
- [x] Perbarui dokumentasi, konfigurasi, serta laporan tes.
- [x] Review acceptance dan tautkan PR/commit beserta bukti.

## Acceptance criteria

- [x] Auto OFF dan demo-only menjadi default. Fixture mencakup deduplikasi
  setelah restart dan retcode request maupun bukti fill.
- [x] Input invalid, akun di luar demo, SL/TP hilang, history belum lengkap,
  atau state hilang/rusak menolak entry dan hasil sukses palsu. Provision
  dilakukan secara eksplisit dalam signal-only pada akun demo baru.
- [x] Suite offline PASS. Compile MetaEditor dan verifikasi native NOT RUN di
  [laporan tes AU-014](../TEST_REPORT.md#au-014--eksekusi-demo-1-desember-2026).
- [x] Dokumentasi menyebut batas Common Files, ketergantungan news/AI dan
  status verifikasi native.

## Skenario tes

Compile MetaEditor; closed-bar BUY/SELL/WAIT; data gagal, restart, ownership dan retcode.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
