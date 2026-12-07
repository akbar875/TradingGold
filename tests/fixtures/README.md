# Fixture offline

Tes fondasi membangun Bar sintetis kecil di kode tes dengan timestamp epoch tetap.
Tidak ada dump akun broker, harga live, atau artifact model. Fixture ini tidak
menjadi bukti akurasi atau profitabilitas strategi.

Fixture `mql5_market_safety.cpp` menjalankan adapter sesi dan kalender
dengan API terminal yang disimulasikan. Tes juga menjalankan replay sintetis
yang sama dengan Strategy Tester. Cakupan dan langkah replay dicatat di
[panduan guard pasar](../../docs/RISK_MANAGEMENT.md#replay-kalender-di-strategy-tester).

Fixture `mql5_entry_flow.cpp` menjalankan fungsi entry EA yang diproyeksikan
langsung dari source, memakai kalkulasi plan/sizing dan format jurnal produksi.
API order, pembacaan indikator, kalender, bridge dan pembacaan akun memakai
input sintetis. Counter broker memeriksa nol pengiriman untuk blokir, satu
pengiriman pada kontrol positif, dan nol pengiriman tambahan setelah restart
saat timeout masih ambigu. Fixture lain menguji persistensi risiko akun,
validasi bridge dan pengelolaan posisi secara terpisah.
