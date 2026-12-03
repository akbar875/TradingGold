# [AU-021] Atomic file bridge Python-MQL5 dengan schema ketat

- Status: DONE
- Priority: P0
- Epic / label: area:infra, priority:P0, type:feature
- Dependencies: AU-020
- Publication: [GitHub #21](https://github.com/akbar875/TradingGold/issues/21)
- PR/commit: [PR #53](https://github.com/akbar875/TradingGold/pull/53) dan [laporan pengujian](../TEST_REPORT.md#au-021--bridge-sinyal).

## Latar belakang

EA membaca sinyal AI yang cocok akun/simbol/candle.

## Scope dan deliverable

Fields schema, temp file replace, TTL, checksum/length, parse MQL5, fail closed.

File/modul terkait: pyproject.toml, config/, scripts/, .github/, docs/. Nama modul yang belum tersedia adalah target
implementasi, bukan klaim source sudah lengkap.

## Tasks

- [x] Verifikasi dependensi issue dan kontrak input/output.
- [x] Implementasikan scope di atas dengan reason code dan fail-closed path.
- [x] Tambahkan kasus positif, negatif, dan regression yang relevan.
- [x] Perbarui dokumentasi, konfigurasi, serta bukti di docs/TEST_REPORT.md.
- [x] Review acceptance dan tautkan PR/commit sebelum menandai DONE.

## Acceptance criteria

- [x] Payload stale, salah akun, parsial, korup, dan versi asing ditolak.
- [x] Input invalid menghasilkan reason code, hasil reader kosong, dan publikasi gagal.
- [x] Uji offline, fixture native sintetis, dan compile MetaEditor PASS. Validasi broker demo NOT RUN.
- [x] Dokumentasi menyebut perilaku aktual dan keterbatasan, tanpa klaim profit.

## Skenario tes

Offline import/config, input invalid, error exit, rerun idempotent; pytest dan lint.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus Python dan C++ stub memakai byte wire yang sama. Fixture
`tests/fixtures/AurumBridgeNative.mq5` memeriksa payload golden dan kasus
penolakan pada parser MetaTrader. Lihat [kontrak](../SIGNAL_SCHEMA.md) dan
[laporan](../TEST_REPORT.md#au-021--bridge-sinyal).

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
