# Changelog

## Unreleased — 23 November 2026

- AU-004: compile terisolasi per run, parameter CLI MetaEditor resmi, timeout,
  validasi ringkasan log dan EX5 baru, serta status kegagalan dengan reason code.
- Regresi runner Windows mencakup false PASS, stale evidence, launch failure,
  timeout proses nyata, dan error input/output; compile MetaEditor tetap NOT RUN.
- Publisher completion opt-in memverifikasi issue milik sendiri dan PR merged
  ke main; default dry-run tetap dipertahankan.
- AU-006: validasi OHLCV, gap sesi UTC, overlap, dan outlier, konversi spread
  memakai broker point, serta snapshot kausal M15/H1/H4.
- AU-008: konfirmasi H4 closed-bar, klasifikasi market regime, filter arah dan
  pemblokiran pada data invalid di EA. Aksi tetap WAIT pada fase fondasi.
- AU-009: evaluator trend pullback dan breakout-retest M15, invalidation dan
  chase limit, serta deduplikasi kandidat teknikal per candle di Journal.
- AU-010: skor heuristik closed-bar dengan bukti per aturan, alasan WAIT
  terurut, serta ID kandidat dan deduplikasi Journal dalam scope akun broker.
- AU-011: plan indikatif entry MARKET, SL struktur + ATR, satu TP, R:R estimasi,
  pembulatan tick, dan pemeriksaan jarak broker. Aksi entry tetap WAIT.
- AU-014: jalur entry demo opt-in di EA dengan SL/TP pada request, preflight
  broker, state persisten per akun, retry terbatas, dan rekonsiliasi order/deal.
  Kedua preset tetap signal-only.
- AU-015: break-even, trailing ATR/swing dari bar tertutup, dan partial TP
  opt-in untuk demo hedging dengan rekonsiliasi persisten. Partial TP default OFF.
- AU-016: sesi broker dan rollover yang dapat dikonfigurasi, guard spread/ATR,
  kalender USD high-impact fail-closed, dan replay news sintetis di Tester.
- AU-017: builder Python dengan 27 fitur historis berversi, alignment M15/H1/H4
  berdasarkan waktu tutup, spread berbasis point broker, dan reason code per baris.
- AU-018: label training triple-barrier M15 dengan horizon dan jarak ATR yang
  dapat dikonfigurasi, `WAIT` untuk dual-touch, dan timestamp horizon untuk purge.

## 0.3.0.dev0 — 22 November 2026

- Audit keenam berkas awal dan preservasi baseline v2.
- Fondasi paket Python, konfigurasi fail-closed, CLI doctor dan kontrak modul.
- Validator closed-bar awal dan tes negatif offline.
- EA diagnostik tanpa eksekusi, dua preset non-eksekusi, runner compile.
- Dashboard empty state read-only, CI, 33 issue lokal dan publisher dry-run.
- Belum mengimplementasikan strategi, ML v3, backtest atau eksekusi demo/live.
