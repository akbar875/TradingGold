# [AU-011] Trading plan entry, stop loss dan take profit

- Status: DONE (fondasi terverifikasi offline, MetaEditor dan terminal NOT RUN)
- Priority: P0
- Epic / label: area:risk, priority:P0, type:feature
- Dependencies: AU-010
- Publication: [GitHub #11](https://github.com/akbar875/TradingGold/issues/11)
- PR/commit: [PR #43](https://github.com/akbar875/TradingGold/pull/43), implementasi `f19963b`.

## Latar belakang

Rencana trade valid menurut broker dan struktur pasar.

## Scope dan deliverable

`TradePlan.mqh` memakai kandidat AU-010, snapshot dan history closed-bar,
quote Bid/Ask, serta properti simbol. Plan indikatif menampilkan zona entry
MARKET, expiry, SL struktur + ATR, TP tunggal, spread, asumsi biaya, dan R:R.
Panel menunjukkan kode penolakan. Journal menyertakan hasil saat event
kandidat pertama diklaim pada bar. Keputusan entry tetap WAIT.

## Tasks

- [x] Verifikasi dependensi issue dan kontrak input/output.
- [x] Implementasikan plan indikatif dengan reason code dan fail-closed path.
- [x] Verifikasi BUY/SELL, batas harga, input invalid, dan pengosongan plan lama.
- [x] Perbarui preset, aturan strategi, dan laporan verifikasi.
- [x] Tinjau acceptance dan catat referensi implementasi.

## Acceptance criteria

- [x] SL harus di sisi entry dan quote proteksi yang benar. Jarak akhir di luar
  batas ATR atau broker, dan R:R terlalu kecil, menghasilkan WAIT.
- [x] Input invalid mengosongkan plan dan mencegah hasil valid. EA tetap
  signal-only dan gate news/AI tetap memblokir entry jika diwajibkan.
- [x] Suite offline **PASS**. MetaEditor dan terminal **NOT RUN** karena tool
  tidak tersedia. Lihat [laporan tes](../TEST_REPORT.md#au-011--rencana-entry-sl-dan-tp-30-november-2026).
- [x] [Aturan strategi](../STRATEGY_RULES.md#rencana-entry-sl-dan-tp-au-011)
  mendokumentasikan harga, TTL, pembulatan, pivot, asumsi biaya, dan batas fase.

## Skenario tes

Fixture evaluator MQL5 mencakup BUY pullback, SELL breakout, point berbeda
dari tick size, stop level inklusif dan freeze level eksklusif, jarak ATR
setelah pembulatan, pivot kausal, biaya, R:R di batas pivot, quote kedaluwarsa,
harga keluar zona, dan history/candidate invalid. Sizing dan margin mengikuti
AU-012, revalidasi order AU-014, serta SL monotonic dan partial TP AU-015.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
