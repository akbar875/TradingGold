# Panduan MT5 Aurum v3

Lihat [handoff kandidat fondasi](../docs/RELEASE_HANDOFF.md) untuk
memverifikasi arsip sumber sebelum mengikuti instalasi MT5.

Gunakan [panduan instalasi dan verifikasi chart demo](../docs/INSTALL_WINDOWS_MT5.md)
untuk compile, memilih simbol broker, dan memuat preset. Untuk masalah setup,
izin terminal, atau keputusan `WAIT`, lihat [FAQ](../docs/TROUBLESHOOTING.md).

EA fondasi menampilkan snapshot indikator closed-bar M15/H1/H4, market regime,
keputusan BUY/SELL/WAIT, sumber AI atau rules-only, serta kandidat M15 dengan
ID dan skor heuristik ketika setup teknikal lolos. Plan indikatif mencakup entry MARKET, zona, SL,
TP tunggal, estimasi R:R, dan waktu kedaluwarsa saat validasi harga lolos.
Kedua preset memuat `InpSignalOnly=true`, `InpEnableAutoTrade=false` dan
`InpDemoOnly=true`. Mode demo-auto memeriksa akun dan gate sebelum
request, lalu merekonsiliasi hasil dari broker. Guard per tick memeriksa spread,
sesi broker, rollover, dan kalender USD. Status news yang belum tersedia
memblokir entry saat news diwajibkan. Lihat
[kontrak eksekusi demo](../docs/RISK_MANAGEMENT.md#eksekusi-demo-au-014),
[guard pasar dan replay kalender](../docs/RISK_MANAGEMENT.md#guard-pasar-au-016),
[input AI dan fallback](../docs/SIGNAL_SCHEMA.md#input-ea-dan-fallback),
[snapshot dashboard read-only](../docs/DASHBOARD_GUIDE.md#snapshot-ea),
[instalasi](../docs/INSTALL_WINDOWS_MT5.md), dan
[aturan strategi](../docs/STRATEGY_RULES.md). Verifikasi MetaEditor dan broker
demo diperlukan sebelum uji forward.

Gunakan [checklist forward demo dan format bukti](../docs/DEMO_FORWARD_TEST.md)
untuk mencatat interval observasi, skenario yang dijalankan, dan hasil checker.
