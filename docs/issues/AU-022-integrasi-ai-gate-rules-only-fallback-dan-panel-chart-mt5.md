# [AU-022] Integrasi AI gate, rules-only fallback dan panel chart MT5

- Status: DONE
- Priority: P0
- Epic / label: area:mql5, priority:P0, type:feature
- Dependencies: AU-010, AU-021
- Publication: [GitHub #22](https://github.com/akbar875/TradingGold/issues/22)
- PR/commit: [PR #54](https://github.com/akbar875/TradingGold/pull/54) dan [laporan pengujian](../TEST_REPORT.md#au-022--keputusan-ai-dan-panel-chart).

## Latar belakang

User melihat keputusan final dan semua alasan.

## Scope dan deliverable

EA memakai kandidat AU-010 dan payload AU-021 pada candle M15 tertutup.
Panel menampilkan BUY, SELL atau WAIT, sumber keputusan, alasan, dan rencana
indikatif. Prediksi valid dapat menyetujui kandidat teknikal searah atau
memblokirnya. Bila AI opsional dan bridge tidak layak, fallback berlabel
`RULES_ONLY` tetap memerlukan seluruh gate teknikal, pasar, rencana dan risiko.
Jalur demo membaca ulang AI tepat sebelum pengiriman dan menyelesaikan reservasi
bila status berubah. Lihat [kontrak bridge dan input EA](../SIGNAL_SCHEMA.md).

## Tasks

- [x] Verifikasi dependensi issue dan kontrak input/output.
- [x] Implementasikan scope dengan reason code dan fail-closed path.
- [x] Tambahkan kasus positif, negatif, dan regresi.
- [x] Perbarui dokumentasi, konfigurasi, dan bukti pengujian.
- [x] Review acceptance dan tautkan PR.

## Acceptance criteria

- [x] Keputusan arah memerlukan semua gate. AI wajib dan prediksi stale menghasilkan WAIT.
- [x] Payload invalid tidak mengotorisasi entry melalui AI. Fallback opsional tampil berlabel dan tunduk pada gate teknikal serta risiko.
- [x] Tes offline, fixture native sintetis, dan compile MetaEditor PASS. Verifikasi broker demo dan panel interaktif dicatat sebagai NOT RUN.
- [x] Dokumentasi menyebut perilaku aktual dan keterbatasan.

## Skenario tes

Kompilasi MetaEditor dan fixture native menguji keputusan BUY/SELL/WAIT dari
payload sintetis serta expiry. Fixture offline juga menguji fallback, penolakan
gate, pemetaan offset, revalidasi sebelum submit, dan regresi jurnal eksekusi,
restart, ownership serta retcode dengan terminal stub.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
