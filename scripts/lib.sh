# shared helpers (sourced)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
DK="docker"; docker info >/dev/null 2>&1 || DK="sudo docker"
[ -f .env ] || { echo "missing .env - run scripts/generate-env.sh first"; exit 1; }
envval() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- ; }
N8N_CONTAINER="$(envval N8N_CONTAINER)"; N8N_CONTAINER="${N8N_CONTAINER:-n8n}"
N8N_BASE_URL="$(envval N8N_BASE_URL)"; N8N_BASE_URL="${N8N_BASE_URL:-https://localhost:8443}"
MOCK_PORT="$(envval MOCK_HOST_PORT || true)"; MOCK_PORT="${MOCK_PORT:-8099}"
GRAFANA_PORT="$(envval GRAFANA_HOST_PORT || true)"; GRAFANA_PORT="${GRAFANA_PORT:-3001}"
MOCK_URL="http://127.0.0.1:$MOCK_PORT"
GRAFANA_URL="http://127.0.0.1:$GRAFANA_PORT"
LOG_API_KEY="$(envval LOG_API_KEY)"
psqlla() { $DK exec -i log-postgres sh -c 'psql -v ON_ERROR_STOP=1 -X -q -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" "$@"' -- "$@"; }
