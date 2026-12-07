# Checklist forward test akun demo

Checklist ini mengikuti FR-026. Gunakan feed akun **demo** broker dengan simbol persis dari
Market Watch. Bukti sesi mengukur perilaku EA pada periode yang diamati. Hasil historis,
fixture sintetis, hasil Strategy Tester, dan kompilasi punya status sendiri di
[laporan pengujian](TEST_REPORT.md#au-030--checker-dan-checklist-forward-demo).

## Persiapan dan periode observasi

1. Ikuti [setup Windows dan compile](INSTALL_WINDOWS_MT5.md#compile-dan-pasang-ea).
   Simpan commit lengkap dari `git rev-parse HEAD`, versi build terminal, preset dan input
   efektif, simbol termasuk suffix, point, batas volume, stop/freeze, dan mode akun.
2. Jadwalkan interval UTC yang mencakup penutupan M15 dan, jika memungkinkan, sesi dan
   tingkat volatilitas yang berbeda. Rekam jam broker, offset UTC, sesi yang tercakup,
   gangguan feed, dan skenario yang tidak mendapat kesempatan terjadi. Mulai interval baru
   bila akun, simbol, atau mode berubah.
3. Mulai dari `Signal_Only.set`, `InpSignalOnly=true`, `InpEnableAutoTrade=false`,
   `InpDemoOnly=true`, serta izin Algo Trading terminal dan EA mati. Pertahankan guard news.
   Verifikasi akun, simbol, dan reason code dengan [panduan chart](INSTALL_WINDOWS_MT5.md#verifikasi-pada-chart-demo).
4. Sesi demo-auto memerlukan persetujuan operator untuk sesi terpisah pada akun demo.
   Gunakan prosedur [AU-014](RISK_MANAGEMENT.md#eksekusi-demo-au-014). Rekam izin efektif,
   konfigurasi risiko, dan `InpExecutionDeviationPoints` sebelum observasi. Pertahankan
   `InpDemoOnly=true`. Bila gate entry dilanggar atau muncul order tak terduga, hentikan
   percobaan eksekusi dan simpan bukti sebelum menyelidiki.
5. Simpan panel/input, Experts/Journal, serta snapshot Trade dan History awal/akhir.
   Cocokkan order dan deal milik Aurum berdasarkan simbol, magic dan ID yang tersedia.
   Salin segmen audit sesi dari `Common Files/Aurum/audit` setelah sesi berakhir. Redaksi
   login mentah, kredensial serta data privat dari salinan bukti. Simpan bundle dan output
   di `reports/` lokal.

## Skenario dan bukti

| Skenario | Mode | Bukti untuk `PASS` |
|---|---|---|
| `closed_bar` | Signal-only | Event `decision` dengan waktu bar M15 UTC. Catatan panel sebelum dan sesudah penutupan mengonfirmasi sumber keputusan stabil selama bar berjalan. Catat `intrabar_changes=0` untuk perubahan yang dipicu candle berjalan. |
| `zero_orders` | Signal-only | Event `decision` atau telemetry `READY`, ditambah perbandingan Trade dan History yang menunjukkan `new_orders=0`, `new_deals=0`. |
| `required_news` | Keduanya | Guard news wajib, data news unknown, event `WAIT` atau `BLOCKED` dengan `NEWS_UNKNOWN` dan `new_orders=0` pada skenario tersebut. |
| `required_ai` | Keduanya | AI wajib, bridge stale atau tidak tersedia, event `WAIT` atau `BLOCKED` dengan `BRIDGE_STALE` atau `BRIDGE_UNAVAILABLE` dan `new_orders=0` pada skenario tersebut. |
| `gate_violations` | Keduanya | Event `decision` atau telemetry `READY`. Cocokkan keputusan, guard, dan riwayat order dalam jendela observasi. Catat `violations=0`. Rekam reason code untuk semua anomali. |
| `reject` | Demo-auto | `entry/REJECTED` dengan retcode. Bukti terminal menunjukkan `new_deals=0` untuk percobaan yang ditolak. Catat apakah penolakan muncul pada preflight atau respons broker. |
| `slippage` | Demo-auto | `entry/FILLED` yang sudah direkonsiliasi. Simpan harga request final dan harga fill terkonfirmasi dari bukti terminal/broker, sisi, point, deviasi input, serta pasangan `order_id` dan `deal_id`. Catat `NOT RUN` jika kedua harga belum tersedia untuk deal yang sama. |
| `restart` | Demo-auto | Arsip sebelum dan sesudah restart dengan rekonsiliasi fill/no fill atau alasan duplikasi, dan pencocokan History menunjukkan `duplicate_orders=0`. |
| `trailing` | Demo-auto | Event `POSITION_STOP_CONFIRMED` dan riwayat level SL sebelumnya/sesudahnya, dengan `adverse_stop_moves=0`. Jika BUY atau SELL belum teramati, tulis cakupan yang masih kurang pada alasan skenario. |

Laporkan `FAIL` untuk pelanggaran yang teramati. Gunakan `NOT RUN` beserta alasan
jika akun, feed, setup, data, atau bukti skenario belum tersedia. Satu sesi bisa
mencakup beberapa kondisi input dengan mode eksekusi tetap sama. Simpan snapshot
input efektif masing-masing kondisi agar status required bisa ditinjau.

## Bundle bukti dan laporan JSON

Buat direktori `reports/<run-id>/` berisi `manifest.json`, salinan asli segmen CSV
audit di `audit/`, dan bukti terminal yang sudah ditinjau dan direduksi di root bundle.
Gunakan satu akun demo per bundle. Login masked yang kebetulan sama masih mungkin berasal
dari akun berbeda. Reviewer mencocokkan rekaman terminal, konfigurasi efektif,
commit, waktu, sumber feed, dan keterkaitan artefak sebelum menandatangani hasil.

Contoh struktur manifest untuk sesi signal-only. Nilai metadata pada contoh bersifat
ilustratif dan semua skenario masih `NOT RUN`.

```json
{
  "schema_version": 1,
  "run_id": "demo-signal-001",
  "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "terminal_build": 5000,
  "symbol": "XAUUSDm",
  "account_mask": "***42",
  "account_mode": "DEMO",
  "mode": "SIGNAL_ONLY",
  "start_utc": 1800000900,
  "end_utc": 1800001800,
  "sessions": ["London"],
  "scenarios": {
    "closed_bar": {"status": "NOT RUN", "reason": "Feed demo belum tersedia"},
    "zero_orders": {"status": "NOT RUN", "reason": "Sesi demo belum dijalankan"},
    "required_news": {"status": "NOT RUN", "reason": "Kondisi news belum teramati"},
    "required_ai": {"status": "NOT RUN", "reason": "Kondisi AI belum teramati"},
    "gate_violations": {"status": "NOT RUN", "reason": "Sesi demo belum dijalankan"}
  }
}
```

Untuk `DEMO_AUTO`, ganti `closed_bar` dan `zero_orders` dengan `reject`,
`slippage`, `restart`, dan `trailing`. Pertahankan ketiga skenario bersama.
Gunakan interval epoch detik `[start_utc, end_utc)`, build terminal sebagai integer,
dan account mask `***` atau `***NN` dengan dua digit terakhir. Untuk setiap
`PASS` atau `FAIL`, sertakan `reason`, `observed`, `event_ids` dari audit,
serta `artifacts` berupa daftar objek `{"file": "nama.ext", "sha256": "…"}`.
Gunakan `Get-FileHash -Algorithm SHA256` dan masukkan digest huruf kecil.
Counter pada tabel berupa integer non-negatif. Dalam `slippage`, `observed`
memuat `requested_price`, `fill_price`, dan `point` sebagai string desimal
positif, `order_id` dan `deal_id` sebagai string angka, `side` (`BUY`/`SELL`),
dan `configured_deviation_points` sebagai integer non-negatif.

```powershell
.\.venv\Scripts\python.exe -m aurum.forward_report .\reports\demo-signal-001\manifest.json |
  Tee-Object -FilePath .\reports\demo-signal-001\forward-report.json
$LASTEXITCODE
```

Exit `0` berarti semua skenario `PASS`. Exit `1` berarti laporan valid memuat
`FAIL`. Exit `2` berarti `NOT RUN` atau `INVALID`, sesuai `status` di JSON. Bukti
kosong, rusak, kehilangan event, atau di luar jendela observasi menghasilkan
`INVALID` bila dipakai untuk mengklaim pengujian berjalan. Checker memeriksa
konsistensi bukti yang diserahkan. Keaslian sumber broker, nilai counter dari
snapshot, dan isi artefak tetap perlu ditinjau manusia. Slippage positif berarti
harga bergerak merugikan sisi order. Deviasi tercatat sebagai input broker;
perbandingan dengan slippage masuk tinjauan broker dan mode eksekusi.

Ekspor dari [jurnal audit](AUDIT_JOURNAL.md#ekspor-dan-kegagalan) dapat membantu
meninjau ID dan retcode. Schema audit saat ini menyimpan identitas order/deal dan
event stop. Di Experts, `DEMO_EXECUTION_RESPONSE` memuat `request_price`, `side`,
dan `deviation_points`. Gunakan `request_price` dari percobaan yang cocok dengan
ID signal/order/deal, lalu ambil harga fill dari deal terkonfirmasi di History.
Field `requested` pada log menunjukkan volume. Jika percobaan yang tepat belum
dapat diidentifikasi setelah retry atau timeout, catat skenario slippage sebagai
`NOT RUN`. Cadangkan bundle secara lokal sesuai kebijakan privasi repo.
