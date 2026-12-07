# Laporan verifikasi fondasi — 23 November 2026 (Asia/Jakarta)

Scope: scaffold fase A, bukan validasi strategi atau rilis trading.
Lingkungan: Windows, Python 3.12.14 dari runtime bawaan Codex, venv lokal.
Python sistem/launcher belum menemukan instalasi mandiri; runtime bawaan dipakai
untuk QA. Tidak ada login broker atau operasi order yang dijalankan.

| Pemeriksaan | Status | Bukti / perintah |
|---|---|---|
| Inspeksi 6 berkas awal dan preservasi hash | PASS | Seluruh SHA256 cocok. Tes regresi membandingkan keenam berkas dengan BASELINE_HASHES.json dan ikut dijalankan oleh pytest di CI. |
| Sintaks Python (15 file), TOML dan JSON | PASS | ast.parse, compileall, tomllib, json.loads |
| Sintaks PowerShell 4 script | PASS | System.Management.Automation.Language.Parser |
| Struktur YAML workflow CI | PASS | Pemeriksaan trigger push/PR, matrix OS/Python dan permission read-only. |
| Pytest fondasi | PASS | `scripts/test_offline.ps1`: 96 passed, tanpa skip (termasuk AU-004). JUnit di `reports/pytest.xml`. |
| Publisher dry-run | PASS | `python scripts/publish_issues.py --dry-run --provider auto`: 33 issue |
| .gitignore runtime/privacy | PASS | git check-ignore .env, data/private.csv, logs/private.jsonl, models/private.joblib dan .venv |
| Instal editable / import | PASS | `pip install --no-index --no-build-isolation -e ".[dev]"` setelah dependensi tersedia, `aurum.cli doctor --offline` menunjukkan SIGNAL_ONLY |
| Ruff lint / format | PASS | `scripts/test_offline.ps1`: 17 file sesuai format, lint lulus |
| Mypy strict | PASS | `scripts/test_offline.ps1`: 6 modul lulus |
| Compile MetaEditor | NOT RUN | MetaEditor tidak ditemukan; runner exit 2 dan reports/mql5-status.txt |
| MT5/broker integration dan forward demo | NOT RUN | Terminal/account/data broker tidak tersedia untuk pengujian ini |
| Training ML v3 dan backtest broker | NOT RUN | Modul masih backlog; tidak ada hasil akurasi/P&L |
| Streamlit runtime / visual QA | NOT RUN | Extra dashboard tidak dipasang; source syntax diperiksa |
| Coverage safety | PASS | Ambang 90% per modul dengan pengukuran branch. Hasil lokal: config 99%, CLI 97%, data quality 100%, MT5 client 100%. |
| GitHub Actions AU-003 | PASS | [Run PR #35](https://github.com/akbar875/TradingGold/actions/runs/45051372481) pada commit implementasi `2bdeab2`: empat job lulus (Ubuntu/Windows × Python 3.11/3.12), empat artefak tes tersedia. |
| Issue remote AU-003 | OPEN | Scope terverifikasi terhadap [GitHub #3](https://github.com/akbar875/TradingGold/issues/3). |

JUnit, coverage XML dan output compile disimpan di `reports/`, yang diabaikan
oleh Git. CI mengunggah laporan pytest dan coverage dari setiap kombinasi
OS/Python yang mencapai tahap pembuatan laporan. Runner bersama menghentikan
pemeriksaan bila satu modul safety di bawah 90%. Ambang 100% sengaja dicoba
pada CLI yang terukur 97% dan menghasilkan exit 2.

Tes meliputi penolakan konfigurasi eksekusi/tipe salah/angka nonfinite, closed-bar
boundary dan OHLC invalid, diagnosa MT5 mock dengan masking dan shutdown, offline
doctor tanpa broker, perintah yang belum tersedia exit nonzero, static order API
checks, parity default Python/EA/preset, 33 issue unik, schema JSON valid, publisher
dry-run tanpa jaringan dan skip marker issue existing.

AU-003 memeriksa keberadaan kedua preset wajib, penolakan auto trading di preset,
kegagalan inisialisasi MT5 dan pemilihan simbol, data simbol/tick yang hilang,
serta shutdown dan exit CLI saat diagnostik melempar exception.

Pada run awal ada error temp sandbox pytest dan mock importlib yang terlalu luas.
Temp dipindah ke reports/pytest-tmp dan mock dibatasi pada modul adapter. Run ulang
54 tes PASS. Tindak lanjut AU-001/AU-002 menambah regresi untuk hash keenam
baseline, YAML ambigu atau invalid, angka di luar rentang float, dan konfigurasi
efektif dari override simbol. Tes diagnostik memakai mock. Verifikasi MetaEditor
dan broker tidak dijalankan ulang pada tindak lanjut ini.

## AU-004 — runner compile dan pelaporan, 23 November 2026

Branch `codex/au-004-compile-reporting`, [PR #36](https://github.com/akbar875/TradingGold/pull/36),
commit implementasi `3c4b2e4`, Windows PowerShell 7, Python 3.12.14.
Dependency AU-002 DONE. `scripts/test_offline.ps1` PASS: **96 passed, tanpa skip**,
17 file lolos format/lint, 6 modul lolos mypy. Coverage safety tetap config 99%,
CLI 97%, data quality 100%, MT5 client 100%. JUnit dan coverage di `reports/`.
Hash keenam baseline ikut diverifikasi oleh tes dan tidak berubah.

18 tes baru menjalankan runner PowerShell asli dalam workspace fixture berspasi.
Tes memverifikasi dua format ringkasan sukses (log UTF-16 BOM), termasuk
WaitForExit/Refresh/ExitCode pada proses PowerShell nyata yang exit 0; compiler/source/
include tidak tersedia, timeout invalid, launch failure setelah PASS lama,
timeout dengan proses PowerShell nyata yang dipastikan berhenti, exit compiler
nonzero, log 10 errors/warning/summary ambigu/diagnostic error/hilang, dan EX5
hilang/kosong/lama. Tes sukses memakai artifact dummy, **bukan hasil compile EA**.
Enam tes publisher completion memverifikasi dry-run tanpa jaringan, penyelesaian
issue sendiri, dan penolakan owner/merge/base/link yang tidak sesuai.

Parse PowerShell PASS. Runner tanpa METAEDITOR_PATH: **NOT RUN**, reason
`COMPILER_UNAVAILABLE`, exit 2; bukti `reports/mql5-status.txt`. MetaEditor,
kompilasi MQL5 nyata, terminal/broker dan demo forward **NOT RUN** pada pekerjaan
ini. Tidak ada operasi order atau perubahan mode aman EA.

Runner baru memakai `/include` dan `/log` sesuai
[dokumentasi MetaEditor](https://www.metatrader5.com/en/metaeditor/help/beginning/integration_ide),
workspace build unik, log summary tunggal 0 errors/0 warnings, EX5 baru tidak
kosong, timeout 120 detik (1..600), dan reason code dengan exit 0/1/2.
Status run sebelumnya dibatalkan sebelum validasi/launch.

CI [run PR #36](https://github.com/akbar875/TradingGold/actions/runs/45053773769)
pada `f7a249b`: keempat job Windows/Linux × Python 3.11/3.12 PASS.
Job Windows menjalankan 96 tes; job Linux melewati 18 kontrak runner Windows
secara eksplisit. Hasil ini tidak menyatakan kompilasi MetaEditor PASS.

## AU-005 — diagnostik broker dan history MT5, 23 November 2026

[PR #37](https://github.com/akbar875/TradingGold/pull/37), commit implementasi
`3b0d22c`, Windows PowerShell 7 dan Python 3.12.14. `scripts/test_offline.ps1`
PASS dengan **145 tes**, 17 file lulus Ruff, dan 6 modul lulus mypy. Coverage
branch safety config 99%, CLI 97%, data quality 100%, adapter MT5 99%.
Regresi hash enam baseline ikut lulus.

Tes mock memeriksa suffix persis, metadata broker, leverage aktual, masking
akun, izin ditolak, quote basi dan spread nonfinite. Untuk M15/H1/H4, tes
memeriksa posisi 1, missing/short history, candle berjalan, NaN, duplikasi,
urutan terbalik, history basi, dan pelaporan gap. Tes perubahan sesi
memastikan data dibuang dan koneksi ditutup. Kedua perintah juga diuji dari
shell tanpa paket MT5. Keduanya mengembalikan `NOT_READY /
MT5_PACKAGE_MISSING` dan exit 1.

Integrasi MT5/broker demo **NOT RUN** karena paket MT5 tidak terpasang dan
terminal demo tidak tersedia untuk verifikasi. Kompilasi EA **NOT RUN** karena
MetaEditor tidak tersedia. Mode safe tetap diuji offline. Klasifikasi gap sesi
sebelumnya dilacak di AU-006. Freshness registry model dilacak di AU-020.

## AU-006 — kualitas candle dan snapshot UTC, 23 November 2026

[PR #38](https://github.com/akbar875/TradingGold/pull/38), commit implementasi
`2969bf8`. `scripts/test_offline.ps1` **PASS**, 176 tes pada Windows dan Python 3.12.14.
Ruff, pemeriksaan format, mypy, doctor offline, dan regresi hash keenam
baseline lulus. Coverage branch modul config 99%, CLI 97%, data quality 99%,
dan adapter MT5 98%.

Regresi memeriksa overlap walaupun timestamp meningkat, gap tanpa jadwal
yang gagal di CLI, penutupan sesi UTC yang mencakup seluruh gap, spread
harga berdasarkan broker point, spread nol pada snapshot M15, OHLCV yang
rusak, outlier, dan batas stale satu interval. Fixture MT5 memverifikasi
posisi 1 dan penolakan candle terbuka. Regresi snapshot mengubah nilai
candle masa depan dan memverifikasi hasil lama tetap sama. `doctor` diuji
dengan H4 yang baru tutup setelah batas keputusan M15.

Integrasi terminal MT5/broker demo **NOT RUN** karena paket dan terminal demo
untuk pengujian tidak tersedia. Kompilasi MetaEditor **NOT RUN** karena
compiler tidak tersedia. Pengujian sinyal final **NOT RUN** karena engine
sinyal masih scaffold. Tes snapshot memverifikasi kontrak input ke engine.

## AU-007 — indikator MQL5 closed-bar, 23 November 2026

[PR #39](https://github.com/akbar875/TradingGold/pull/39), commit implementasi
`19d7b8d`. `scripts/test_offline.ps1` **PASS**, 177 tes pada Windows dengan
Python 3.12.14 dan MinGW g++ 14.2. Ruff, format, mypy, doctor offline, dan
verifikasi hash keenam baseline lulus.

Fixture C++ menjalankan `Indicators.mqh` produksi dengan API terminal stub.
Tes memeriksa timeframe, periode, buffer, angka fixture, cutoff H1 tepat di
pergantian jam, dan nilai H1 yang tetap sama ketika data setelah cutoff berubah.
Kasus negatif meliputi periode invalid, pembuatan handle gagal sebagian,
history atau kalkulasi belum siap, gap M15/H1, buffer parsial, EMPTY_VALUE,
NaN, ATR negatif, rollover saat membaca, serta pemulihan pada tick berikutnya.
Fixture memverifikasi pelepasan handle berulang dan pembuatan ulang.

Compile MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`, exit 2,
`reports/mql5-status.txt`). Pengujian attach/detach, Strategy Tester, dan
perbandingan nilai indikator native **NOT RUN** karena MetaEditor dan terminal
tidak tersedia. Fixture memeriksa kontrak pembacaan dan cleanup offline.
EA tetap menampilkan WAIT. BUY/SELL, ownership, dan retcode mengikuti issue
engine sinyal dan eksekusi.

Checklist verifikasi terminal untuk AU-007

1. Jalankan `scripts/compile_mql5.ps1 -MetaEditor <path>` dan simpan log serta
   EX5 baru.
2. Di chart demo dengan preset Signal_Only, bandingkan nilai setiap buffer
   dengan Data Window indikator bawaan untuk simbol, timestamp sumber,
   timeframe, dan periode yang sama. Periksa pergantian M15 dan jam H1.
   Selama candle M15 berjalan, nilai snapshot tertutup harus tetap sama.
3. Uji history belum siap, periode invalid, lepas dan pasang ulang EA.
   Periksa panel atau Journal untuk reason code serta status WAIT.

## AU-008 — market regime H1/H4, 23 November 2026

[PR #40](https://github.com/akbar875/TradingGold/pull/40), commit implementasi
`fa2942f`. Hasil CI tercantum di [checks PR](https://github.com/akbar875/TradingGold/pull/40/checks).

`scripts/test_offline.ps1` **PASS** pada Windows dan Python 3.12.14 dengan
**178 tes**. Ruff, format, mypy, doctor offline, dan hash keenam baseline lulus.
Fixture C++ menjalankan `Indicators.mqh` dan `Regime.mqh` dengan API terminal
stub. Fixture dan tes parity memverifikasi periode H4 dan ambang preset,
cutoff H1/H4, pemilihan candle saat pergantian H4, pelepasan handle,
klasifikasi bullish/bearish/range/unsafe, konflik, serta batas ADX, ATR,
spread, dan konsolidasi. Kasus negatif mencakup H4 basi/tidak siap, rollover
selama pembacaan, hasil parsial, gap M15, OHLC rusak, spread nol, broker point
invalid dan ATR baseline invalid. Uji transisi memeriksa pemblokiran arah
saat data gagal, retry setelah history pulih dan perhitungan ulang setelah
handle dibuat kembali.

Compile MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`, runner exit 2,
`reports/mql5-status.txt`). Strategy Tester, perbandingan nilai indikator
native, attach/detach, dan terminal demo **NOT RUN** karena MetaEditor serta
terminal untuk pengujian tidak tersedia. EA tetap WAIT dan preset memakai
SignalOnly=true, AutoTrade=false, DemoOnly=true.

## AU-009 — setup entry M15, 24 November 2026

[PR #41](https://github.com/akbar875/TradingGold/pull/41), implementasi
`4394862`. `scripts/test_offline.ps1` **PASS** pada Windows dan Python
3.12.14 dengan **178 tes**. Ruff, format, mypy, doctor offline, serta
verifikasi hash keenam baseline lulus. Hasil CI ada di [checks PR](https://github.com/akbar875/TradingGold/pull/41/checks).

Fixture C++ menjalankan include MQL5 produksi dengan API terminal stub.
Kasus mencakup BUY dan SELL untuk setiap setup, WAIT pada sentuhan intrabar,
body breakout lemah, false breakout, batas retest, batas chase limit,
invalidation, batas stop struktur, dan dua pola pada satu candle. Uji data
mencakup future bar di luar window, gap, OHLC invalid, quote basi/terbalik,
hasil parsial, rollover, dan retry. Stub file menguji klaim lintas instance,
restart, bar lama, kegagalan lock/tulis/flush dan ukuran file rusak. Tes
parity memeriksa kedua preset dan suite memeriksa ketiadaan jalur order.

Compile MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`,
`reports/mql5-status.txt`). Strategy Tester dan attach/restart pada terminal
demo **NOT RUN** karena terminal pengujian tidak tersedia. Verifikasi native
masih perlu memeriksa panel WAIT, quote Bid/Ask, dan satu catatan Journal saat
dua chart simbol yang sama berjalan serta setelah EA dipasang ulang.

## AU-010 — skor heuristik dan reason codes, 24 November 2026

[PR #42](https://github.com/akbar875/TradingGold/pull/42), implementasi
`17d2e58`. Hasil CI ada di [checks PR](https://github.com/akbar875/TradingGold/pull/42/checks).

`scripts/test_offline.ps1` **PASS** pada Windows dan Python 3.12.14 dengan
**178 tes**. Ruff, format, mypy, doctor offline, dan hash keenam baseline lulus.
Fixture C++ menjalankan `Signals.mqh` bersama evaluator setup, regime dan file
klaim dengan API terminal stub. Kasus uji mencakup BUY dan SELL untuk kedua
setup, rincian skor 75 dan 100, ID yang stabil selama evaluasi tick, dan
isolasi dimensi akun, server, simbol, timeframe, bar, setup, dan arah.

Kasus negatif mencakup skor 100 saat news/AI tetap memblokir entry, prioritas
news dibanding konflik H1/H4, ATR dan spread sama-sama gagal, data basi, bar
bergeser, NaN, quote invalid, chase, setup invalid, akun invalid, kandidat
dengan bar yang salah, lock file gagal, serta restart dan deduplikasi.
Tes safety memeriksa kedua preset dan ketiadaan jalur order.

Compile MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`, runner exit 2,
`reports/mql5-status.txt`). Strategy Tester, panel/Journal native dan demo
**NOT RUN** karena terminal tidak tersedia. Fixture offline memakai stub
terminal. Tes ownership dan retcode mengikuti AU-014.

## AU-011 — rencana entry, SL dan TP, 30 November 2026

[PR #43](https://github.com/akbar875/TradingGold/pull/43), implementasi
`f19963b`. Hasil CI ada di [checks PR](https://github.com/akbar875/TradingGold/pull/43/checks).

`scripts/test_offline.ps1` **PASS** pada Windows dengan Python 3.12.14 dan
**178 tes**. Ruff, format, mypy, doctor offline, dan hash enam baseline lulus.

Fixture C++ menjalankan evaluator `TradePlan.mqh` bersama setup MQL5 dengan
stub terminal. Kasus positif mencakup BUY pullback dan SELL breakout, level
SL/TP pada grid dengan tick size berbeda dari point, serta R:R bersih dengan
biaya tambahan. Kasus penolakan mencakup stop/freeze dari Bid/Ask yang tepat,
SL final di luar batas ATR, TP di pivot, quote basi, quote terbalik, entry
keluar zona, dan data tidak valid. Fixture juga menguji reset hasil, tidak
membaca bar di luar jendela, serta urutan gate WAIT. Tes safety memeriksa
default pada preset, parity ambang bersama, dan ketiadaan API order.

Compile MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`). Strategy Tester,
panel/Journal native dan demo **NOT RUN** karena terminal tidak tersedia.

## AU-012 — position sizing dan margin, 30 November 2026

[PR #44](https://github.com/akbar875/TradingGold/pull/44), implementasi
`88fb611`. Hasil CI tersedia di [checks PR](https://github.com/akbar875/TradingGold/pull/44/checks).

`scripts/test_offline.ps1` **PASS**, 178 tes pada Windows dan Python 3.12.14.
Ruff, format, mypy, doctor offline, dan hash keenam baseline lulus. Coverage
branch modul config 99%, CLI 97%, data quality 100%, dan adapter MT5 98%.

Fixture C++ memakai `PositionSizing.mqh` produksi dengan stub
`OrderCalcProfit` dan `OrderCalcMargin`. Fixture menguji BUY/SELL, harga
terburuk dalam zona, biaya tambahan, batas budget minimum lot, step pecahan,
cap, volume maksimum, margin tepat di ambang dan sedikit melampaui, serta
leverage 500 dengan gate aktif/nonaktif. Kasus gagal juga mencakup metadata
invalid, harga invalid atau kedaluwarsa, kegagalan API, angka nonfinite,
dan rugi final di atas anggaran setelah kalkulasi ulang. Fixture memeriksa
hasil kosong pada setiap penolakan, pemulihan setelah error dan urutan
reason code news/AI. Tes safety memeriksa parity default margin di kedua preset.

Compile MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`, exit 2,
`reports/mql5-status.txt`). Strategy Tester, panel/Journal native, validasi
perhitungan broker dan demo **NOT RUN** karena terminal tidak tersedia.

## AU-013 — proteksi akun, 1 Desember 2026

[PR #45](https://github.com/akbar875/TradingGold/pull/45), implementasi
`697ada2`. Hasil CI tersedia di [checks PR](https://github.com/akbar875/TradingGold/pull/45/checks).

`scripts/test_offline.ps1` **PASS** dengan Python 3.12.14 pada Windows,
187 tes. Ruff, pemeriksaan format, mypy, doctor offline, dan hash keenam
baseline lulus. Coverage branch config 99%, CLI 97%, data quality 99%, dan
adapter MT5 98%.

Fixture C++ menjalankan evaluator akun, rekonsiliasi deal/posisi, dan
pembacaan/penulisan state produksi dengan stub terminal. MQL5 dynamic array
dipetakan ke vector C++ dalam fixture. Kasus mencakup ambang daily loss
inklusif, equity pulih setelah lock, dua instance membaca state bersama,
restart, rollover, file rusak/terkunci/gagal ditulis, perubahan input,
riwayat menyusut, akun flat dan posisi carry, cash flow, disconnect, serta
pemisahan state Strategy Tester. Fixture juga mencakup deduplikasi partial
fill, partial close, biaya, manual close, loss streak lintas hari, cooldown
setelah restart, ownership hedging/netting, reversal, dan reason code.
Tes safety memeriksa default kedua preset dan larangan API mutasi posisi.

MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`, exit 2,
`reports/mql5-status.txt`). Strategy Tester, rollover/DST broker dan
SL existing pada terminal demo **NOT RUN** karena terminal tidak tersedia.
Fixture membuktikan jalur gate bebas mutasi posisi. Konfirmasi SL server-side
dan revalidasi tepat sebelum order terkait juga dengan AU-014 dan AU-015.

## AU-014 — eksekusi demo, 1 Desember 2026

[PR #46](https://github.com/akbar875/TradingGold/pull/46), implementasi
`ccc0dc2`. `scripts/test_offline.ps1` **PASS** pada Windows dengan Python
3.12.14 dan 188 tes. Ruff, format, mypy, doctor offline, dan hash keenam
baseline lulus. Lihat juga [checks PR](https://github.com/akbar875/TradingGold/pull/46/checks).

Fixture offline memakai source journal dan adapter broker dengan API terminal
yang disimulasikan. Skenario mencakup BUY/SELL closed-bar, WAIT saat gate wajib
unknown, SL/TP pada request, deviation dan filling, blokir akun real/contest
dan Tester, nol pengiriman saat izin gagal, lock dua chart, restart dari
reservasi, timeout dan fill terlambat, volume partial fill, kepemilikan salah,
SL hilang, deduplikasi per bar, retry pada quote baru, provision eksplisit,
blokir saat state hilang/rusak dan kegagalan write/flush. Suite safety memeriksa kedua preset dan satu-satunya
lokasi pemanggilan CTrade, serta jalur Python/dashboard read-only.

MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`). Strategy Tester, fill dan
proteksi server-side pada broker demo **NOT RUN** karena compiler dan terminal
tidak tersedia. Fixture tidak memverifikasi perilaku broker native.

## AU-015 — manajemen posisi demo, 2 Desember 2026

[PR #47](https://github.com/akbar875/TradingGold/pull/47), implementasi
`c2178e2`. Verifikasi CI tersedia di [checks PR](https://github.com/akbar875/TradingGold/pull/47/checks).

`scripts/test_offline.ps1` **PASS** dengan Python 3.12.14 pada Windows.
188 tes lulus, termasuk hash keenam baseline. Ruff, format, mypy, dan doctor
offline lulus. Coverage branch config 99%, CLI 97%, data quality 99%, dan
adapter MT5 98%.

Fixture C++ menjalankan source produksi dengan API terminal yang disimulasikan.
Kasus mencakup BUY dan SELL di ambang +1R/+1,5R, pembulatan tick, stop
monotonik, TP tetap, freeze, ATR/swing shift 1, bar gap dan rollover
saat baca, serta pengelolaan tanpa data H4. Fixture juga menguji jurnal
AU-014 lama, tiket berubah, restart dengan timeout, konfirmasi fill terlambat,
lock lintas chart, netting/reversal dan ownership asing, partial OFF, volume
minimum dan FOK, satu partial saat retry/restart, state rusak, kegagalan
write/flush, dan perubahan quote setelah pemeriksaan. Regresi Python menjaga
mode read-only dan kedua preset signal-only.

MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`). Strategy Tester dan verifikasi
broker demo **NOT RUN** karena terminal tidak tersedia. Simulasi belum
memverifikasi retcode, komentar order, dan fill pada broker native.

## AU-016 — guard pasar dan kalender, 2 Desember 2026

[PR #48](https://github.com/akbar875/TradingGold/pull/48), implementasi
`d2bba9d`. Matriks CI tersedia di [checks PR](https://github.com/akbar875/TradingGold/pull/48/checks).

`scripts/test_offline.ps1` **PASS** pada Windows dengan Python 3.12.14.
196 tes lulus, termasuk hash keenam baseline. Ruff, format, mypy,
dan doctor offline lulus. Coverage config 99%, CLI 97%,
data quality 99%, dan adapter MT5 98%.

Fixture C++ menjalankan evaluator dan adapter kalender/sesi dengan API
terminal yang disimulasikan. Tiga deklarasi array dinamis adapter
ditranslasi ke vector C++ untuk fixture. Kasus mencakup sesi terpecah,
ekor sesi hari sebelumnya, batas rollover, perubahan jadwal broker,
spread pada ambang dan tick invalid. Tes kalender mencakup respons
parsial, timeout, metadata hilang, event tanpa jam pasti, hasil kosong
terverifikasi, cache basi, pergantian akun, diskoneksi, dan lompatan jam.
Fixture replay yang sama dengan Tester diuji pada batas window news,
waktu jadwal diketahui dan batas cakupan. Regresi memeriksa prioritas
reason code dan integrasi pembatalan setelah reservasi sebelum submit.

MetaEditor **NOT RUN** (`COMPILER_UNAVAILABLE`). Strategy Tester dan broker
demo **NOT RUN** karena terminal tidak tersedia. Validasi kalender MT5,
jadwal sesi aktual dan transisi DST broker masih memerlukan terminal.
Lihat [prosedur replay](RISK_MANAGEMENT.md#replay-kalender-di-strategy-tester).

## AU-017 — fitur historis kausal, 2 Desember 2026

[PR #49](https://github.com/akbar875/TradingGold/pull/49), implementasi
`c5aeef6`. Matriks CI tersedia di [checks PR](https://github.com/akbar875/TradingGold/pull/49/checks).

`scripts/test_offline.ps1` **PASS** pada Windows dengan Python 3.12.14.
220 tes lulus, termasuk hash keenam baseline. Ruff, format, mypy, doctor
offline dan ambang coverage lulus. Coverage fitur 96%, config 99%, CLI
97%, data quality 99%, dan adapter MT5 98%.

Fixture sintetis membandingkan baris riwayat terpotong, penuh dan dimutasi
pada masing-masing timeframe. Tes memeriksa nilai vektor, status, dan waktu
tutup sumber. Kasus tambahan mencakup cutoff HTF tepat, stale, warm-up,
gap dengan dan tanpa jadwal, metadata bercampur, OHLCV/spread invalid,
denominator nol atau non-finite, urutan kolom, dan satuan indikator.

Broker MT5, parity buffer indikator MT5, dan MetaEditor **NOT RUN**.
Verifikasi ini menggunakan data sintetis dan hanya mengubah modul Python.

## AU-018 — label triple-barrier, 2 Desember 2026

[PR #50](https://github.com/akbar875/TradingGold/pull/50), implementasi
`79e2677`. Lihat [matriks CI](https://github.com/akbar875/TradingGold/pull/50/checks).

`scripts/test_offline.ps1` **PASS** pada Windows dengan Python 3.12.14.
238 tes lulus, termasuk hash keenam baseline. Ruff, format, mypy, doctor
offline, dan seluruh ambang coverage lulus. Coverage config 99%, CLI 97%,
data quality 99%, dan adapter MT5 98%.

Fixture sintetis menguji sentuhan inklusif BUY/SELL, prioritas sentuhan pertama,
dual-touch, expiry, gap harga, horizon kustom, dan ekor tanpa horizon lengkap.
Jendela dengan gap histori tak terjelaskan atau OHLC invalid tetap tanpa target
meski ada sentuhan awal. Gap sesi terjadwal mempertahankan waktu akhir horizon
aktual. Mutasi harga di masa depan dapat mengubah target dalam horizon tanpa
mengubah fitur pada waktu keputusan. Mutasi setelah horizon mempertahankan keduanya.

MetaEditor dan integrasi broker **NOT RUN**. Verifikasi ini memakai histori
sintetis pada jalur label training Python offline.

## AU-019 — evaluasi purged walk-forward, 3 Desember 2026

[PR #51](https://github.com/akbar875/TradingGold/pull/51), implementasi `7562ee3`.
Lihat [matriks CI](https://github.com/akbar875/TradingGold/pull/51/checks).

`scripts/test_offline.ps1` **PASS** pada Windows dengan Python 3.12.14.
247 tes lulus, termasuk hash keenam baseline. Ruff, format, mypy, doctor
offline, dan seluruh ambang coverage lulus. Coverage config 99%, CLI 98%,
data quality 99%, dan adapter MT5 98%.

Smoke test memakai manifest sintetis dari `tests/test_train.py`, seed 42,
scikit-learn 1.9.1, dua fold validasi masing-masing 36 candle, holdout 40,
horizon dua candle, dan embargo satu candle. Final holdout menilai 38 dari 40
bar. Dua bar terakhir belum memiliki label lengkap. Akhir horizon training
terakhir adalah `1602000`, sebelum keputusan evaluasi pertama `1602900`.
Fixture juga membuktikan bahwa mutasi final holdout dapat mengubah hasil holdout
sementara hasil fold pengembangan tetap identik.

| Pembanding pada fixture sintetis | Balanced accuracy | Coverage BUY/SELL |
|---|---:|---:|
| Rules-only | 0,247 | 0,684 |
| ML-only | 0,667 | 0,342 |
| Rules + ML | 0,333 | 0,000 |
| WAIT | 0,333 | 0,000 |

Brier multiclass ML-only pada fixture adalah 0,173. Angka tersebut menguji
laporan klasifikasi dengan pola harga sintetis. MetaEditor, training histori
broker, replay EA, dan forward demo **NOT RUN**.

## AU-020 — registry dan inferensi offline, 3 Desember 2026

[PR #52](https://github.com/akbar875/TradingGold/pull/52), implementasi
`4a2a53e`. Tes terfokus registry dan training lulus 22 kasus pada Windows,
Python 3.12.14, dan scikit-learn 1.9.1. Fixture sintetis menjalankan fit,
kalibrasi, registrasi JSON, prediksi, retrain, dan penolakan kandidat di
bawah ambang. Mutasi final holdout mengubah Brier holdout sementara suhu
dan Brier kalibrasi pengembangan tetap sama. Model hilang, rusak, expired,
mismatch, drift, dan input stale menghasilkan `WAIT` tanpa probabilitas.

Runner CI `python scripts/test_offline.py` **PASS** di Windows. 268 tes lulus,
termasuk pemeriksaan hash keenam baseline. Ruff, format, mypy, dan doctor
offline lulus. Coverage config 98%, CLI 96%, data quality 99%, dan adapter
MT5 98%. Lihat [check PR #52](https://github.com/akbar875/TradingGold/pull/52/checks).

MetaEditor, training histori broker, serta forward demo **NOT RUN**.
Integrasi bridge dan keputusan EA dilacak di AU-021 dan AU-022.

## AU-021 — bridge sinyal

Implementasi dan bukti penerimaan di [PR #53](https://github.com/akbar875/TradingGold/pull/53).
Suite offline Windows lulus 322 tes sebelum regresi tambahan runner. Setelah
perbaikan native dan penambahan regresi runner, 68 tes terfokus lulus.
Fixture offline memakai byte CSV yang dibuat writer Python dan mengujinya dengan
validator Python serta parser MQL5 pada C++ stub. Kasus mencakup UTF-8 dan quoting,
angka dalam notasi ilmiah, versi tak dikenal, mismatch akun/server/simbol/candle,
expiry serta TTL, payload parsial, corrupt, terlalu besar, dan probabilitas
invalid. Tes Windows menahan handle reader tanpa delete sharing lalu memeriksa
bahwa publisher gagal tertutup dan pulih saat handle dilepas.

MetaEditor 5.0 build 6368 menghasilkan **0 errors, 0 warnings** dan EX5 EA baru
(runner `COMPILE_VERIFIED`, run `2f2494186ac1409dbecb33e8519e5b1f`).
Fixture `AurumBridgeNative.mq5` menghasilkan `AU021_NATIVE_PASS` di terminal
portable build 6368 dengan chart sintetis AURUMTEST. Fixture menerima payload
golden Python dan menolak stale, account mismatch, parsial, corrupt, dan versi
asing dengan hasil kosong. Uji native juga menangkap perbedaan inisialisasi
string MQL5 yang diperbaiki dengan reset aksi eksplisit.

Validasi dengan data broker demo **NOT RUN**. Fixture native berjalan tanpa
login broker, dengan algo trading nonaktif. Penggabungan AI gate dan panel ada
di AU-022.

## AU-022 — keputusan AI dan panel chart

[PR #54](https://github.com/akbar875/TradingGold/pull/54) menghubungkan
kandidat teknikal AU-010 dan bridge AU-021 ke panel serta jalur demo EA.
Runner offline Windows lulus 323 tes, Ruff, mypy, doctor offline, dan
ambang coverage safety. Fixture terminal stub memeriksa keputusan BUY/SELL
searah, ML WAIT dan arah berlawanan, fallback berlabel saat input AI opsional,
serta penolakan stale, invalid, mismatch dan gate teknikal atau risiko lain.
Fixture juga menguji offset UTC positif/negatif, gap bar, quote stale dan
expiry sebelum submit. Regresi jurnal mencakup restart, ownership dan retcode.

Compile EA di MetaEditor menghasilkan **0 errors, 0 warnings** dan EX5 baru
(`COMPILE_VERIFIED`, run `9fa413d21e644525a165876c4407687c`).
Fixture `AurumBridgeNative.mq5` menghasilkan `AU022_NATIVE_PASS` pada chart
sintetis AURUMTEST di terminal portable. Fixture memakai payload CSV sintetis
untuk BUY, SELL, WAIT, disagree, expiry, dan pemeriksaan konversi M15 ke UTC.
Terminal tidak memakai login broker dan pengiriman order dinonaktifkan.

Panel EA interaktif, Strategy Tester dan broker demo **NOT RUN**. Uji native
menjalankan script fixture offline. Pemetaan waktu pada feed broker nyata
dan pengiriman order demo masih memerlukan sesi broker pengujian terpisah.

## AU-023 — backtest Python offline

[PR #55](https://github.com/akbar875/TradingGold/pull/55) menambahkan simulator
M15 berbasis replay, jurnal trade dan penolakan, equity curve, serta prediksi OOS
per bar untuk validasi silang. Runner CI `python scripts/test_offline.py`
lulus di Windows dengan Python 3.12.14 dan extra ML.

| Pemeriksaan | Hasil |
|---|---|
| Pytest | **PASS**, 344 tes termasuk verifikasi hash keenam berkas baseline |
| Ruff lint dan format, mypy strict, doctor offline | **PASS** |
| Coverage safety minimal 90% | **PASS**, config 98%, CLI 91%, data quality 99%, MT5 client 99% |
| MetaEditor dan Strategy Tester | **NOT RUN**, perubahan AU-023 ada pada jalur riset Python |
| Backtest memakai histori broker dan forward demo | **NOT RUN**, pengujian ini memakai fixture sintetis |

Fixture memeriksa BUY/SELL, spread dari bar tertutup sebelumnya, slippage, komisi,
swap per lot, stop-first pada bar ambigu, gap stop, dan rekonsiliasi net P/L,
drawdown, profit factor, serta expectancy R. Jalur negatif mencakup sinyal
terlambat, data gap, replay tidak lengkap, mismatch OOS, guard news dan AI, serta
penolakan stop, volume, leverage, margin, dan budget risiko. Tes ekspor OOS
mengubah candle masa depan dan memeriksa keputusan sebelumnya tetap identik.

## AU-024 — ekspor dan replay prediksi OOS

Implementasi dan review penerimaan ada di [PR #56](https://github.com/akbar875/TradingGold/pull/56).

Suite offline Windows **PASS**, 347 tes, Ruff, mypy, doctor offline, dan ambang
coverage safety. Tes mencakup ekspor deterministik, prediksi sebelum label
masa depan tersedia, invariansi prediksi saat histori setelah keputusan berubah,
dan penolakan probabilitas, aksi, timestamp, serta status baris invalid tanpa
mengganti file output sebelumnya.

Compile EA **PASS**, MetaEditor build 6368 menghasilkan **0 errors, 0 warnings**
dan EX5 baru (run `b63464c76bc34eabae84a6d86400530c`). Fixture native
`AurumReplayNative.mq5` pada chart sintetis AURUMTEST menghasilkan
`AU024_NATIVE_PASS`. Fixture memakai CSV dari exporter Python dan meliputi
BUY/SELL/WAIT, tie, offset UTC+1, TTL eksklusif, bar hilang atau invalid, gap
antarbar, simbol salah, checksum salah, dan timestamp duplikat.

Run end-to-end Strategy Tester dan perbandingan dua Journal **NOT RUN**.
Terminal portable berhenti sebelum menjalankan EA dengan pesan
`tester not started because the account is not specified`. Fixture parser native
dijalankan tanpa login broker. Eksekusi demo dan penggunaan data broker
**NOT RUN**. Lihat [prosedur replay](BACKTEST_GUIDE.md#replay-prediksi-oos-di-strategy-tester-au-024).

## AU-025 — benchmark OOS offline

[PR #57](https://github.com/akbar875/TradingGold/pull/57) menambahkan
benchmark berbasis replay AU-023. Fixture sintetis memeriksa trade tiap strategi,
biaya yang mengubah fill, variasi setup, tabel regime/sesi, rolling, dan
distribusi bootstrap yang deterministik. Tes integrasi membangun receipt dengan
`evaluate --include-oos` dan menjalankan benchmark pada seluruh fold serta
final holdout. Tes negatif menolak perubahan input OHLC, rules dan prediksi ML,
hash yang tidak cocok, konteks dari masa depan, variasi setup yang mengubah
prediksi, konfigurasi tidak aman, dan output yang bertabrakan dengan input.

| Pemeriksaan | Hasil |
|---|---|
| `scripts/test_offline.ps1` di Windows, Python 3.12.14 | **PASS**, 358 tes termasuk hash keenam baseline, Ruff lint/format, mypy strict, dan doctor offline |
| Coverage modul safety | **PASS**, config 98%, CLI 92%, data quality 99%, MT5 client 99% |
| Histori broker dan forward demo | **NOT RUN**, hasil AU-025 memakai fixture sintetis |
| MetaEditor dan Strategy Tester | **NOT RUN**, AU-025 mengubah jalur riset Python |

## AU-026 — dashboard monitoring read-only

[PR #65](https://github.com/akbar875/TradingGold/pull/65) menambahkan
publikasi snapshot EA opsional dan dashboard lokal untuk laporan AU-023.

| Pemeriksaan | Hasil |
|---|---|
| Kontrak Python dan Streamlit AppTest | **PASS**, keadaan kosong, laporan CLI valid, dua grafik, masking, sumber tidak tersedia/rusak, TTL, gate news/AI, dan kontrol read-only |
| Compile EA | **PASS**, run `47c4e17984324604ac56cc5e2a025579` menghasilkan log MetaEditor dengan 0 errors, 0 warnings dan EX5 baru |
| Fixture native `AurumDashboardNative.mq5` | **PASS**, terminal portable offline menghasilkan `AU026_NATIVE_PASS`. File kedua menggantikan file pertama, login/server termasking, UTF-8 dan escaping utuh, file Common Files dibersihkan, dan snapshot native diterima validator Python |
| QA visual browser lokal | **PASS**, keadaan offline, tabel strategi, dua kurva dengan sumbu waktu UTC, serta jurnal trade dari laporan sintetis |
| Terminal demo dengan data broker | **NOT RUN**, verifikasi terminal memakai fixture sintetis dan akun broker tidak digunakan |

Suite offline Windows **PASS**, 383 tes, Ruff, mypy, doctor offline, dan ambang
coverage modul safety (config 98%, CLI 92%, data quality 99%, MT5 client 99%).
Percobaan awal mengalami satu timeout subprocess PowerShell pada fixture log
compiler sintetis (`embedded-text`). Kasus itu lulus saat suite diulang.
Ke-25 tes monitoring juga lulus setelah skala UTC eksplisit ditambahkan ke kurva.

Setelah integrasi dengan `main` (commit `dbbb9cb`), keempat job CI Windows/Ubuntu
pada Python 3.11/3.12 lulus. Kompilasi ulang menghasilkan log MetaEditor
dengan 0 errors, 0 warnings dan EX5 baru pada run
`eaa26e7afe1f4cd49d4c3dfa01560cea`.
[CI integrasi AU-026](https://github.com/akbar875/TradingGold/actions/runs/47744097460).

Pada integrasi dengan AU-033, 34 tes terfokus lulus. MetaEditor menghasilkan
EX5 baru dan log 0 errors, 0 warnings (run `ba1f662cd7e544f7bb3903483206289a`).
[CI integrasi AU-026 dan AU-033](https://github.com/akbar875/TradingGold/actions/runs/47745840611).

## AU-027 — jurnal audit lokal

[PR #58](https://github.com/akbar875/TradingGold/pull/58). Pada Windows dengan
Python 3.12.14, 98 tes terfokus lulus, termasuk output invalid, penolakan record
yang memuat login mentah, deduplikasi, dan pencatatan model expired pada bridge.
Lihat [matriks CI PR](https://github.com/akbar875/TradingGold/pull/58/checks).

MetaEditor **PASS** dengan 0 errors, 0 warnings dan EX5 baru
(`COMPILE_VERIFIED`, run `03da0c69dfa641758134f6d0f28f5486`).
`AurumAuditNative.mq5` lulus di terminal portable dengan chart sintetis
AURUMTEST, login 0, jaringan dibatasi ke proxy lokal yang tertutup, dan algo
trading nonaktif. Fixture memeriksa rotasi berdasarkan batas ukuran, pemulihan
setelah ekor parsial, masking dan cooldown per reason code. Python membaca
empat event native (WAIT stale, reject, fill dan konfirmasi stop), melaporkan
satu ekor parsial, dan mencocokkan `prediction_ref` lintas bahasa.

Strategy Tester dan transaksi broker demo **NOT RUN**. Bukti native berasal
dari fixture audit sintetis.

## AU-028 — regresi risiko dan keselamatan EA, 6 Desember 2026

[PR #59](https://github.com/akbar875/TradingGold/pull/59) menguji jalur entry
sintetis berdasarkan fungsi produksi EA. Harness memakai implementasi plan,
sizing, request, reserve, submit dan rekonsiliasi jurnal, dengan adapter
terminal, input pasar dan broker yang disimulasikan.

| Kasus | Bukti |
|---|---|
| Auto OFF dan input valid | Rencana BUY tetap valid, nol `OrderCheck` dan nol submit. Pada kontrol demo sintetis, satu request membawa SL/TP dan timeout masuk rekonsiliasi. |
| Min lot, margin, dan leverage | Budget min lot, margin bebas kurang, kalkulasi margin gagal, leverage mismatch dan ekuitas invalid memblokir submit. `OrderCheck` yang mengembalikan `TRADE_RETCODE_NO_MONEY` juga menghasilkan nol submit. |
| Guard pasar dan AI | Spread lebar, news unknown dan AI stale memblokir submit. Perubahan news, AI, daily loss dan budget setelah reservasi menghasilkan nol submit serta reservasi yang selesai. |
| Akun, restart dan freeze | Real/disconnect, posisi netting asing, perubahan quote, gagal menulis reservasi dan stop/freeze invalid memblokir submit. Timeout dari broker sintetis menahan submit ulang setelah restart. Fixture akun dan posisi terpisah memeriksa latch harian persisten, stop BUY/SELL yang monoton dan freeze saat modifikasi. |

Kontrol negatif mengulang skenario ekuitas menyentuh ambang daily loss setelah
reservasi dengan fungsi `TryDemoEntry` dari `8aec299`. Kode lama memanggil
submit sekali dan mengembalikan `EXECUTION_RECONCILE_PENDING`. Kode AU-028
mengembalikan `DAILY_LOSS_LIMIT` dengan nol submit.

| Pemeriksaan | Hasil |
|---|---|
| Suite offline CI | **PASS** di Windows dan Linux dengan Python 3.11 dan 3.12 untuk commit implementasi `d72048a`. Lihat [matriks CI PR #59](https://github.com/akbar875/TradingGold/pull/59/checks). |
| Compile MetaEditor | **PASS**, 0 errors, 0 warnings, log dan EX5 baru di `reports/mql5/2f66a07064e34002aa146f4083d0fccf/MQL5/Experts/`. |
| Strategy Tester dan broker demo | **NOT RUN** pada AU-028. Fixture memakai broker sintetis. Jalur produksi menolak submit pada Strategy Tester. Verifikasi fill, stop/freeze dan retcode broker dicatat pada pengujian demo terpisah. |

## AU-029 — setup Windows dan verifikasi MT5

[PR #60](https://github.com/akbar875/TradingGold/pull/60), implementasi `fe62f46`,
menyatukan setup PowerShell, panduan suffix dan izin, FAQ, dan verifikasi preset
signal-only di chart. CI Windows menjalankan setup yang sama sebelum suite offline.

| Pemeriksaan | Hasil |
|---|---|
| Setup dari venv bersih di Windows | **PASS** dengan Python 3.12.14 melalui `-Python`. Instalasi extra `dev,ml` selesai. Doctor exit `0` dengan `OFFLINE / BROKER_NOT_CHECKED`, `WAIT` dan `execution_available=false`. |
| Suite offline Windows | **PASS**, 372 tes, Ruff lint/format, mypy, doctor offline, dan coverage safety 91–99%. |
| CI AU-029 | **PASS** untuk Windows dan Linux pada Python 3.11 dan 3.12 di commit `b0a149b`. Lihat [run PR #60](https://github.com/akbar875/TradingGold/actions/runs/47643121208). |
| Kontrak setup dan safety | **PASS**, 108 tes terfokus termasuk interpreter hilang/tidak didukung, simbol invalid/suffix persis, izin MT5 pada fixture, preset non-eksekusi dan hash enam baseline. |
| Tautan panduan | **PASS**, 40 tautan dan anchor lokal pada README v3, panduan MT5, FAQ dan README EA. |
| Compile MetaEditor | **PASS**, runner exit `0` dengan proses MetaEditor exit `1`, log 0 errors dan 0 warnings, serta EX5 baru di `reports/mql5/f7d8fb685996477a92f0413fe9de94d5/MQL5/Experts/`. |
| Chart broker demo dan Strategy Tester | **NOT RUN**. Verifikasi ini memakai build lokal dan fixture offline tanpa sesi broker demo aktif. Pemuatan preset di UI, pembaruan panel dari feed broker, dan rekonsiliasi order demo memerlukan sesi terpisah. |

## AU-030 — checker dan checklist forward demo

Kontrak evidence dan cara reproduksi ada di [checklist forward demo](DEMO_FORWARD_TEST.md).
[PR #61](https://github.com/akbar875/TradingGold/pull/61). Verifikasi 6 Desember
2026 (Asia/Jakarta), Windows dan Python 3.12.14.
Checker dijalankan offline dan hanya membaca bundle lokal. Status checker
menggambarkan konsistensi manifest, log, dan artefak yang diserahkan.

| Pemeriksaan | Status | Perintah dan bukti |
|---|---|---|
| Suite offline Windows | **PASS** | `scripts/test_offline.ps1 -Python <interpreter-3.12.14>` dengan dependensi lingkungan verifikasi AU-029. 391 tes, Ruff, mypy, doctor `SIGNAL_ONLY` dan coverage safety 91–99%. Suite ini berjalan sebelum perubahan log EA terakhir. Verifikasi source akhir ada di tes terfokus dan [checks PR #61](https://github.com/akbar875/TradingGold/pull/61/checks). JUnit dan coverage XML ada di `reports/`. |
| Kontrak checker dan log EA | **PASS** | `python -m pytest -q tests/test_forward_report.py tests/test_mql5_execution.py`, 21 tes. Fixture sintetis mencakup kedua mode, klaim nol order yang bertentangan dengan audit, log kosong/rusak/parsial, bukti di luar scope, artefak bermasalah, dan fill yang salah. Fixture C++ memeriksa log memuat harga request, sisi, dan deviasi dari request. |
| Contoh manifest panduan | **PASS** | `python -m aurum.forward_report reports/au030-doc-example/manifest.json` menghasilkan exit `2` dan `NOT RUN` sesuai contoh. Output lokal di `reports/au030-doc-example/forward-report.json`. |
| Tautan lokal dan hash baseline | **PASS** | 57 tautan dan anchor lokal diperiksa. SHA-256 enam file baseline cocok dengan `docs/BASELINE_HASHES.json`. |
| Compile MetaEditor | **PASS** | Runner dengan `-MetaEditor` dan `-StandardInclude` sesuai [panduan instalasi](INSTALL_WINDOWS_MT5.md#compile-dan-pasang-ea). Log mencatat 0 error, 0 warning dan EX5 baru di `reports/mql5/f6509bc80de940ae916cf30e20681db9/MQL5/Experts/`. |
| Forward demo signal-only dan demo-auto | **NOT RUN** | Sesi observasi dengan akun dan feed broker demo belum dijalankan. Checklist mendefinisikan evidence untuk menyatakan hasil. |
| Strategy Tester dan integrasi broker | **NOT RUN** | Verifikasi AU-030 difokuskan pada pembacaan bukti lokal. |

## AU-031 — publisher issue dan rekonsiliasi seed

Verifikasi 6 Desember 2026 (Asia/Jakarta). Scope perubahan mencakup publisher,
backlog, dan dokumentasi infra. [PR #62](https://github.com/akbar875/TradingGold/pull/62).

| Pemeriksaan | Status | Bukti |
|---|---|---|
| Inventaris GitHub | **PASS** | API GitHub mencatat 33 issue dengan ID dan judul identik dengan seed lokal, tanpa duplikat. PR dikeluarkan dari inventaris issue. |
| Publisher GitHub terautentikasi | **PASS** | Dua run dengan `--publish`, pertama `--provider github`, lalu `--provider auto`. Keduanya melaporkan `RECONCILED`, `created: 0`, `skipped: 33`. |
| Kontrak offline publisher | **PASS** | 32 tes di `tests/test_scaffold.py`. Kasus mencakup kedua provider, dry-run tanpa jaringan, fail-closed untuk seed dan inventaris invalid, penolakan respons create tanpa URL, serta rerun setelah respons pembuatan hilang. |
| Hash baseline | **PASS** | Seluruh enam SHA-256 cocok dengan `docs/BASELINE_HASHES.json`. |
| Suite offline CI | Lihat hasil per runner | [Checks PR #62](https://github.com/akbar875/TradingGold/pull/62/checks) untuk Windows/Linux dengan Python 3.11/3.12. |
| Publikasi GitLab aktual | **NOT RUN** | `origin` menggunakan GitHub. Jalur `glab` diuji dengan mock CLI. |
| Compile MetaEditor dan sesi broker | **NOT RUN** | Scope AU-031 mencakup infrastruktur issue. |

Seed yang sudah terbit dilewati saat rekonsiliasi, termasuk 33 issue GitHub
yang belum memiliki label. Label opsional hanya diterapkan pada issue baru.

## AU-032 — handoff kandidat fondasi

[PR #63](https://github.com/akbar875/TradingGold/pull/63), implementasi
`9d79092`. Verifikasi dilakukan pada Windows dan Python 3.12.14.
Status di bawah berlaku untuk paket sumber `0.3.0rc1` dan properti EA `3.00`.

| Pemeriksaan | Hasil |
| --- | --- |
| Reproduksibilitas dan integritas | **PASS**. Dua build terpisah dari `9d79092` menghasilkan ZIP identik, SHA-256 `160d6047dc664a20712ff0245d8cdab345f05110f2c448f8992c043963e12482`. Verifier lulus dan 157 hash manifest cocok dengan hasil ekstraksi, termasuk enam baseline. CI membangun ulang arsip untuk SHA run, dengan checksum yang berbeda saat commit berubah. |
| Kontrak arsip dan safety | **PASS**, 12 tes terfokus. Mencakup runtime privat yang ditanam sebagai fixture, perubahan working tree dan konversi Git lokal, versi/baseline invalid, file wajib hilang, penolakan overwrite, ZIP rusak, dan preset non-eksekusi. |
| Setup dan suite offline dari ekstraksi | **PASS**, venv bersih melalui `scripts/setup_windows.ps1`. `scripts/test_offline.ps1` menghasilkan JUnit dengan 416 tes, tanpa gagal, error, atau skip, dan laporan coverage di `reports/au032-9d79092/extracted/reports/`. |
| Tautan dokumentasi | **PASS**. Tautan dan anchor lokal diperiksa pada handoff, README, changelog, dan README MT5. |
| Compile dari arsip | **PASS**. MetaEditor build 6368 menghasilkan EX5 baru 218.020 byte dan log 0 errors, 0 warnings dari sumber hasil ekstraksi. Run `4075056a8834428aae4ded83471c89f6` di `reports/au032-9d79092/extracted/reports/mql5/`. |
| Broker demo, Strategy Tester, histori broker | **NOT RUN**. Verifikasi handoff memakai ekstraksi bersih, fixture, dan MetaEditor tanpa menjalankan sesi broker. |

Lihat [runbook kandidat](RELEASE_HANDOFF.md) dan [matriks CI PR #63](https://github.com/akbar875/TradingGold/pull/63/checks).

## AU-033 — safeguards live dan manual review

Tanggal 7 Desember 2026, Windows, fixture C++ dan compiler MetaEditor. Source
dan acceptance tercatat di [PR #64](https://github.com/akbar875/TradingGold/pull/64).

| Skenario | Status | Bukti |
| --- | --- | --- |
| Regresi terfokus | **PASS** | 18 tes melalui `pytest -q tests/test_safety.py tests/test_mql5_execution.py tests/test_risk.py`. Fixture menolak konfigurasi live, memeriksa banner untuk demo/real/contest/tester/unknown/offline, dan memverifikasi nol submit saat kill switch aktif, termasuk pembatalan setelah reservasi dan deduplikasi setelah restart. |
| Compile MetaEditor | **PASS** | Runner menghasilkan log baru berisi 0 errors dan 0 warnings serta EX5 baru 220.382 byte di `reports/mql5/61b0003ea4754235bd371445021ad9ba/MQL5/Experts/`. |
| Chart interaktif, Strategy Tester, dan broker demo | **NOT RUN** | Verifikasi menggunakan fixture offline dan compiler tanpa membuka sesi terminal/broker. |

Pengujian tidak mengirim order real. Konfirmasi live ditolak pada build ini.
Lihat [gate review manual](RISK_MANAGEMENT.md#gate-review-manual) untuk syarat
bukti yang dipertimbangkan pada release mendatang.

## Verifikasi manual yang masih dibutuhkan

- Pasang EA pada chart demo dan verifikasi default signal-only, keputusan panel,
  dan jumlah order baru sesuai [runbook AU-029](INSTALL_WINDOWS_MT5.md#verifikasi-pada-chart-demo).
- Verifikasi retry dan recovery pada sesi eksekusi broker demo terpisah.
- Setelah modul produk tersedia: history/suffix/freshness, parser bridge lintas
  bahasa, news/session DST, lot/margin/stop/freeze, recovery dan ownership.
- Jalankan [checklist demo forward](DEMO_FORWARD_TEST.md) pada akun demo, serta
  backtest OOS dengan sumber data dan biaya terdokumentasi.
- Jalankan monitoring dashboard dengan terminal demo.
