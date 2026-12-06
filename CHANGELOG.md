# Changelog

## 0.3.0rc1 — kandidat handoff fondasi

- Arsip sumber instalasi Windows/MT5 dari commit Git tertentu, dengan manifest
  versi Python, versi properti EA dan SHA-256 per berkas. Prosedur build,
  verifikasi dan batas penggunaan tercatat di [handoff RC](docs/RELEASE_HANDOFF.md).
- AU-019–AU-022: evaluasi offline purged walk-forward, quality gate dan registry
  model, inferensi closed-bar, bridge atomik dan konfirmasi AI di EA.
- AU-023–AU-025: backtest biaya, ekspor/replay OOS dan benchmark ketahanan offline.
- AU-027–AU-031: jurnal audit lokal, regresi risiko, panduan instalasi Windows,
  checker bukti forward demo dan penerbit issue idempotent.
- Default EA dan preset tetap signal-only. Dashboard masih menampilkan empty
  states read-only. Lihat [laporan tes](docs/TEST_REPORT.md) untuk bukti
  verifikasi dan skenario broker yang masih `NOT RUN`.

### Perubahan sejak 0.3.0.dev0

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
