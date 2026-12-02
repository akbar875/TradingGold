# [AU-018] Triple-barrier labels dan ambiguitas intrabar

- Status: DONE (label training terverifikasi offline)
- Priority: P0
- Epic / label: area:ml, priority:P0, type:feature
- Dependencies: AU-017
- Publication: [GitHub #18](https://github.com/akbar875/TradingGold/issues/18)
- PR/commit: [PR #50](https://github.com/akbar875/TradingGold/pull/50),
  implementasi `79e2677`.

## Latar belakang

Label trading disusun tanpa bias keuntungan berlebihan.

## Scope dan deliverable

`aurum.labels.build_training_labels` membentuk target dari candle M15 tertutup
dengan horizon default 8 dan barrier simetris ±1,5 ATR14. Hasil memisahkan
target dari vektor fitur, mencatat alasan `WAIT` atau mask, dan menyertakan
waktu akhir horizon aktual untuk purge AU-019. Lihat
[kontrak label](../ML_METHODOLOGY.md#kontrak-label-au-018).

## Tasks

- [x] Verifikasi dependensi AU-017 dan kontrak input/output.
- [x] Implementasikan label, metadata horizon, dan reason code untuk input invalid.
- [x] Tambahkan tes kontrak, kasus negatif, dan regresi kausalitas.
- [x] Perbarui konfigurasi, metodologi, dan laporan tes.
- [x] Review acceptance dan tautkan PR serta commit.

## Acceptance criteria

- [x] Vektor fitur tetap identik saat candle masa depan dimutasi. Mutasi target
  dibatasi horizon. Candle penentu dengan dua sentuhan menghasilkan `WAIT`.
- [x] Horizon belum lengkap, fitur invalid, dan histori forward invalid memblokir target.
- [x] Suite offline **PASS** dengan 238 tes. MetaEditor dan broker **NOT RUN**
  untuk perubahan labeler offline. Lihat [laporan tes](../TEST_REPORT.md#au-018--label-triple-barrier-2-desember-2026).
- [x] Metodologi mencatat parameter, kebijakan gap, batas target, dan timestamp purge.

## Skenario tes

Sentuhan BUY/SELL, batas inklusif, sentuhan pertama, dual-touch, expiry,
gap harga saat open, horizon yang dikonfigurasi, cutoff candle terbuka,
gap sesi terjadwal, gap tak terjelaskan, data invalid setelah sentuhan awal,
dan mutasi di dalam atau setelah horizon. Purge/embargo dan tes overlap fold
masuk AU-019. Expiry model dan quality gate masuk AU-020.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
