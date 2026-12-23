# Changelog — n8n Log Analyzer

All notable changes and defects discovered & fixed during live verification are documented in this file.

## [1.0.0] - 2026-12-21
### Fixed (2026-12-23)
- PDF report: Windows commands now print in full. `build-pdf.py` had dropped some backslashes and letters.
- Redrew the architecture diagrams so text stays inside its boxes and connector lines no longer cut through them. The deck and PDF report use the corrected versions.

### Verified on Windows 11 (2026-12-23)
- `verify.sh` passed 15/15 against the standalone stack (n8n 3.5.8, Docker Desktop, mock mode): `test-evidence/verify-windows-standalone-2026-12-23-0021.txt`.
- `verify.ps1` was not run on this PC because PowerShell 7 is not installed.

### Added
- Docker Compose stack (`log-postgres`, `log-mock-hub`, `log-grafana`, and optional `--profile standalone` `log-n8n`) bound strictly to `127.0.0.1` (`3001`, `8099`, `5679`) with zero exposed Postgres host port.
- Postgres 16 `loganalyzer` schema (`log_events`, `error_groups`, `incidents`, `incident_outbox`, `file_checkpoints`, `analyzer_config`), atomic batch ingestion/grouping/dedupe/escalation SQL functions, and read-only views for `grafana_ro`.
- Six n8n workflows (`LA - 01` through `LA - 06`) covering webhook ingestion + PII redaction + SHA-256 fingerprinting, AI root-cause summarizer (`mock` / `ollama` / `gemini`) + per-channel outbox routing, incremental `/logs/*.log` scanner, 15 s outbox watchdog, 08:00 PHT daily digest, and demo log storm injector.
- Auto-provisioned 12-panel monochrome Grafana OSS dashboard.
- Full Linux bash scripts and 8 Windows 11 PowerShell 7 scripts (`scripts/windows/*.ps1`).
- Monochrome SVG/PNG diagrams (2400×1350), Playwright demo (`demo.mp4`, `demo.gif`, 5 PNGs), formal WeasyPrint PDF documentation, and secret-scanned release archive.
- Validated 18-slide black-and-white monochrome presentation deck (`docs/n8n-Log-Analyzer-Deck-v1.pptx` + companion `docs/n8n-Log-Analyzer-Deck-v1.pdf`) embedding all 3 architecture diagrams and 2 live UI screenshots.

### Fixed (Defects Caught During Live Verification)
1. **`scripts/lib.sh` `psqlla` argument forwarding:** `sh -c 'psql ...' "$@"` dropped the first flag (`-c`) into `$0`, causing empty query output in `verify.sh`. Fixed by forwarding `"$@"` inside `sh -c '... "$@"' -- "$@"` (`verify.sh` passed 15/15).
2. **PowerShell `PSScriptAnalyzer` findings (3 items):** Replaced non-ASCII em-dash in `verify.ps1`, renamed `New-RandomHex` to `Get-RandomHex` (read-only approved verb), and added `[OutputType([hashtable])]` to `Get-EnvMap` (achieved **0 findings** across all 8 scripts).
3. **Escalation loop in `loganalyzer.record_incident()`:** Escalated error groups updated `incidents` without clearing `error_groups.needs_summary = false`, causing repeated re-claims every 5 s. Fixed to clear `needs_summary = false` on escalation.
4. **Idle webhook HTTP 500 & Postgres `$1` parameter binding:** Empty `[]` returns and empty-string `queryReplacement` caused HTTP 500 / `there is no parameter $1` on idle calls to `/webhook/log-summarize` and `/webhook/log-watchdog`, and `b64_to_jsonb()` ran in `DECLARE` before the noop guard. Fixed using `'__noop__'` sentinel and moving `b64_to_jsonb()` after the guard inside `BEGIN`.
