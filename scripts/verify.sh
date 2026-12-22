#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

PASS=0
FAIL=0
check() {
  local name="$1"; shift
  if "$@" >/dev/null 2>&1; then
    echo "  [PASS] $name"
    PASS=$((PASS + 1))
  else
    echo "  [FAIL] $name"
    FAIL=$((FAIL + 1))
  fi
}

echo "=== Project 9: n8n Log Analyzer — Live Verification ==="

# 1. Containers healthy
for c in log-postgres log-mock-hub log-grafana "$N8N_CONTAINER"; do
  check "container $c healthy" bash -c "[ \"$($DK inspect -f '{{.State.Health.Status}}' "$c" 2>/dev/null)\" = 'healthy' ]"
done

# 2. Localhost endpoints reachable
check "mock-hub /health (127.0.0.1:$MOCK_PORT)" curl -sf --max-time 5 "$MOCK_URL/health"
check "grafana /api/health (127.0.0.1:$GRAFANA_PORT)" curl -sf --max-time 5 "$GRAFANA_URL/api/health"
check "n8n /healthz ($N8N_BASE_URL)" curl -skf --max-time 5 "$N8N_BASE_URL/healthz"

# 3. Auth rejection (missing X-Log-Key -> 403)
CODE=$(curl -sk -o /dev/null -w '%{http_code}' -X POST "$N8N_BASE_URL/webhook/log-ingest" -H 'Content-Type: application/json' -d '{"line":"test"}')
check "webhook rejects missing X-Log-Key (HTTP $CODE == 403)" test "$CODE" = "403"

# 4. Authenticated multi-format log ingestion + PII redaction
RESP=$(curl -skf -X POST "$N8N_BASE_URL/webhook/log-ingest"   -H "X-Log-Key: $LOG_API_KEY"   -H "Content-Type: application/json"   -d '{
    "source": "verify",
    "lines": [
      "203.0.113.50 - - [21/Dec/2026:09:00:01 +0800] \"POST /api/v1/checkout HTTP/1.1\" 502 552 \"-\" \"curl/8.5\"",
      "{\"ts\":\"2026-12-21T09:00:02+08:00\",\"level\":\"ERROR\",\"service\":\"verify-api\",\"msg\":\"DB timeout for secretuser@verify.test token=Bearer supersecrettoken999\"}",
      "Traceback (most recent call last):\n  File \"/app/main.py\", line 10, in run\nKeyError: \"missing_key\"",
      "malformed unstructured line without timestamp"
    ]
  }')
echo "  Ingest response: $RESP"
check "ingest accepted 4 mixed lines" python3 -c "import json,sys; d=json.loads(sys.argv[1]); r=d.get('result',d); assert r['ingested']==4 and r['errors']>=3 and r['redacted_events']>=1" "$RESP"

# 5. Zero leaked PII in Postgres
LEAKS=$(psqlla -c "SELECT COUNT(*) FROM loganalyzer.log_events WHERE raw_line ILIKE '%secretuser@verify.test%' OR raw_line ILIKE '%supersecrettoken999%' OR message ILIKE '%secretuser@verify.test%';")
check "zero leaked PII in log_events (leaks=$LEAKS)" test "$LEAKS" = "0"

# 6. Trigger AI summarizer & verify incident opened + delivered to 3 channels
curl -skf -X POST "$N8N_BASE_URL/webhook/log-summarize" -H "X-Log-Key: $LOG_API_KEY" -H "Content-Type: application/json" -d '{}' >/dev/null || true
sleep 2
INC_CNT=$(psqlla -c "SELECT COUNT(*) FROM loganalyzer.incidents;")
DELIV_CNT=$(psqlla -c "SELECT COUNT(*) FROM loganalyzer.incident_outbox WHERE status='delivered';")
check "AI incident opened in Postgres (incidents=$INC_CNT)" test "$INC_CNT" -ge 1
check "Outbox deliveries succeeded (delivered=$DELIV_CNT)" test "$DELIV_CNT" -ge 3

# 7. File batch scanner + incremental checkpointing (2nd run = 0 new lines)
SCAN1=$(curl -skf -X POST "$N8N_BASE_URL/webhook/log-scan-files" -H "X-Log-Key: $LOG_API_KEY" -H "Content-Type: application/json" -d '{}')
SCAN2=$(curl -skf -X POST "$N8N_BASE_URL/webhook/log-scan-files" -H "X-Log-Key: $LOG_API_KEY" -H "Content-Type: application/json" -d '{}')
check "file scanner ingested sample-logs on first run" python3 -c "import json,sys; d=json.loads(sys.argv[1]); r=d.get('ingest_result',d); assert r['ingested']>=8" "$SCAN1"
check "file scanner checkpointing read 0 duplicate lines on 2nd run" python3 -c "import json,sys; d=json.loads(sys.argv[1]); r=d.get('ingest_result',d); assert r['ingested']==0" "$SCAN2"

# 8. grafana_ro least-privilege check (cannot read analyzer_config)
RO_DENIED=$( $DK exec -i log-postgres sh -c 'PGPASSWORD="$GRAFANA_DB_PASSWORD" psql -X -q -At -U grafana_ro -d "$POSTGRES_DB" -c "SELECT COUNT(*) FROM loganalyzer.analyzer_config;"' 2>&1 || true )
check "grafana_ro denied SELECT on analyzer_config" grep -qi "permission denied" <<<"$RO_DENIED"

echo "=== Verification Summary: PASS=$PASS FAIL=$FAIL ==="
[ "$FAIL" -eq 0 ]
