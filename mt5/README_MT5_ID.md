# EA fondasi Aurum

EA fondasi menampilkan snapshot indikator closed-bar M15/H1/H4, market regime,
aksi WAIT dalam mode default, serta kandidat M15 dengan ID dan skor heuristik
ketika setup teknikal lolos. Plan indikatif mencakup entry MARKET, zona, SL,
TP tunggal, estimasi R:R, dan waktu kedaluwarsa saat validasi harga lolos.
Kedua preset memakai signal-only. Mode demo-auto memeriksa akun dan gate sebelum
request, lalu merekonsiliasi hasil dari broker. Guard per tick memeriksa spread,
sesi broker, rollover, dan kalender USD. Status news yang belum tersedia
memblokir entry saat news diwajibkan. Lihat
[kontrak eksekusi demo](../docs/RISK_MANAGEMENT.md#eksekusi-demo-au-014),
[guard pasar dan replay kalender](../docs/RISK_MANAGEMENT.md#guard-pasar-au-016),
[instalasi](../docs/INSTALL_WINDOWS_MT5.md), dan
[aturan strategi](../docs/STRATEGY_RULES.md). Verifikasi MetaEditor dan broker
demo diperlukan sebelum uji forward.
