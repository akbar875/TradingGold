# [AU-029] Panduan Windows MT5, broker suffix, FAQ dan preset

- Status: DONE (panduan, setup offline dan compile MetaEditor)
- Priority: P1
- Epic / label: area:docs, priority:P1, type:feature
- Dependencies: AU-022
- Publication: [GitHub #29](https://github.com/akbar875/TradingGold/issues/29)
- PR/commit: [PR #60](https://github.com/akbar875/TradingGold/pull/60), implementasi `fe62f46`.

## Latar belakang

User bisa install dengan instruksi dari nol.

## Scope dan deliverable

README v3 berbahasa Indonesia, setup PowerShell, panduan suffix dan izin MT5,
preset signal-only, FAQ reason code, serta runbook verifikasi chart demo.
Lihat [panduan instalasi](../INSTALL_WINDOWS_MT5.md) dan [FAQ](../TROUBLESHOOTING.md).

## Tasks

- [x] Verifikasi dependensi AU-022 dan kontrak input/output.
- [x] Dokumentasikan default aman, izin, reason code, dan perilaku saat gate menolak.
- [x] Uji setup venv bersih serta penolakan interpreter hilang atau tidak didukung.
- [x] Verifikasi kedua preset, tautan panduan dan bukti compile MetaEditor.
- [x] Tautkan PR dan [laporan pengujian](../TEST_REPORT.md#au-029--setup-windows-dan-verifikasi-mt5).

## Acceptance criteria

- [x] Setup berhasil dari venv bersih. Panduan menjelaskan diagnosis suffix,
  izin, dan verifikasi kedua preset signal-only.
- [x] Interpreter invalid berhenti sebelum membuat venv. Simbol invalid ditolak
  sebelum koneksi MT5. News unknown dan AI invalid yang diwajibkan memblokir entry.
- [x] Tes terfokus dan compile MetaEditor PASS. Sesi chart broker demo dan
  Strategy Tester dicatat sebagai NOT RUN pada laporan.
- [x] Panduan menjelaskan perilaku panel dan keterbatasan fase A tanpa klaim profit.

## Skenario tes

CI Windows menjalankan `scripts/setup_windows.ps1`, lalu `scripts/test_offline.ps1`.
Verifikasi chart di sesi broker demo mengikuti [runbook](../INSTALL_WINDOWS_MT5.md#verifikasi-pada-chart-demo).

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
