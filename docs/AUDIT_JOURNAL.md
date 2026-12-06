# Jurnal audit lokal

EA dan proses `aurum run --once` menulis event ke folder terminal
`Common Files/Aurum/audit/`. EA tetap mengikuti preset signal-only dan gate
eksekusi demo yang sudah ada. Proses Python membaca data dan menulis file lokal.

## Keputusan, eksekusi, dan kondisi sistem

| Event | Bukti yang dicatat |
|---|---|
| `decision` | BUY, SELL, atau WAIT; alasan terurut, candle M15 UTC jika offset tervalidasi, status AI dan versi model yang dikonfigurasi. WAIT tanpa kandidat tetap memiliki ID keputusan. |
| `bridge` | Outcome publikasi Python setelah konteks terminal tervalidasi, termasuk model expired atau candle stale. `PUBLISHED` mengacu pada publikasi file. |
| `entry` | Reservasi, penolakan preflight/broker, rekonsiliasi pending, dan hasil yang sudah dibuktikan. `FILLED` berasal dari rekonsiliasi order/deal EA. |
| `position` | Respons dan konfirmasi stop untuk posisi milik EA. SL yang diminta tersedia pada respons dan SL teramati tersedia pada konfirmasi. Partial close yang terkonfirmasi juga tercatat. |
| `telemetry` | Status koneksi per menit atau saat berubah, dari timer EA. |
| `alert` | Peringatan kritis lokal pada terminal dan jurnal audit. Cooldown per terminal, scope akun/simbol, dan reason code diatur oleh `InpAuditAlertCooldownSeconds` (default 300, rentang 1–86400). |

Setiap baris memiliki schema versi 1, UTC epoch detik, level, komponen,
event type, reason code, hasil, serta versi kontrak konfigurasi. Versi
kontrak tidak merekam nilai setiap input chart. Gunakan `event_id` untuk
deduplikasi, `signal_id` untuk menyambungkan keputusan ke order/posisi,
`correlation_id` untuk tahap dari keputusan atau operasi yang sama, dan
`prediction_ref` untuk menyambungkan bridge dengan evaluasi EA saat candle
UTC dan versi model tersedia. Account ditulis sebagai `***` atau `***NN`.
Identifier posisi, order, dan deal tersedia untuk rekonsiliasi dan tetap
perlu diperlakukan sebagai data trading lokal. Jurnal menyimpan field audit
terpilih tanpa payload bridge, kredensial, server, atau komentar broker.

## Ekspor dan kegagalan

```powershell
.\.venv\Scripts\python.exe -m aurum.journal `
  --directory "$env:APPDATA\MetaQuotes\Terminal\Common\Files\Aurum\audit" `
  --output reports/audit.jsonl
```

Gunakan ekstensi `.csv` untuk CSV berheader. Opsi `--event`, `--level`,
`--signal-id`, `--correlation-id`, `--prediction-ref`, dan `--since-utc`
memfilter ekspor. Hanya segmen audit dengan nama yang dikenali yang dibaca.
Segmen EA berotasi per hari UTC dan saat akan melebihi 1 MiB, dengan stream
terpisah untuk setiap chart. File hasil bridge dipisahkan per hari dan
outcome logis. Arsip bisa dipindahkan sesuai kebutuhan operator.

Export memvalidasi seluruh baris lengkap sebelum mengganti output. Record
invalid atau ID duplikat dengan isi berbeda membuat ekspor exit 1. Potongan
baris di akhir segmen dilaporkan sebagai `incomplete_tails`. EA memulai
segmen baru untuk melanjutkan setelah ekor tersebut. Kegagalan tulis
memunculkan `AUDIT_WRITE_FAILED`; jurnal audit merupakan rekaman observasi,
sementara state eksekusi dan rekonsiliasi persisten tetap menjadi sumber
bukti broker. Peristiwa yang gagal ditulis dapat hilang dari ekspor.

Ekspor ini adalah jurnal event untuk fondasi AU-027. Ringkasan P/L terealisasi,
komisi, swap, dan laporan UI riwayat transaksi lengkap memerlukan konsumsi
history deal lanjutan. Audit EA berjalan di terminal chart, dan replay OOS
tetap menggunakan output Strategy Tester yang khusus untuk replay.
