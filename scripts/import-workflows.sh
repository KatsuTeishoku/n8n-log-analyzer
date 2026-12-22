#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
NET=n8n-log-analyzer_net
$DK network inspect "$NET" >/dev/null || { echo "network $NET missing - start stack first: docker compose up -d"; exit 1; }
if ! $DK inspect "$N8N_CONTAINER" --format '{{json .NetworkSettings.Networks}}' | grep -q "\"$NET\""; then
  $DK network connect "$NET" "$N8N_CONTAINER"
  echo "Connected $N8N_CONTAINER to $NET"
else
  echo "$N8N_CONTAINER already on $NET"
fi

mkdir -p workflows/.generated && chmod 700 workflows/.generated
python3 - <<'PY'
import json, os
env = {}
for l in open(".env", encoding="utf-8"):
    l = l.strip()
    if l and not l.startswith("#") and "=" in l:
        k, v = l.split("=", 1)
        env[k] = v
creds = [
  {
    "id": "lapgcred00000001",
    "name": "Log Analyzer DB (Project 9)",
    "type": "postgres",
    "data": {
      "host": "log-postgres",
      "port": 5432,
      "database": env.get("LOG_DB", "loganalyzer"),
      "user": env.get("LOG_DB_USER", "logadmin"),
      "password": env["LOG_DB_PASSWORD"],
      "ssl": "disable",
      "allowUnauthorizedCerts": False,
      "sshTunnel": False,
      "maxConnections": 20,
    },
  },
  {
    "id": "lahdrcred0000001",
    "name": "Log Analyzer API Key (Project 9)",
    "type": "httpHeaderAuth",
    "data": {"name": "X-Log-Key", "value": env["LOG_API_KEY"]},
  },
]
p = "workflows/.generated/credentials.json"
with open(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
    json.dump(creds, f)
PY

$DK exec -u node "$N8N_CONTAINER" rm -rf /tmp/la-import 2>/dev/null || true
$DK exec -u node "$N8N_CONTAINER" sh -c 'mkdir -p /tmp/la-import && chmod 700 /tmp/la-import'
put() { $DK exec -i -u node "$N8N_CONTAINER" sh -c "cat > /tmp/la-import/$2" < "$1"; }
put workflows/.generated/credentials.json credentials.json
for f in workflows/[0-9]*.json; do put "$f" "$(basename "$f")"; done
$DK exec -u node "$N8N_CONTAINER" n8n import:credentials --input=/tmp/la-import/credentials.json 2>&1 | grep -v -i 'password\|value' | tail -2
rm -f workflows/.generated/credentials.json

for f in workflows/[0-9]*.json; do
  b=$(basename "$f")
  id=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['id'])" "$f")
  $DK exec -u node "$N8N_CONTAINER" n8n import:workflow --input="/tmp/la-import/$b" 2>&1 | tail -1
  $DK exec -u node "$N8N_CONTAINER" n8n publish:workflow --id="$id" 2>&1 | tail -1
done
$DK exec -u node "$N8N_CONTAINER" sh -c 'rm -rf /tmp/la-import'
bash scripts/apply-config.sh
echo "Workflows imported and published cleanly."
