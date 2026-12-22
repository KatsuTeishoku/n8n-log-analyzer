# Deck Brief Data — Project 9: n8n Log Analyzer (v1.0.0)

Every number below is directly sourced from live verification artifacts in `test-evidence/`.

## Identity & Metadata
- **Project:** Project 9 — n8n Log Analyzer
- **Version:** 1.0.0 (2026-12-21, Asia/Manila / PHT)
- **Author:** Jhaycee Anthony P. Acain
- **Repo Path:** `/workspace/n8n-log-analyzer`
- **Release Zip:** `/workspace/n8n-log-analyzer.zip`
- **License:** MIT (100% Free & Open Source)
- **n8n Verified Against:** Project 1 self-hosted n8n `3.6.8` (`https://localhost:8443`) + optional standalone `--profile standalone` (`http://127.0.0.1:5679`)

## Verified Headline Metrics (Exact Sources)
- **Capture & Parse Rate:** `240 / 240 (100.0%)` — `test-evidence/load-test-results.json` (`load_test.lines_captured`, `load_test.capture_rate_pct`)
- **Format Breakdown:** `nginx: 120, json_app: 57, stacktrace: 30, caddy: 15, syslog: 15, unknown (malformed): 3` — `test-evidence/load-test-results.json` (`load_test.format_breakdown`)
- **Ingestion Throughput:** `470.2 lines/sec` (`0.510 s` for 240 lines in 12 batches of 20) — `test-evidence/load-test-results.json` (`load_test.throughput_lines_per_sec`, `load_test.total_ingest_sec`)
- **Batch HTTP Latency:** `p50 = 39.6 ms`, `p95 = 45.03 ms`, `max = 45.03 ms` — `test-evidence/load-test-results.json` (`load_test.batch_http_latency_ms`)
- **Postgres DB Write Latency:** `p50 = 3.09 ms`, `p95 = 4.4 ms` — `test-evidence/load-test-results.json` (`load_test.db_write_latency_ms`)
- **Noise / Grouping Reduction:** `150 raw error lines -> 6 unique fingerprints -> 6 incidents opened (96.0% noise reduction; 138 duplicates suppressed; 6 escalated)` — `test-evidence/load-test-results.json` (`grouping`)
- **AI Summarizer (`LLM_MODE=mock`):** `6/6 valid JSON (100.0%)`, `p50 = 8 ms`, `p95 = 9 ms`, `avg = 8.33 ms` — `test-evidence/load-test-results.json` (`ai_summarizer`)
- **PII / Secret Redaction:** `45 redacted events`, `0 DB leaks`, `0 inbox leaks` — `test-evidence/load-test-results.json` (`pii_redaction`)
- **Outage Recovery (HTTP 503 on Slack & Telegram):** During 503: `github=delivered, slack=pending, telegram=pending`; After 15 s watchdog: `github=delivered, slack=delivered, telegram=delivered`; `duplicate_sends = 0` — `test-evidence/load-test-results.json` (`outage_recovery`)
- **File Scanner Checkpointing:** Run 1 = `11 lines`, Run 2 = `0 lines` (0 duplicates) — `test-evidence/load-test-results.json` (`file_scanner`)
- **Container RAM (`docker stats`):**
  - `log-postgres`: `40.77 MiB / 512 MiB` (CPU 0.11%)
  - `log-mock-hub`: `17.1 MiB / 128 MiB` (CPU 0.01%)
  - `log-grafana`: `122 MiB / 384 MiB` (CPU 0.37%)
  - Project 9 subtotal: `~179.9 MiB`
  - Shared `n8n` (Project 1): `428.6 MiB` (CPU 0.54%)
  - Source: `test-evidence/load-test-results.json` (`container_stats`)
- **Verification & Security Suites:**
  - `scripts/verify.sh`: `15/15 PASS` (`test-evidence/verify-sh.txt`)
  - `scripts/windows/verify.ps1` (under `pwsh 7.5.0`): `11/11 PASS` (`test-evidence/verify-ps1.txt`)
  - `PSScriptAnalyzer 1.25.0`: `0 findings` across all 8 `scripts/windows/*.ps1` (`test-evidence/psscriptanalyzer.txt`)
  - `scripts/security-checklist.py`: `12/12 PASS` (`test-evidence/security-checklist.txt`)
  - `scripts/scan-secrets.py` (repo): `0 hits` (`test-evidence/secret-scan-repo.txt`)
  - `scripts/scan-secrets.py` (zip): `0 hits` (`test-evidence/secret-scan-zip.txt`)

## Defects Discovered & Fixed During Testing (4)
1. `scripts/lib.sh`: `psqlla` dropped `-c` into `sh -c` `$0` -> fixed arg forwarding (`-- "$@"`).
2. `scripts/windows/*.ps1`: 3 `PSScriptAnalyzer` style warnings (non-ASCII em-dash, `New-RandomHex` verb, missing `OutputType`) -> fixed to 0 findings.
3. `db/init/01-schema.sql`: `record_incident()` did not clear `error_groups.needs_summary` on escalation -> fixed so escalated groups aren't re-claimed every 5 s.
4. `db/init/03-n8n-helpers.sql` + `workflows/02` & `04`: Idle webhook calls returned empty `[]` / empty `queryReplacement` (`there is no parameter $1`), and `b64_to_jsonb` ran in `DECLARE` -> fixed with `'__noop__'` sentinel and moving decode inside `BEGIN`.

## What Was NOT Verified Live (Honest Limitations)
- Physical Windows 11 host with Docker Desktop (PowerShell scripts were verified live under `pwsh 7.5.0` on Linux Docker Engine + `PSScriptAnalyzer`).
- Live `LLM_MODE=ollama` and `LLM_MODE=gemini` calls (no Ollama daemon or Gemini API key installed on this box; verified end-to-end with `LLM_MODE=mock`, while Ollama/Gemini HTTP code paths and JSON validation/fallback are implemented and ready).
- Live external GitHub Issues, Slack, and Telegram cloud APIs (verified against local `log-mock-hub` including HTTP 503 fault injection and zero-duplicate outbox recovery).
- High-scale multi-host log shipping (>5,000 lines/sec), which would benefit from a dedicated collector (Fluent Bit / Vector) batching into `LA - 01`.

## Exact Diagram & Screenshot Paths (for Slide Deck)
- `docs/diagrams/n8n-log-analyzer-workflow.png` (2400×1350 monochrome)
- `docs/diagrams/system-architecture.png` (2400×1350 monochrome)
- `docs/diagrams/windows11-architecture.png` (2400×1350 monochrome)
- `demo/01-log-ingestion.png`
- `demo/02-workflow-diagram.png`
- `demo/03-incident-inbox-ai-summary.png`
- `demo/04-grafana-dashboard.png`
- `demo/05-error-groups-incidents.png`
- `demo/demo.mp4` & `demo/demo.gif`
