# [AU-024] MQL5 tester-compatible OOS signal replay

- Status: DONE (offline dan fixture native)
- Priority: P1
- Epic / label: area:backtest, priority:P1, type:feature
- Dependencies: AU-021, AU-023
- Publication: [GitHub #24](https://github.com/akbar875/TradingGold/issues/24)
- PR/commit: [PR #56](https://github.com/akbar875/TradingGold/pull/56)

## Latar belakang

Tester dapat mereproduksi prediksi OOS tanpa Python live.

## Scope dan deliverable

`evaluate --include-oos` menyediakan aksi dan probabilitas per penutupan M15.
`export-signals` membekukan satu fold di CSV. Reader di EA memakai waktu
simulasi, konfigurasi offset server dan file Common Files yang dipin SHA-256.
Jalur ini signal-only dan menulis `OOS_REPLAY` untuk perbandingan per candle.
Lihat [panduan](../BACKTEST_GUIDE.md#replay-prediksi-oos-di-strategy-tester-au-024)
dan [bukti pengujian](../TEST_REPORT.md#au-024--ekspor-dan-replay-prediksi-oos).

## Tasks

- [x] Verifikasi dependensi issue dan kontrak input/output.
- [x] Implementasikan scope di atas dengan reason code dan fail-closed path.
- [x] Tambahkan kasus positif, negatif, dan regression yang relevan.
- [x] Perbarui dokumentasi, konfigurasi, serta bukti di docs/TEST_REPORT.md.
- [x] Review acceptance dan tautkan PR/commit sebelum menandai DONE.

## Acceptance criteria

- [x] Ekspor deterministik, reader native cocok dengan CSV Python, tanpa WebRequest atau kalender live.
- [x] Input invalid gagal tertutup. Strategy Tester memakai mode signal-only.
- [x] Suite offline, compile native dan fixture parser PASS. Run Strategy Tester penuh dan paritas Journal end-to-end **NOT RUN** karena terminal menolak mulai tanpa akun.
- [x] Dokumentasi menyebut perilaku aktual dan keterbatasan, tanpa klaim profit.

## Skenario tes

Entry setelah sinyal, biaya lengkap, SL-first intrabar, OOS replay deterministik.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
