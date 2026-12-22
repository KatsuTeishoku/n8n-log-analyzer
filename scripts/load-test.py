#!/usr/bin/env python3
"""
Project 9: n8n Log Analyzer — Live Load, Grouping, AI Summary, PII Redaction,
Outage Recovery, and File-Scanner Checkpoint Benchmark.
"""
import json
import os
import statistics
import subprocess
import time
import urllib.error
import urllib.request
import ssl

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CTX = ssl._create_unverified_context()


def load_env():
    env = {}
    with open(os.path.join(ROOT, ".env"), encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k, v = ln.split("=", 1)
                env[k] = v
    return env


def dk_cmd():
    r = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return ["docker"] if r.returncode == 0 else ["sudo", "docker"]


def psql(sql: str) -> str:
    cmd = dk_cmd() + [
        "exec", "-i", "log-postgres", "sh", "-c",
        'psql -v ON_ERROR_STOP=1 -X -q -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "$1"',
        "--", sql,
    ]
    out = subprocess.check_output(cmd, text=True)
    return out.strip()


def http_json(url: str, method: str = "GET", body=None, headers=None, timeout: int = 20):
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        ms = (time.perf_counter() - t0) * 1000.0
        return resp.status, (json.loads(raw) if raw.strip() else {}), ms


def pct(vals, p):
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return round(s[idx], 2)


def main():
    env = load_env()
    base = env.get("N8N_BASE_URL", "https://localhost:8443").rstrip("/")
    mock_url = f"http://127.0.0.1:{env.get('MOCK_HOST_PORT', '8099')}"
    api_key = env["LOG_API_KEY"]
    auth = {"X-Log-Key": api_key}

    print("=== 1. Resetting DB & Mock Hub for clean benchmark ===")
    psql("TRUNCATE loganalyzer.incident_outbox, loganalyzer.incidents, loganalyzer.error_groups, loganalyzer.log_events, loganalyzer.file_checkpoints RESTART IDENTITY CASCADE;")
    http_json(f"{mock_url}/api/reset", "POST", {})

    # Build 240 mixed realistic log lines across 12 batches of 20
    # 6 recurring error patterns (repeated across batches to test grouping & escalation) + INFO lines + 6 malformed lines
    pii_markers = [
        "leaked_alice@bench.test",
        "leaked_bob@bench.test",
        "Bearer eyJhbGciOiJIUzI1NiJ9.benchsecretpayload.sig999",
        "sk_live_bench998877665544332211",
        "BenchSuperSecretPass99!",
        "4532-1111-2222-3333",
    ]
    all_lines = []
    for i in range(240):
        mod = i % 16
        if mod in (0, 1, 2):
            all_lines.append(f'203.0.113.{(i%200)+1} - - [21/Dec/2026:10:15:{i%60:02d} +0800] "GET /api/v1/items/{i} HTTP/1.1" 200 1240 "-" "Mozilla/5.0"')
        elif mod in (3, 4, 5):
            all_lines.append(f'203.0.113.{(i%200)+1} - - [21/Dec/2026:10:15:{i%60:02d} +0800] "POST /api/v1/checkout HTTP/1.1" 502 552 "-" "Mozilla/5.0" request_id=req-{1000+i}')
        elif mod in (6, 7):
            all_lines.append(f'203.0.113.{(i%200)+1} - - [21/Dec/2026:10:15:{i%60:02d} +0800] "GET /api/v1/reports/monthly HTTP/1.1" 504 167 "-" "Mozilla/5.0" request_id=req-{2000+i}')
        elif mod == 8:
            all_lines.append(json.dumps({"ts": "2026-12-21T10:15:00+08:00", "logger": "http.log.access", "status": 200, "request": {"uri": f"/v1/health?n={i}"}, "msg": "handled request"}))
        elif mod in (9, 10):
            all_lines.append(json.dumps({
                "ts": "2026-12-21T10:15:05+08:00", "level": "ERROR", "service": "billing-api",
                "msg": f"PostgreSQL connection pool exhausted after {5000 + (i%50)}ms (user=leaked_alice@bench.test, token=Bearer eyJhbGciOiJIUzI1NiJ9.benchsecretpayload.sig999, cc=4532-1111-2222-3333)"
            }))
        elif mod == 11:
            all_lines.append(json.dumps({
                "ts": "2026-12-21T10:15:08+08:00", "level": "CRITICAL", "service": "auth-service",
                "msg": f"JWT verification failed for api_key=sk_live_bench998877665544332211 password=BenchSuperSecretPass99! user=leaked_bob@bench.test req-{i}"
            }))
        elif mod == 12:
            all_lines.append(f"Traceback (most recent call last):\n  File \"/app/worker/jobs.py\", line 142, in process_payment\nKeyError: 'totals' for order_id={80000+i}")
        elif mod == 13:
            all_lines.append(f"Error: TypeError: Cannot read properties of undefined (reading 'customerId')\n    at CheckoutController.submit (/srv/api/checkout.js:88:21) req-{i}")
        elif mod == 14:
            all_lines.append(f"2026-12-21 10:15:12 WARN cache-proxy Redis latency {300+(i%90)}ms exceeded budget")
        else:
            if i % 40 == 15:
                all_lines.append(f"malformed_unstructured_garbage_payload_#{i} %%% $$$")
            else:
                all_lines.append(json.dumps({"ts": "2026-12-21T10:15:15+08:00", "level": "INFO", "service": "orders-api", "msg": f"Order ord-{90000+i} completed"}))

    print(f"=== 2. Ingesting {len(all_lines)} mixed lines in 12 batches of 20 ===")
    batch_http_ms = []
    batch_db_ms = []
    t_start = time.perf_counter()
    for b in range(0, len(all_lines), 20):
        chunk = all_lines[b:b+20]
        status, resp, ms = http_json(
            f"{base}/webhook/log-ingest", "POST",
            {"source": "load-test", "batch_id": f"bench-{b//20}", "lines": chunk},
            headers=auth,
        )
        assert status == 200, f"Batch {b} failed: HTTP {status}"
        r = resp.get("result", resp)
        assert r.get("ingested") == len(chunk), f"Expected {len(chunk)}, got {r}"
        batch_http_ms.append(ms)
        batch_db_ms.append(float(r.get("db_ms", 0)))
    total_ingest_s = time.perf_counter() - t_start
    throughput_lps = round(len(all_lines) / total_ingest_s, 1)

    print("=== 3. Triggering AI Summarizer & measuring latency/validity ===")
    t_ai0 = time.perf_counter()
    http_json(f"{base}/webhook/log-summarize", "POST", {}, headers=auth)
    time.sleep(2.5)
    # Run one more pass in case escalations were queued
    http_json(f"{base}/webhook/log-summarize", "POST", {}, headers=auth)
    time.sleep(1.5)
    ai_wall_ms = round((time.perf_counter() - t_ai0) * 1000.0, 1)

    total_logs = int(psql("SELECT COUNT(*) FROM loganalyzer.log_events;"))
    raw_errors = int(psql("SELECT COUNT(*) FROM loganalyzer.log_events WHERE level IN ('ERROR','CRITICAL','FATAL') OR status_code >= 500;"))
    unique_groups = int(psql("SELECT COUNT(*) FROM loganalyzer.error_groups;"))
    incidents_opened = int(psql("SELECT COUNT(*) FROM loganalyzer.incidents;"))
    escalated_groups = int(psql("SELECT COUNT(*) FROM loganalyzer.error_groups WHERE escalated = true;"))
    suppressed_total = int(psql("SELECT COALESCE(SUM(suppressed_count), 0) FROM loganalyzer.error_groups;"))
    redacted_events = int(psql("SELECT COUNT(*) FROM loganalyzer.log_events WHERE redacted = true;"))
    ai_lat_rows = [int(x) for x in psql("SELECT llm_latency_ms FROM loganalyzer.incidents;").splitlines() if x.strip()]
    ai_valid_cnt = int(psql("SELECT COUNT(*) FROM loganalyzer.incidents WHERE ai_json_valid = true;"))
    fmt_counts_raw = psql("SELECT log_format || ':' || COUNT(*) FROM loganalyzer.log_events GROUP BY log_format ORDER BY log_format;")
    fmt_counts = dict(item.split(":") for item in fmt_counts_raw.splitlines() if ":" in item)
    fmt_counts = {k: int(v) for k, v in fmt_counts.items()}

    grouping_reduction_pct = round(100.0 * (1.0 - (incidents_opened / max(1, raw_errors))), 2)

    print("=== 4. PII / Secret Redaction Audit ===")
    db_leaks = 0
    for marker in pii_markers:
        esc = marker.replace("'", "''")
        c = int(psql(f"SELECT COUNT(*) FROM loganalyzer.log_events WHERE raw_line ILIKE '%{esc}%' OR message ILIKE '%{esc}%';"))
        c2 = int(psql(f"SELECT COUNT(*) FROM loganalyzer.incidents WHERE ai_summary ILIKE '%{esc}%' OR ai_root_cause ILIKE '%{esc}%';"))
        db_leaks += c + c2
    _, mock_state_pre, _ = http_json(f"{mock_url}/api/state")
    mock_blob = json.dumps(mock_state_pre)
    mock_leaks = sum(1 for m in pii_markers if m in mock_blob)

    print("=== 5. Outage Fallback & Zero-Duplicate Recovery Test ===")
    # Inject 503 on Slack & Telegram while GitHub stays healthy
    http_json(f"{mock_url}/fault", "POST", {"github": 0, "slack": 503, "telegram": 503})
    outage_line = json.dumps({
        "ts": "2026-12-21T10:20:00+08:00", "level": "CRITICAL", "service": "outage-probe",
        "msg": "Redis cluster failover timeout on shard-alpha during outage test"
    })
    http_json(f"{base}/webhook/log-ingest", "POST", {"source": "outage-test", "lines": [outage_line]}, headers=auth)
    http_json(f"{base}/webhook/log-summarize", "POST", {}, headers=auth)
    time.sleep(2.0)

    outage_inc_id = int(psql("SELECT id FROM loganalyzer.incidents WHERE service = 'outage-probe' ORDER BY id DESC LIMIT 1;"))
    gh_during = psql(f"SELECT status FROM loganalyzer.incident_outbox WHERE incident_id={outage_inc_id} AND channel='github';")
    sl_during = psql(f"SELECT status FROM loganalyzer.incident_outbox WHERE incident_id={outage_inc_id} AND channel='slack';")
    tg_during = psql(f"SELECT status FROM loganalyzer.incident_outbox WHERE incident_id={outage_inc_id} AND channel='telegram';")

    # Clear fault and force next_retry_at = now() then run watchdog
    http_json(f"{mock_url}/fault", "POST", {"all": 0})
    psql(f"UPDATE loganalyzer.incident_outbox SET next_retry_at = now() - interval '1 second' WHERE incident_id={outage_inc_id} AND status='pending';")
    t_rec0 = time.perf_counter()
    http_json(f"{base}/webhook/log-watchdog", "POST", {}, headers=auth)
    time.sleep(1.5)
    recovery_ms = round((time.perf_counter() - t_rec0) * 1000.0, 1)

    gh_after = psql(f"SELECT status FROM loganalyzer.incident_outbox WHERE incident_id={outage_inc_id} AND channel='github';")
    sl_after = psql(f"SELECT status FROM loganalyzer.incident_outbox WHERE incident_id={outage_inc_id} AND channel='slack';")
    tg_after = psql(f"SELECT status FROM loganalyzer.incident_outbox WHERE incident_id={outage_inc_id} AND channel='telegram';")

    _, mock_state_post, _ = http_json(f"{mock_url}/api/state")
    gh_probe_sends = sum(1 for x in mock_state_post["github"] if x.get("incident_id") == outage_inc_id)
    sl_probe_sends = sum(1 for x in mock_state_post["slack"] if x.get("incident_id") == outage_inc_id)
    tg_probe_sends = sum(1 for x in mock_state_post["telegram"] if x.get("incident_id") == outage_inc_id)
    outage_duplicates = max(0, gh_probe_sends - 1) + max(0, sl_probe_sends - 1) + max(0, tg_probe_sends - 1)

    print("=== 6. File Batch Scanner Incremental Checkpoint Test ===")
    _, scan1, _ = http_json(f"{base}/webhook/log-scan-files", "POST", {}, headers=auth)
    _, scan2, _ = http_json(f"{base}/webhook/log-scan-files", "POST", {}, headers=auth)
    scan1_ing = (scan1.get("ingest_result") or scan1).get("ingested", 0)
    scan2_ing = (scan2.get("ingest_result") or scan2).get("ingested", 0)
    # Summarize any newly opened file-scanner groups so dashboard & inbox are complete
    http_json(f"{base}/webhook/log-summarize", "POST", {}, headers=auth)
    time.sleep(1.5)

    print("=== 7. Measuring Container RAM (docker stats) ===")
    stats_out = subprocess.check_output(
        dk_cmd() + ["stats", "--no-stream", "--format", "{{.Name}}|{{.MemUsage}}|{{.CPUPerc}}",
                    "log-postgres", "log-mock-hub", "log-grafana", env.get("N8N_CONTAINER", "n8n")],
        text=True,
    )
    container_stats = {}
    for ln in stats_out.strip().splitlines():
        parts = ln.split("|")
        if len(parts) == 3:
            container_stats[parts[0]] = {"mem": parts[1], "cpu": parts[2]}

    results = {
        "timestamp_pht": time.strftime("%Y-%m-%d %H:%M:%S PHT"),
        "load_test": {
            "lines_sent": len(all_lines),
            "lines_captured": total_logs,
            "capture_rate_pct": round(100.0 * total_logs / len(all_lines), 2),
            "total_ingest_sec": round(total_ingest_s, 3),
            "throughput_lines_per_sec": throughput_lps,
            "batch_http_latency_ms": {"p50": pct(batch_http_ms, 50), "p95": pct(batch_http_ms, 95), "max": round(max(batch_http_ms), 2)},
            "db_write_latency_ms": {"p50": pct(batch_db_ms, 50), "p95": pct(batch_db_ms, 95), "max": round(max(batch_db_ms), 2)},
            "format_breakdown": fmt_counts,
        },
        "grouping": {
            "raw_error_lines": raw_errors,
            "unique_fingerprints": unique_groups,
            "incidents_opened": incidents_opened,
            "escalated_groups": escalated_groups,
            "suppressed_duplicates": suppressed_total,
            "noise_reduction_pct": grouping_reduction_pct,
        },
        "ai_summarizer": {
            "llm_mode": env.get("LLM_MODE", "mock"),
            "incidents_summarized": len(ai_lat_rows),
            "json_valid_count": ai_valid_cnt,
            "json_validity_pct": round(100.0 * ai_valid_cnt / max(1, len(ai_lat_rows)), 2),
            "latency_ms": {"p50": pct(ai_lat_rows, 50), "p95": pct(ai_lat_rows, 95), "avg": round(statistics.mean(ai_lat_rows), 2) if ai_lat_rows else 0},
            "end_to_end_wall_ms": ai_wall_ms,
        },
        "pii_redaction": {
            "redacted_events": redacted_events,
            "db_leaks": db_leaks,
            "mock_inbox_leaks": mock_leaks,
            "pass": (db_leaks == 0 and mock_leaks == 0 and redacted_events >= 40),
        },
        "outage_recovery": {
            "probe_incident_id": outage_inc_id,
            "during_503": {"github": gh_during, "slack": sl_during, "telegram": tg_during},
            "after_watchdog": {"github": gh_after, "slack": sl_after, "telegram": tg_after},
            "channel_send_counts": {"github": gh_probe_sends, "slack": sl_probe_sends, "telegram": tg_probe_sends},
            "duplicate_sends": outage_duplicates,
            "recovery_wall_ms": recovery_ms,
            "pass": (gh_during == "delivered" and sl_during == "pending" and tg_during == "pending" and
                     gh_after == "delivered" and sl_after == "delivered" and tg_after == "delivered" and
                     outage_duplicates == 0),
        },
        "file_scanner": {
            "first_scan_ingested": scan1_ing,
            "second_scan_ingested": scan2_ing,
            "pass": (scan1_ing >= 11 and scan2_ing == 0),
        },
        "container_stats": container_stats,
    }

    os.makedirs(os.path.join(ROOT, "test-evidence"), exist_ok=True)
    with open(os.path.join(ROOT, "test-evidence/load-test-results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    summary = f"""=== Project 9: n8n Log Analyzer — Live Benchmark Summary ===
Timestamp             : {results['timestamp_pht']}
Capture rate          : {total_logs}/{len(all_lines)} ({results['load_test']['capture_rate_pct']}%)
Throughput            : {throughput_lps} lines/sec ({total_ingest_s:.3f} s for 240 lines)
Batch HTTP latency    : p50={results['load_test']['batch_http_latency_ms']['p50']} ms | p95={results['load_test']['batch_http_latency_ms']['p95']} ms
Postgres DB write     : p50={results['load_test']['db_write_latency_ms']['p50']} ms | p95={results['load_test']['db_write_latency_ms']['p95']} ms
Format breakdown      : {fmt_counts}
Grouping reduction    : {raw_errors} raw errors -> {unique_groups} fingerprints -> {incidents_opened} incidents ({grouping_reduction_pct}% noise reduction; {suppressed_total} deduped; {escalated_groups} escalated)
AI summary (mock)     : {ai_valid_cnt}/{len(ai_lat_rows)} valid JSON ({results['ai_summarizer']['json_validity_pct']}%) | p50={results['ai_summarizer']['latency_ms']['p50']} ms | p95={results['ai_summarizer']['latency_ms']['p95']} ms
PII redaction         : {redacted_events} redacted events | DB leaks={db_leaks} | Inbox leaks={mock_leaks} | PASS={results['pii_redaction']['pass']}
Outage recovery (503) : during={{gh:{gh_during}, sl:{sl_during}, tg:{tg_during}}} -> after={{gh:{gh_after}, sl:{sl_after}, tg:{tg_after}}} | duplicates={outage_duplicates} | PASS={results['outage_recovery']['pass']}
File scanner checkpt  : run1={scan1_ing} lines -> run2={scan2_ing} lines | PASS={results['file_scanner']['pass']}
Container RAM         : {json.dumps(container_stats)}
"""
    with open(os.path.join(ROOT, "test-evidence/load-test-summary.txt"), "w", encoding="utf-8") as f:
        f.write(summary)
    print(summary)
    assert results["load_test"]["capture_rate_pct"] == 100.0
    assert results["pii_redaction"]["pass"]
    assert results["outage_recovery"]["pass"]
    assert results["file_scanner"]["pass"]


if __name__ == "__main__":
    main()
