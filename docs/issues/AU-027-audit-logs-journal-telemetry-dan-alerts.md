# [AU-027] Audit logs, journal, telemetry dan alerts

- Status: DONE (offline dan fixture native)
- Priority: P1
- Epic / label: area:infra, priority:P1, type:feature
- Dependencies: AU-022
- Publication: [GitHub #27](https://github.com/akbar875/TradingGold/issues/27)
- PR/commit: [PR #58](https://github.com/akbar875/TradingGold/pull/58), implementasi `2320382`.
- Bukti: [kontrak jurnal](../AUDIT_JOURNAL.md) dan [laporan tes](../TEST_REPORT.md#au-027--jurnal-audit-lokal).

## Latar belakang

Setiap keputusan bisa ditelusuri.

## Scope dan deliverable

EA dan bridge Python menerbitkan jurnal lokal termasking dengan ID korelasi.
EA merotasi segmen per hari UTC dan batas ukuran, mencatat heartbeat, dan
menerapkan cooldown alert kritis. CLI `aurum.journal` memvalidasi dan mengekspor
CSV atau JSONL. Panduan jurnal menjelaskan cakupan transaksi dan kegagalan tulis.

## Tasks

- [x] Verifikasi dependensi AU-022 dan kontrak input/output.
- [x] Implementasikan jurnal terstruktur, korelasi, rotasi, masking dan cooldown.
- [x] Uji kasus positif, negatif, dan regresi dengan data sintetis.
- [x] Dokumentasikan konfigurasi dan bukti pengujian.
- [x] Review acceptance dan tautkan PR serta implementasi.

## Acceptance criteria

- [x] Entry, WAIT, reject, perubahan stop, dan model stale dicatat dengan ID.
- [x] Input invalid ditolak. Jalur audit dan ekspor tidak dapat mengirim order.
- [x] Tes terfokus, compile dan fixture native PASS. Strategy Tester dan broker
      demo **NOT RUN**, karena verifikasi ini memakai fixture sintetis offline.
- [x] Kontrak mencakup perilaku aktual dan keterbatasan jurnal.

## Skenario tes

Offline import/config, input invalid, error exit, rerun idempotent; pytest dan lint.

Offline: `python -m pytest -q`; lint: `python -m ruff check python tests scripts dashboard`.
Kompilasi terminal jika relevan: `./scripts/compile_mql5.ps1 -MetaEditor <path>`.
Kasus tambahan harus mengikuti scope dan AC spesifik di atas; tes umum saja tidak
cukup untuk menutup issue.

## Definition of done

Source/contract nyata, AC terverifikasi, negative-case tests dan dokumentasi
diperbarui, bukti tes disimpan, lalu status dan referensi PR/commit diperbarui.
Status seed bukan bukti bahwa implementasi produk telah selesai.
