# [AU-031] Issue templates, backlog dan publisher idempotent

- Status: DONE (publisher dan verifikasi seed GitHub)
- Priority: P0
- Epic / label: area:infra, priority:P0, type:feature
- Dependencies: AU-002
- Publication: [GitHub #31](https://github.com/akbar875/TradingGold/issues/31)
- PR: [#62](https://github.com/akbar875/TradingGold/pull/62)

## Latar belakang

Seluruh pekerjaan terdokumentasi sebagai issue yang siap publish.

## Scope dan deliverable

33 seed Markdown, indeks backlog, formulir GitHub untuk bug dan fitur, dan
publisher dengan deteksi `gh`/`glab`, dry-run, serta deduplikasi berdasarkan ID AU.

Deteksi mendukung github.com dan gitlab.com dari `origin`. Publish memakai
body Markdown dan inventaris issue terbuka maupun tertutup. Rekonsiliasi
dilakukan berurutan dengan satu publisher per repo. GitHub menyediakan jalur
terpisah untuk menyelesaikan issue milik akun sendiri setelah PR terkait merged.

File terkait: [publisher](../../scripts/publish_issues.py),
[template GitHub](../../.github/ISSUE_TEMPLATE), [backlog](../ISSUES_BACKLOG.md),
dan [panduan penggunaan](../../README.md).

## Tasks

- [x] Verifikasi AU-002 dan kontrak input/output.
- [x] Deteksi provider, validasi seluruh seed sebelum autentikasi, dan laporkan hasil publikasi.
- [x] Uji input invalid, inventaris remote bermasalah, dan rerun setelah publikasi terputus.
- [x] Perbarui panduan dan [laporan tes](../TEST_REPORT.md#au-031--publisher-issue-dan-rekonsiliasi-seed).
- [x] Tinjau acceptance dan tautkan [PR #62](https://github.com/akbar875/TradingGold/pull/62).

## Acceptance criteria

- [x] Seluruh 33 issue ada secara lokal dan di GitHub. Judul cocok dan tidak ada ID ganda.
- [x] Seed kosong, hilang, ganda, atau di luar manifest menghentikan publikasi.
- [x] Dua run publisher terautentikasi di GitHub masing-masing melaporkan 0 dibuat dan 33 dilewati.
- [x] Tes mock membuktikan jalur GitLab dan pemulihan setelah respons pembuatan hilang.
  Publikasi aktual di GitLab **NOT RUN** karena `origin` proyek ini menggunakan GitHub.
- [x] README menjelaskan cakupan provider, label, rerun, serta keterbatasan publikasi paralel.

## Skenario tes

`python -m pytest -q tests/test_scaffold.py` untuk kontrak publisher dan
`scripts/test_offline.ps1` untuk regresi fondasi. Verifikasi remote memakai
`scripts/publish_issues.py --publish --provider auto` setelah review dan autentikasi.

## Definition of done

Kontrak publisher terverifikasi, bukti dicatat, dan issue ditutup melalui
publisher setelah PR terkait merged ke `main`.
