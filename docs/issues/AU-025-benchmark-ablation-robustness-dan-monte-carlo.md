# [AU-025] Benchmark ablation, robustness dan Monte Carlo

- Status: DONE (benchmark dan replay sintetis terverifikasi offline)
- Priority: P1
- Epic / label: area:backtest, priority:P1, type:feature
- Dependencies: AU-023
- Publication: [GitHub #25](https://github.com/akbar875/TradingGold/issues/25)
- PR/commit: [PR #57](https://github.com/akbar875/TradingGold/pull/57), implementasi `07b4760`.

## Latar belakang

Mengetahui apakah ML benar-benar menambah nilai.

## Scope dan deliverable

CLI `benchmark` memakai simulator AU-023 untuk membandingkan rules-only,
ML-only, gabungan dan WAIT pada semua fold walk-forward dan final holdout.
Laporan memuat selisih setelah biaya, stress spread/slippage dan variasi setup,
hasil per sesi/regime, rolling performance, serta bootstrap blok trade dengan
seed eksplisit. Referensi input dan provenance OOS dicocokkan sebelum laporan
diterbitkan. [Kontrak manifest dan laporan](../BACKTEST_GUIDE.md#benchmark-oos-stress-biaya-dan-monte-carlo-au-025)

Modul terkait `python/aurum/benchmark.py`, `python/aurum/backtest.py`, dan
`tests/test_benchmark.py`.

## Tasks

- [x] Verifikasi dependensi AU-023 dan kontrak input/output.
- [x] Implementasikan benchmark dengan reason code dan jalur fail-closed.
- [x] Uji ablation, stress, rolling, bootstrap, serta receipt dan input invalid.
- [x] Dokumentasikan konfigurasi manifest dan bukti di [laporan tes](../TEST_REPORT.md#au-025--benchmark-oos-offline).
- [x] Review acceptance dan tautkan PR/commit.

## Acceptance criteria

- [x] Walk-forward dan final holdout terpisah. Tabel regime/sesi menyertakan jumlah
      bar, jumlah trade, dan status sampel kosong.
- [x] Input invalid menghasilkan `NOT_READY` tanpa laporan baru. CLI bersifat
      signal-only dengan `WAIT` dan `execution_available=false`.
- [x] Verifikasi offline PASS. Histori broker, MetaEditor, Strategy Tester, serta
      forward demo **NOT RUN** untuk AU-025.
- [x] Panduan mencatat asumsi replay OHLC, provenance konteks yang diberikan
      pemanggil, dan batas bootstrap. Hasil fixture hanya menguji simulator.

## Skenario tes

Regresi AU-023 mencakup entry setelah sinyal, biaya lengkap dan SL-first.
Fixture AU-025 memeriksa pengulangan benchmark, stress yang mengubah fill,
ablation lintas fold, receipt hasil `evaluate --include-oos`, dan penolakan
perubahan OHLC, rules, prediksi ML, hash, timestamp konteks serta output alias.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
