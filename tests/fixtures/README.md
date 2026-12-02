# Fixture offline

Tes fondasi membangun Bar sintetis kecil di kode tes dengan timestamp epoch tetap.
Tidak ada dump akun broker, harga live, atau artifact model. Fixture ini tidak
menjadi bukti akurasi atau profitabilitas strategi.

Fixture `mql5_market_safety.cpp` menjalankan adapter sesi dan kalender
dengan API terminal yang disimulasikan. Tes juga menjalankan replay sintetis
yang sama dengan Strategy Tester. Cakupan dan langkah replay dicatat di
[panduan guard pasar](../../docs/RISK_MANAGEMENT.md#replay-kalender-di-strategy-tester).
