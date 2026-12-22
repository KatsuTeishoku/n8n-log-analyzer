# Security Policy & Secret Hygiene — n8n Log Analyzer

## Principles
1. **No secrets in Git:** `.env` and `workflows/.generated/` are listed in `.gitignore`. Every release zip is scanned by `scripts/scan-secrets.py` (0 hits required).
2. **Localhost-only bindings:** Grafana (`127.0.0.1:3001`), Mock Hub (`127.0.0.1:8099`), and optional standalone n8n (`127.0.0.1:5679`) bind strictly to `127.0.0.1`. Postgres exposes **no host port**.
3. **Least-privilege database roles:** Grafana connects as `grafana_ro`, which has `SELECT` only on read-only views in schema `loganalyzer` and **zero access** to `loganalyzer.analyzer_config` (which stores API keys and webhooks).
4. **Webhook authentication:** All ingestion and demo webhooks enforce `X-Log-Key` via n8n `httpHeaderAuth` credentials (missing or invalid keys return HTTP 403).
5. **PII & secret redaction before persistence and AI summarization:** Emails, Bearer tokens, API keys, passwords, credit-card-like numbers, and JWTs are redacted in `01-log-ingest-and-parse` before rows are written to `log_events` or sent to any LLM provider.
6. **Container hardening:** All services set `no-new-privileges:true`. `log-mock-hub` runs with `read_only: true` and `tmpfs: ["/tmp"]`. `n8n` runs with `N8N_BLOCK_ENV_ACCESS_IN_NODE=true`.

## Reporting Issues
Do not open public issues with live credentials or unredacted production logs. Rotate exposed keys immediately via `.env` and `scripts/apply-config.sh`.
