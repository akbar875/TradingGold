# [AU-030] Laporan pengujian dan checklist demo forward test

- Status: DONE (checker dan checklist; forward demo NOT RUN)
- Priority: P1
- Epic / label: area:docs, priority:P1, type:feature
- Dependencies: AU-028, AU-029
- Publication: [GitHub #30](https://github.com/akbar875/TradingGold/issues/30)
- PR/commit: [PR #61](https://github.com/akbar875/TradingGold/pull/61), checker awal `edbff16`.

## Latar belakang

Klaim selesai dibedakan dari tes nyata.

## Scope dan deliverable

Checker `python -m aurum.forward_report` membaca manifest, segmen jurnal audit,
dan digest artefak sesi. Checklist merekam lingkungan, skenario, dan evidence
paths. Laporan JSON lokal memakai status `PASS`, `FAIL`, `NOT RUN`, atau
`INVALID` jika input tidak layak dipakai sebagai bukti.

Lihat [checklist demo forward](../DEMO_FORWARD_TEST.md) dan
[laporan pengujian](../TEST_REPORT.md#au-030--checker-dan-checklist-forward-demo).

## Tasks

- [x] Verifikasi dependensi AU-028 dan AU-029 serta kontrak input/output.
- [x] Implementasikan checker dengan reason code yang menolak bukti invalid.
- [x] Tambahkan kasus positif, negatif, dan regression yang relevan.
- [x] Perbarui dokumentasi dan bukti di `docs/TEST_REPORT.md`.
- [x] Review acceptance dan tautkan PR/commit.

## Acceptance criteria

- [x] Status broker tercatat `NOT RUN` dengan alasan dan perintah reproduksi tersedia.
- [x] Input invalid menghasilkan exit `2` dan reason code, diverifikasi pada tes checker.
- [x] Tes yang relevan lulus dan status `NOT RUN` dilaporkan beserta alasannya.
- [x] Checklist mendokumentasikan sumber, cakupan, dan keterbatasan bukti.

## Skenario tes

Ikuti perintah dari venv bersih; cek tautan, status NOT RUN dan default non-eksekusi.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal mengikuti [panduan StandardInclude](../INSTALL_WINDOWS_MT5.md#compile-dan-pasang-ea).
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
