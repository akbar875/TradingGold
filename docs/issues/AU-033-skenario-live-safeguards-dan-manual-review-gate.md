# [AU-033] Skenario live safeguards dan manual review gate

- Status: DONE (safeguards fase A, sesi terminal/broker NOT RUN)
- Priority: P1
- Epic / label: area:risk, priority:P1, type:feature
- Dependencies: AU-014
- Publication: [GitHub #33](https://github.com/akbar875/TradingGold/issues/33)
- PR/commit: [PR #64](https://github.com/akbar875/TradingGold/pull/64), implementasi `4b5899f`.

## Latar belakang

Akun real tidak aktif tanpa tindakan eksplisit.

## Scope dan deliverable

Konfirmasi live disediakan sebagai field yang harus kosong. EA memblokir
akun selain demo pada eksekusi dan menampilkan tipe akun serta status order
di chart. Gate review manual menetapkan bukti dan keputusan pemilik untuk
perubahan kebijakan pada release mendatang.
Lihat [kontrak safeguards](../RISK_MANAGEMENT.md#safeguards-live-dan-manual-review-au-033).

## Tasks

- [x] Verifikasi fondasi demo-only AU-014 dan kontrak input/output.
- [x] Terapkan `EXECUTION_LIVE_DISABLED` pada konfigurasi live dan
  `EXECUTION_DEMO_REQUIRED` pada demo-auto di akun yang tidak memenuhi syarat.
- [x] Uji mode, banner, kill switch sebelum preflight dan sesudah reservasi,
  serta deduplikasi setelah restart.
- [x] Perbarui preset, panduan, dan [bukti tes](../TEST_REPORT.md#au-033--safeguards-live-dan-manual-review).
- [x] Catat acceptance serta referensi PR dan commit.

## Acceptance criteria

- [x] Live terkunci OFF dan rangkaian tes offline menggunakan terminal sintetis.
- [x] Konfigurasi live ditolak saat inisialisasi dan demo-auto pada akun selain
  demo ditolak sebelum evaluasi sinyal.
- [x] Regresi terfokus dan MetaEditor PASS. Observasi chart, Strategy Tester,
  serta sesi broker NOT RUN.
- [x] Panduan menjelaskan status chart, kill switch, dan batas review fase A.

## Skenario tes

Uji default, konfirmasi nonkosong, demo-only OFF, akun real/contest, akun
tidak diketahui, terminal offline, izin trading mati, label tester, dan kill
switch sebelum serta sesudah reservasi. Jalankan regresi min lot over budget,
margin gagal, leverage mismatch, news unknown, restart, dan SL monotonic.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
