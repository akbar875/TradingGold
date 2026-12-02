# [AU-015] Breakeven, trailing dan partial TP yang aman

- Status: DONE (fondasi terverifikasi offline, verifikasi native NOT RUN)
- Priority: P0
- Epic / label: area:risk, priority:P0, type:feature
- Dependencies: AU-014
- Publication: [GitHub #15](https://github.com/akbar875/TradingGold/issues/15)
- PR/commit: [PR #47](https://github.com/akbar875/TradingGold/pull/47), implementasi `c2178e2`.

## Latar belakang

Posisi terbuka dikelola tanpa memperbesar stop risk.

## Scope dan deliverable

EA demo-auto mengelola break-even +1R berbasis risiko awal dari opening fill
dan trailing ATR/swing +1,5R berbasis M15 tertutup. Partial TP tetap OFF
secara default dan opt-in untuk hedging FOK. Lihat
[kontrak manajemen posisi](../RISK_MANAGEMENT.md#manajemen-posisi-au-015).

Implementasi berada di `mt5/Include/Aurum/PositionManagement.mqh`,
`PositionActions.mqh`, dan EA. Default bersama tercatat di YAML dan preset.
Fixture eksekusi dan indikator menjalankan kontrak modul MQL5 secara offline.

## Tasks

- [x] Verifikasi AU-014 dan ketersediaan bukti history serta jurnal entry.
- [x] Implementasikan stop monotonik dan partial TP guarded dengan reason code.
- [x] Uji jalur positif, negatif, restart, timeout, dan regresi preset.
- [x] Perbarui dokumentasi, preset, serta bukti di laporan tes.
- [x] Review acceptance dan tautkan PR/commit serta bukti verifikasi.

## Acceptance criteria

- [x] Fixture memverifikasi SL monotonik BUY/SELL dan pemeriksaan stop/freeze.
      Intent persisten mencegah partial berulang pada posisi yang sama.
- [x] Konteks dan data invalid memblokir mutasi, sementara hasil ambigu
      menunggu bukti broker sebelum dikonfirmasi.
- [x] Suite offline PASS. Compile MetaEditor dan verifikasi native NOT RUN di
      [laporan tes AU-015](../TEST_REPORT.md#au-015--manajemen-posisi-demo-2-desember-2026).
- [x] Dokumentasi mencatat biaya estimasi, mode partial yang didukung,
      kebijakan rekonsiliasi, dan batas Common Files.

## Skenario tes

Ambang BUY/SELL, freeze dan tick grid, volume sisa, netting/reversal dan
ownership, timeout dan restart, retcode, write/flush, serta regresi gate entry.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
