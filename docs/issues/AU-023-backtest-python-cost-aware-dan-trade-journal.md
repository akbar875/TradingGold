# [AU-023] Backtest Python cost-aware dan trade journal

- Status: DONE (simulator dan replay terverifikasi offline)
- Priority: P0
- Epic / label: area:backtest, priority:P0, type:feature
- Dependencies: AU-011, AU-019
- Publication: [GitHub #23](https://github.com/akbar875/TradingGold/issues/23)
- PR/commit: [PR #55](https://github.com/akbar875/TradingGold/pull/55), implementasi `224cd78`.

## Latar belakang

Evaluasi strategi menghasilkan daftar trade dapat diaudit.

## Scope dan deliverable

Simulasi M15 offline memakai plan harga dari replay berversi, biaya eksplisit,
SL-first, stop/freeze level, aturan volume dan margin. Jalur CLI menghasilkan
jurnal, status penolakan, equity curve dan metrik untuk empat pembanding.
`evaluate --include-oos` menghasilkan prediksi per bar dari model fold.
Backtest dapat mencocokkan input ML dengan artefak itu melalui `--oos`.
Lihat [panduan backtest](../BACKTEST_GUIDE.md).

## Tasks

- [x] Verifikasi dependensi issue dan kontrak input/output.
- [x] Implementasikan scope di atas dengan reason code dan fail-closed path.
- [x] Tambahkan kasus positif, negatif, dan regression yang relevan.
- [x] Dokumentasikan manifest, asumsi simulasi, dan konfigurasi broker.
- [x] Review acceptance dan tautkan PR/commit.

## Acceptance criteria

- [x] Jurnal, net P/L, DD, PF dan expectancy R dihasilkan oleh simulator.
      Fixture merekonsiliasi biaya dan menguji perubahan data masa depan.
- [x] Input invalid menghasilkan `NOT_READY` tanpa laporan sukses.
- [x] Suite offline **PASS** dengan 344 tes. MetaEditor, Strategy Tester, backtest
      broker dan forward demo **NOT RUN**. Lihat [laporan](../TEST_REPORT.md#au-023--backtest-python-offline).
- [x] Dokumentasi menjelaskan model OHLC, keterbatasan dan bukti fixture.

## Skenario tes

Entry setelah sinyal, spread bar sebelumnya, biaya per sisi dan per lot, swap
selama penutupan sesi, gap stop, SL-first intrabar, guard news/AI, validasi broker,
rekonsiliasi trade dengan ekuitas, serta replay OOS deterministik.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
