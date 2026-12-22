# Troubleshooting & FAQ — n8n Log Analyzer (v1.0.0)

## Common Issues & Fixes

### 1. Webhook returns HTTP 403 Forbidden
- **Cause:** Missing or mismatched `X-Log-Key` header.
- **Fix:** Check `LOG_API_KEY` in `.env` and pass `-H "X-Log-Key: <value>"`. If you edited `.env` after importing, re-run `scripts/import-workflows.sh` (or `scripts/windows/import-workflows.ps1`) so the n8n `httpHeaderAuth` credential updates.

### 2. Webhook returns HTTP 404 Not Found right after import
- **Cause:** n8n takes up to ~60 seconds to activate newly published workflows, or needs a quick container restart.
- **Fix:** Wait 15–60 seconds, or run `docker restart n8n` (or `docker restart log-n8n`) and wait for `/healthz` to return 200.

### 3. Port 3001, 8099, or 5679 already in use on Windows 11
- **Cause:** Another local service is bound to that port.
- **Fix:** Edit `GRAFANA_HOST_PORT`, `MOCK_HOST_PORT`, or `STANDALONE_N8N_PORT` in `.env` and re-run `docker compose up -d`.

### 4. `n8n` cannot resolve `log-postgres` or `log-mock-hub`
- **Cause:** Target n8n container is not attached to `n8n-log-analyzer_net`.
- **Fix:** Run `docker network connect n8n-log-analyzer_net n8n` (or re-run `import-workflows.sh` / `import-workflows.ps1`).

### 5. Local Ollama unreachable from inside Docker (`LLM_MODE=ollama`)
- **Cause:** Ollama listens on `127.0.0.1:11434` by default instead of all interfaces.
- **Fix:** On Windows 11, set environment variable `OLLAMA_HOST=0.0.0.0:11434`, restart Ollama, verify `OLLAMA_URL=http://host.docker.internal:11434` in `.env`, and run `apply-config.sh` (or `import-workflows.ps1`).

### 6. Grafana shows "No data"
- **Cause:** No logs have been ingested yet, or dashboard time range excludes the events.
- **Fix:** Run `scripts/windows/send-sample-logs.ps1` (or `POST /webhook/log-demo-storm`), then refresh Grafana at `http://127.0.0.1:3001`.

### 7. File batch scanner (`LA - 03`) reports 0 new lines
- **Cause:** `loganalyzer.file_checkpoints` already recorded the current byte offset and inode for those `.log` files (working as designed to prevent duplicate re-reads).
- **Fix:** Append new lines to `sample-logs/*.log`, or reset checkpoints with `TRUNCATE loganalyzer.file_checkpoints;`.

### 8. PowerShell script blocked by Windows ExecutionPolicy
- **Cause:** Windows 11 default policy blocks local unsigned scripts.
- **Fix:** Run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` once in PowerShell 7.

## Frequently Asked Questions (FAQ)

- **Does Project 9 require Project 1?** No. By default it attaches cleanly to Project 1's `n8n` container (`https://localhost:8443`), and with `--profile standalone` (or `-Standalone` in PowerShell) it starts its own `log-n8n` container on `http://127.0.0.1:5679`.
- **Does it cost anything to run?** No — 100% free and open source (n8n Community, Postgres 16, Grafana OSS, Python 3.12, plus optional free local Ollama or free-tier Gemini API).
- **Is PII sent to the AI model?** No — `LA - 01` and `LA - 03` redact emails, Bearer tokens, JWTs, API keys, passwords, and credit-card-like numbers *before* writing to Postgres and *before* building any LLM prompt.
- **What happens if Slack or Telegram goes down during an incident?** `LA - 02` delivers each channel independently and records failures in `loganalyzer.incident_outbox`. `LA - 04` retries failed channels every 15 s (up to 40 tries / 1 h) with a `UNIQUE(incident_id, channel)` constraint, guaranteeing zero duplicate sends on healthy channels.
