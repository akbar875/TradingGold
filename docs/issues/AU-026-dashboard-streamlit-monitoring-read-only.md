# [AU-026] Dashboard Streamlit monitoring read-only

- Status: IN_PROGRESS (implementasi dan verifikasi lokal)
- Priority: P1
- Epic / label: area:dashboard, priority:P1, type:feature
- Dependencies: AU-022, AU-023
- Publication: [GitHub #26](https://github.com/akbar875/TradingGold/issues/26)
- PR/commit: [commit integrasi](https://github.com/akbar875/TradingGold/commit/dbbb9cb) dan [laporan pengujian](../TEST_REPORT.md#au-026--dashboard-monitoring-read-only).

## Latar belakang

Pengguna dapat membaca sinyal/risk/status dengan jelas.

## Scope dan deliverable

Kartu keputusan final EA, reason codes, gate keselamatan, konfigurasi Python,
metrik backtest, jurnal trade simulasi, kurva ekuitas dan drawdown. Snapshot
opsional EA memakai file Common Files dengan identitas akun termasking.
Lihat [panduan dashboard](../DASHBOARD_GUIDE.md) dan
[jurnal operasional AU-027](../AUDIT_JOURNAL.md).

## Tasks

- [x] Verifikasi dependensi issue dan kontrak input/output.
- [x] Implementasikan scope di atas dengan reason code dan fail-closed path.
- [x] Tambahkan kasus positif, negatif, dan regresi yang relevan.
- [x] Perbarui dokumentasi, konfigurasi, serta bukti pengujian.
- [x] Review acceptance dan tautkan commit integrasi.

## Acceptance criteria

- [x] Kondisi kosong/offline tampil tanpa harga live buatan dan tanpa kontrol order.
- [x] Input invalid menampilkan status fail-closed tanpa rencana atau metrik palsu.
- [x] Suite offline, AppTest, compile MetaEditor, fixture native, dan QA visual
      browser memverifikasi kontrak. QA broker demo dicatat sebagai NOT RUN.
- [x] Dokumentasi menyebut perilaku aktual dan keterbatasan.

## Skenario tes

AppTest memeriksa kondisi file hilang, laporan CLI valid, input korup, sinyal
stale, dan kontrol read-only. Fixture offline memeriksa schema, masking, gate
news/AI, expiry, simbol, serta rekonsiliasi laporan. Fixture native menulis,
mengganti, dan menghapus snapshot sintetis di MT5 tanpa akun trading.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
