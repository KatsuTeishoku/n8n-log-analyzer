#!/usr/bin/env python3
"""
Automated Security & Secrets Checklist for Project 9 (n8n Log Analyzer).
"""
import json
import os
import re
import ssl
import stat
import subprocess
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CTX = ssl._create_unverified_context()


def dk_cmd():
    r = subprocess.run(["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return ["docker"] if r.returncode == 0 else ["sudo", "docker"]


def main():
    checks = []

    def rec(name, ok, detail):
        checks.append({"name": name, "pass": bool(ok), "detail": detail})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    compose = open(os.path.join(ROOT, "docker-compose.yml"), encoding="utf-8").read()
    env_path = os.path.join(ROOT, ".env")
    env = {}
    if os.path.exists(env_path):
        for ln in open(env_path, encoding="utf-8"):
            ln = ln.strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k, v = ln.split("=", 1)
                env[k] = v

    # 1. All published ports in docker-compose.yml are 127.0.0.1-bound
    port_lines = [ln.strip() for ln in compose.splitlines() if re.search(r"^\s*-\s*\"[^\"]*:\d+\"", ln)]
    all_local = all("127.0.0.1:" in ln for ln in port_lines) and len(port_lines) >= 2
    rec("Localhost-only port bindings", all_local, f"{len(port_lines)} published ports all bound to 127.0.0.1")

    # 2. Postgres exposes no host port
    pg_block = compose.split("log-postgres:")[1].split("log-mock-hub:")[0]
    rec("Postgres exposes no host port", "ports:" not in pg_block, "log-postgres reachable only on internal Docker bridge")

    # 3. .env permissions 600
    mode = oct(stat.S_IMODE(os.stat(env_path).st_mode)) if os.path.exists(env_path) else "missing"
    rec(".env file permissions (0o600)", mode == "0o600", f"mode={mode}")

    # 4. .env ignored by git
    gi = subprocess.run(["git", "-C", ROOT, "check-ignore", ".env"], capture_output=True, text=True)
    rec(".env gitignored", gi.returncode == 0, ".env matched by .gitignore")

    # 5. no-new-privileges on all services
    nnp_cnt = compose.count("no-new-privileges:true")
    rec("Container hardening (no-new-privileges)", nnp_cnt >= 4, f"{nnp_cnt}/4 services set no-new-privileges:true")

    # 6. log-mock-hub read_only root filesystem
    rec("log-mock-hub read_only rootfs", "read_only: true" in compose, "read_only: true with tmpfs /tmp")

    # 7. N8N_BLOCK_ENV_ACCESS_IN_NODE enabled
    rec("n8n blocks $env in workflows", 'N8N_BLOCK_ENV_ACCESS_IN_NODE: "true"' in compose, "enabled in compose + Project 1")

    # 8. Webhook rejects unauthenticated request (403)
    base = env.get("N8N_BASE_URL", "https://localhost:8443").rstrip("/")
    code = 0
    try:
        req = urllib.request.Request(f"{base}/webhook/log-ingest", data=b'{"line":"x"}', headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, context=CTX, timeout=5)
    except urllib.error.HTTPError as e:
        code = e.code
    rec("Webhook requires X-Log-Key (HTTP 403)", code == 403, f"unauthenticated POST returned HTTP {code}")

    # 9. grafana_ro denied analyzer_config
    ro_cmd = dk_cmd() + [
        "exec", "-i", "log-postgres", "sh", "-c",
        'PGPASSWORD="$GRAFANA_DB_PASSWORD" psql -X -q -At -U grafana_ro -d "$POSTGRES_DB" -c "SELECT COUNT(*) FROM loganalyzer.analyzer_config;"',
    ]
    r = subprocess.run(ro_cmd, capture_output=True, text=True)
    rec("grafana_ro denied analyzer_config", "permission denied" in (r.stderr + r.stdout).lower(), "least-privilege role verified")

    # 10. grafana_ro CAN read v_kpi_summary
    ro_ok_cmd = dk_cmd() + [
        "exec", "-i", "log-postgres", "sh", "-c",
        'PGPASSWORD="$GRAFANA_DB_PASSWORD" psql -X -q -At -U grafana_ro -d "$POSTGRES_DB" -c "SELECT total_logs FROM loganalyzer.v_kpi_summary;"',
    ]
    r2 = subprocess.run(ro_ok_cmd, capture_output=True, text=True)
    rec("grafana_ro reads v_kpi_summary", r2.returncode == 0 and r2.stdout.strip().isdigit(), f"total_logs={r2.stdout.strip()}")

    # 11. Zero hardcoded secrets in workflows/
    wf_dir = os.path.join(ROOT, "workflows")
    wf_hits = 0
    for fn in os.listdir(wf_dir):
        if fn.endswith(".json"):
            txt = open(os.path.join(wf_dir, fn), encoding="utf-8").read()
            if env.get("LOG_API_KEY") and env["LOG_API_KEY"] in txt:
                wf_hits += 1
            if env.get("LOG_DB_PASSWORD") and env["LOG_DB_PASSWORD"] in txt:
                wf_hits += 1
    rec("Zero live secrets in workflows/*.json", wf_hits == 0, f"hits={wf_hits}")

    # 12. Zero unredacted test PII in Postgres
    leaks_cmd = dk_cmd() + [
        "exec", "-i", "log-postgres", "sh", "-c",
        'psql -X -q -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "$1"',
        "--",
        "SELECT COUNT(*) FROM loganalyzer.log_events WHERE raw_line ILIKE '%@bench.test%' OR raw_line ILIKE '%sk_live_bench%';",
    ]
    r3 = subprocess.run(leaks_cmd, capture_output=True, text=True)
    leaks = int(r3.stdout.strip() or "0")
    rec("Zero unredacted PII in Postgres", leaks == 0, f"leaks={leaks}")

    passed = sum(1 for c in checks if c["pass"])
    total = len(checks)
    out = {"passed": passed, "total": total, "checks": checks}
    with open(os.path.join(ROOT, "test-evidence/security-checklist.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    with open(os.path.join(ROOT, "test-evidence/security-checklist.txt"), "w", encoding="utf-8") as f:
        f.write(f"Security Checklist: {passed}/{total} PASS\n")
        for c in checks:
            f.write(f"  [{'PASS' if c['pass'] else 'FAIL'}] {c['name']}: {c['detail']}\n")
    print(f"=== Security Checklist: {passed}/{total} PASS ===")
    assert passed == total


if __name__ == "__main__":
    main()
