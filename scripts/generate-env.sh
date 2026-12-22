#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [ -f .env ]; then
  echo ".env already exists (keeping existing secrets). Remove .env to regenerate."
  exit 0
fi
randhex() { python3 -c "import secrets; print(secrets.token_hex($1))"; }
cat > .env <<EOF
N8N_CONTAINER=n8n
N8N_BASE_URL=https://localhost:8443
STANDALONE_N8N_PORT=5679
STANDALONE_N8N_ENCRYPTION_KEY=$(randhex 16)

LOG_DB=loganalyzer
LOG_DB_USER=logadmin
LOG_DB_PASSWORD=$(randhex 16)
GRAFANA_DB_PASSWORD=$(randhex 16)

GRAFANA_HOST_PORT=3001
GRAFANA_ADMIN_PASSWORD=$(randhex 12)
GRAFANA_ANONYMOUS=true
MOCK_HOST_PORT=8099

LOG_API_KEY=$(randhex 20)

LLM_MODE=mock
OLLAMA_URL=http://host.docker.internal:11434
OLLAMA_MODEL=llama3.2:3b
GEMINI_API_KEY=

INCIDENT_MODE=mock
GITHUB_REPO=
GITHUB_TOKEN=
SLACK_WEBHOOK=
TELEGRAM_TOKEN=
TELEGRAM_CHAT_ID=

DEDUPE_WINDOW_MIN=15
BURST_CAP=10
ESCALATE_THRESHOLD=5
EOF
chmod 600 .env
echo "Generated .env with random secrets (chmod 600)."
