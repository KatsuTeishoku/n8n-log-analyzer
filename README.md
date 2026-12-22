# n8n Log Analyzer (Project 9 — v1.0.0)

A **100% free, self-hosted** log analysis, error grouping, and AI incident summarization pipeline built with **n8n**, **PostgreSQL 16**, **Grafana OSS**, and **Docker** — fully replicable on **Windows 11 + Docker Desktop + Self-Hosted n8n** (either attached to Project 1's n8n or completely standalone via `--profile standalone`).

![n8n Log Analyzer Workflow Diagram](docs/diagrams/n8n-log-analyzer-workflow.png)

## Key Capabilities
- **Multi-format parsing:** Nginx/Caddy access & JSON logs, structured JSON app logs, multi-line Python/Node stack traces, syslog, and graceful fallback for malformed lines.
- **Pre-storage PII & secret redaction:** Strips emails, Bearer tokens, JWTs, API keys, passwords, and credit-card-like numbers before Postgres persistence and before AI summarization (**0 leaks verified**).
- **Deterministic SHA-256 fingerprinting & noise reduction:** Normalizes UUIDs, IDs, timestamps, IPs, hex addresses, and numbers to group recurring faults with configurable dedupe window, burst cap, and automatic escalation (**96.0% noise reduction** measured).
- **Pluggable AI Incident Summarizer:** Supports `LLM_MODE=mock` (offline deterministic JSON analyzer), `LLM_MODE=ollama` (free local Ollama), and `LLM_MODE=gemini` (optional free-tier Gemini API) with strict JSON validation and safe fallback.
- **Zero-duplicate per-channel outbox:** Routes incidents to GitHub Issues, Slack, and Telegram with independent per-channel retries and a 15 s watchdog (`UNIQUE(incident_id, channel)`).
- **Incremental file batch scanner:** Tails mounted `/logs/*.log` using `(byte_offset, last_inode)` checkpoints with automatic log-rotation handling.
- **Monochrome Grafana OSS dashboard:** 12 auto-provisioned panels connected via least-privilege `grafana_ro` role (zero access to `analyzer_config` secrets).

## Verified Live Benchmarks (v1.0.0)
| Metric | Measured Live Result |
|---|---|
| Capture & Parse Rate | **240 / 240 (100.0%)** across 6 formats |
| Ingestion Throughput | **470.2 lines/sec** (0.510 s for 240 lines) |
| Batch HTTP Latency | **p50 39.6 ms** / **p95 45.03 ms** |
| Postgres DB Write Latency | **p50 3.09 ms** / **p95 4.40 ms** |
| Noise / Grouping Reduction | **150 errors -> 6 fingerprints -> 6 incidents (96.0% reduction)** |
| AI Summary (`LLM_MODE=mock`) | **6 / 6 valid JSON (100.0%)**, p50 **8 ms** / p95 **9 ms** |
| PII Redaction Audit | **45 redacted events**, **0 DB leaks**, **0 inbox leaks** |
| Outage Recovery (HTTP 503) | **100% recovery**, **0 duplicate sends** across all channels |
| File Scanner Checkpointing | Run 1: **11 lines** -> Run 2: **0 duplicate lines** |
| Project 9 Container RAM | **~179.9 MiB** (`log-postgres` 40.8 MiB, `log-mock-hub` 17.1 MiB, `log-grafana` 122 MiB) |
| Verification & Security | `verify.sh` **15/15**, `verify.ps1` **11/11**, `PSScriptAnalyzer` **0 findings**, Security **12/12**, Secret scan **0 hits** |

## Quick Start on Windows 11 (PowerShell 7)

### Mode A: Attach to Project 1 Self-Hosted n8n (Default)
```powershell
.\scripts\windows\setup.ps1
.\scripts\windows\start.ps1
.\scripts\windows\import-workflows.ps1
.\scripts\windows\verify.ps1
.\scripts\windows\open-dashboard.ps1
```

### Mode B: Standalone (No Project 1 Required)
```powershell
.\scripts\windows\setup.ps1 -Standalone
.\scripts\windows\start.ps1 -Standalone
.\scripts\windows\import-workflows.ps1
.\scripts\windows\verify.ps1
.\scripts\windows\open-dashboard.ps1
```

## Quick Start on Linux / macOS
```bash
bash scripts/generate-env.sh
docker compose up -d
bash scripts/import-workflows.sh
bash scripts/verify.sh
```

## Documentation & Portfolio Artifacts
- Formal PDF Documentation: [`docs/n8n-Log-Analyzer-Documentation.pdf`](docs/n8n-Log-Analyzer-Documentation.pdf)
- Troubleshooting & FAQ: [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md)
- Security Policy: [`SECURITY.md`](SECURITY.md)
- Changelog: [`CHANGELOG.md`](CHANGELOG.md)
- Demo Video & GIF: [`demo/demo.mp4`](demo/demo.mp4) | [`demo/demo.gif`](demo/demo.gif)

## License
MIT License — Copyright (c) 2026 Jhaycee Anthony P. Acain
