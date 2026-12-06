# Troubleshooting

| Status | Langkah |
|---|---|
| `SETUP_PYTHON_UNAVAILABLE` / `SETUP_PYTHON_UNSUPPORTED` | Cek `py -0p`. Pasang Python 3.11+ 64-bit atau pilih interpreter secara eksplisit dengan `.\scripts\setup_windows.ps1 -Python 'C:\path\ke\python.exe'`. |
| `SETUP_VENV_FAILED` | Baca output `venv` dan periksa apakah folder repo dan `TEMP` dapat ditulis. Bila `.venv` menunjuk ke instalasi Python lama, pindahkan folder itu sebelum mengulang setup. |
| `SETUP_DEPENDENCIES_FAILED` | Baca output pip dan periksa akses ke indeks paket, termasuk ketersediaan wheel untuk interpreter yang dipilih. Jalankan ulang setup setelah penyebab diselesaikan. |
| `SETUP_OFFLINE_DOCTOR_FAILED` | Baca reason pada output doctor dan cek konfigurasi repo. Setup yang berhasil menampilkan `OFFLINE / BROKER_NOT_CHECKED`. |
| `ModuleNotFoundError: aurum` / `TRAIN_ML_DEPENDENCY_MISSING` | Jalankan setup dari repo dan gunakan `.\.venv\Scripts\python.exe` untuk CLI. Setup memasang extra `dev` dan `ml`. |
| `MT5_PACKAGE_MISSING` | Jalankan `.\.venv\Scripts\python.exe -m pip install -e '.[mt5]'` dari root repo di Windows. |
| `MT5_INITIALIZE_FAILED` / terminal terputus | Buka terminal MT5 Desktop yang dimaksud dan login ke akun demo melalui terminal. |
| `CONFIG_SYMBOL_INVALID` / `SYMBOL_UNAVAILABLE` | Salin nama simbol persis dari Market Watch, termasuk suffix. Gunakan nama yang sama pada chart M15 dan `--symbol`. Argumen dengan whitespace di dalam nama ditolak. |
| `MT5_TRADE_NOT_ALLOWED` / `SYMBOL_TRADE_NOT_ALLOWED` | Doctor memeriksa izin selain kesiapan data. Periksa izin pada output dan gunakan `fetch-data` untuk diagnosis history dalam sesi signal-only dengan Algo Trading mati. |
| `COMMON_FILES_UNAVAILABLE` | Buka **File > Open Shared Data Folder** di terminal yang dipakai. Periksa keberadaan `Files` di `Common` dan akses pengguna Windows yang menjalankan terminal dan Python. |
| `TICK_INVALID_OR_STALE` / `DATA_GAP_UNEXPLAINED` | Periksa sesi pasar, koneksi, bid/ask, clock UTC dan history broker. Isi periode penutupan yang sudah diverifikasi bila history melintasinya. |
| `NEWS_UNKNOWN` / `NEWS_BLOCK` | Periksa koneksi, waktu server, dan Economic Calendar USD. Pertahankan filter news aktif dan tunggu data valid atau blackout selesai. |
| `AI REQUIRED` dengan `ML_NOT_CONFIGURED` atau kegagalan bridge | Periksa pin model, expiry, TTL dan kecocokan akun, server, simbol serta M15 terakhir. Lihat [kontrak AI](SIGNAL_SCHEMA.md#input-ea-dan-fallback). |
| `EXECUTION_SETTINGS_INVALID` | Muat ulang `Signal_Only.set` dan cek `InpSignalOnly=true`, `InpEnableAutoTrade=false`, `InpDemoOnly=true`. |
| `EXECUTION_TRADE_DISABLED` | Pada sesi demo-auto terpisah, periksa izin terminal, EA dan akun demo sesuai [prosedur AU-014](RISK_MANAGEMENT.md#eksekusi-demo-au-014). |
| `EXECUTION_RECONCILE_PENDING` / `EXECUTION_STATE_UNAVAILABLE` | Pertahankan jurnal, cek retcode/order/deal di Journal dan History, lalu ikuti [prosedur recovery](RISK_MANAGEMENT.md#eksekusi-demo-au-014). Reservasi menunggu rekonsiliasi hasil ambigu. |
| Compile `NOT RUN` atau `FAIL` | Cek reason di `reports/mql5-status.txt`. Untuk `COMPILER_UNAVAILABLE` tentukan path MetaEditor. Untuk error include, periksa `-StandardInclude` dan log compiler. |

HTML demo memakai harga simulasi dan dependency PWA yang tidak dilampirkan. Jangan
menafsirkan saldo atau order HTML sebagai koneksi akun MT5.
