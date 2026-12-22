#!/usr/bin/env python3
"""
log-mock-hub: Local Incident Inbox UI, Mock GitHub/Slack/Telegram receivers
with fault injection, deterministic AI Log Summarizer (LLM_MODE=mock),
synthetic log generator, and incremental /logs/*.log file reader.
"""
import html
import json
import os
import re
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = int(os.environ.get("MOCK_PORT", "8099"))
LOGS_DIR = os.environ.get("LOGS_DIR", "/logs")
STATE_PATH = os.environ.get("STATE_PATH", "/data/state.json")

LOCK = threading.Lock()
STATE = {
    "incidents": [],
    "github": [],
    "slack": [],
    "telegram": [],
    "ai_calls": 0,
    "faults": {"github": 0, "slack": 0, "telegram": 0, "ai": 0},
}


def load_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k in STATE:
                if k in data:
                    STATE[k] = data[k]
        except Exception:
            pass


def save_state():
    try:
        os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(STATE, f)
        os.replace(tmp, STATE_PATH)
    except Exception:
        pass


def now_iso():
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def summarize_deterministic(body: dict) -> dict:
    service = str(body.get("service") or "unknown")
    log_format = str(body.get("log_format") or "unknown")
    severity = str(body.get("severity") or "ERROR").upper()
    sample = str(body.get("sample_message") or "")
    norm = str(body.get("normalized_message") or sample)
    occ = int(body.get("occurrence_count") or 1)
    low = (sample + " " + norm).lower()

    if "502" in low or "bad gateway" in low or ("upstream" in low and "refused" in low):
        title = f"[{service}] Upstream 502 Bad Gateway ({occ}x)"
        summary = f"Reverse proxy ({log_format}) recorded {occ} upstream 502 Bad Gateway failures for service '{service}'."
        root_cause = "Backend application worker crashed, restarted, or refused TCP connections on the upstream socket."
        suggested_fix = "Check backend container health and OOM logs (docker logs), verify upstream port binding, and tune proxy keepalive/retry timeouts."
        sev = "CRITICAL"
        conf = 0.94
    elif "504" in low or "gateway time-out" in low or "gateway timeout" in low:
        title = f"[{service}] Upstream 504 Gateway Timeout ({occ}x)"
        summary = f"Reverse proxy timed out waiting for '{service}' response across {occ} requests."
        root_cause = "Slow downstream query or saturated worker threads prevented upstream response within proxy read timeout."
        suggested_fix = "Inspect slow SQL queries (pg_stat_activity), increase worker pool concurrency, and add circuit-breaker timeouts."
        sev = "CRITICAL"
        conf = 0.92
    elif "connection pool" in low or "too many clients" in low or "postgres" in low or "econnrefused" in low or "db timeout" in low:
        title = f"[{service}] Database Connection Exhaustion ({occ}x)"
        summary = f"Service '{service}' experienced {occ} database connectivity/pool timeout errors."
        root_cause = "PostgreSQL connection pool reached max capacity or leaked idle-in-transaction connections during burst traffic."
        suggested_fix = "Review pool max/idle timeouts, terminate stuck transactions, and deploy PgBouncer or increase max_connections."
        sev = "CRITICAL"
        conf = 0.93
    elif "traceback" in low or "typeerror" in low or "keyerror" in low or "attributeerror" in low or "nullpointer" in low or "referenceerror" in low:
        title = f"[{service}] Unhandled Application Exception ({occ}x)"
        summary = f"Recurring runtime exception detected in '{service}' ({occ} grouped occurrences)."
        root_cause = "Unhandled null/missing field or type mismatch in request/worker handler caused an uncaught stack trace."
        suggested_fix = "Add defensive schema validation at the handler boundary and deploy a regression unit test covering the failing payload."
        sev = "ERROR" if occ < 5 else "CRITICAL"
        conf = 0.90
    elif "redis" in low or "cache" in low:
        title = f"[{service}] Cache / Redis Timeout ({occ}x)"
        summary = f"Service '{service}' logged {occ} Redis cache latency/connection failures."
        root_cause = "Redis instance saturated memory/CPU or experienced transient network interruption."
        suggested_fix = "Check Redis memory eviction policy, verify network health, and enable graceful cache-miss fallback."
        sev = "ERROR"
        conf = 0.89
    elif "auth" in low or "jwt" in low or "unauthorized" in low or "forbidden" in low:
        title = f"[{service}] Authentication / Token Verification Failure ({occ}x)"
        summary = f"Service '{service}' rejected {occ} requests with authentication or token validation errors."
        root_cause = "Expired signing key, clock skew, or invalid credentials sent by an upstream client."
        suggested_fix = "Verify JWKS/signing secret rotation, check NTP clock sync, and inspect client credential configuration."
        sev = "ERROR"
        conf = 0.88
    else:
        short = re.sub(r"\s+", " ", sample).strip()[:64] or "Recurring error"
        title = f"[{service}] {short} ({occ}x)"
        summary = f"Grouped {occ} recurring {severity} log events in '{service}' ({log_format})."
        root_cause = "Repeated operational fault matching normalized error fingerprint; inspect recent deploys and service dependencies."
        suggested_fix = "Correlate fingerprint first-seen timestamp with recent releases and review full redacted log samples in Postgres."
        sev = severity if severity in ("CRITICAL", "ERROR", "WARN") else "ERROR"
        conf = 0.84

    return {
        "title": title[:140],
        "summary": summary,
        "root_cause": root_cause,
        "suggested_fix": suggested_fix,
        "severity": sev,
        "confidence": conf,
        "provider": "mock",
    }


def generate_synthetic_logs(count: int) -> list:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    nginx_ts = datetime.now(timezone.utc).strftime("%d/%b/%Y:%H:%M:%S +0000")
    templates = [
        f'203.0.113.10 - - [{nginx_ts}] "GET /api/v1/orders HTTP/1.1" 200 1842 "-" "curl/8.5"',
        f'203.0.113.14 - - [{nginx_ts}] "POST /api/v1/checkout HTTP/1.1" 502 552 "-" "Mozilla/5.0" upstream="http://10.0.0.12:8080/checkout" request_id=req-99182',
        f'203.0.113.21 - - [{nginx_ts}] "GET /api/v1/reports/monthly HTTP/1.1" 504 167 "-" "Mozilla/5.0" upstream="http://10.0.0.15:8080/reports"',
        json.dumps({"ts": ts, "level": "INFO", "service": "billing-api", "msg": "Invoice finalized for user alice@example.com", "order_id": "ord-48291"}),
        json.dumps({"ts": ts, "level": "ERROR", "service": "billing-api", "msg": "PostgreSQL connection pool exhausted after 5000ms (user=bob@example.com, token=Bearer eyJhbGciOiJIUzI1NiJ9.secretpayload.sig123)"}),
        json.dumps({"ts": ts, "level": "CRITICAL", "service": "auth-service", "msg": "JWT verification failed for api_key=sk_live_99887766554433221100 password=SuperSecret123!"}),
        "Traceback (most recent call last):\n  File \"/app/worker/jobs.py\", line 142, in process_payment\n    amount = payload['totals']['net']\nKeyError: 'totals' (customer=carol@example.com)",
        "Error: TypeError: Cannot read properties of undefined (reading 'customerId')\n    at CheckoutController.submit (/srv/api/checkout.js:88:21)\n    at processTicksAndRejections (node:internal/process/task_queues:95:5)",
    ]
    out = []
    for i in range(max(1, min(count, 500))):
        out.append(templates[i % len(templates)])
    return out


def render_html() -> str:
    with LOCK:
        incs = list(reversed(STATE["incidents"][-30:]))
        gh = list(reversed(STATE["github"][-20:]))
        sl = list(reversed(STATE["slack"][-20:]))
        tg = list(reversed(STATE["telegram"][-20:]))
        ai_calls = STATE["ai_calls"]
        faults = dict(STATE["faults"])

    fault_active = any(v != 0 for v in faults.values())
    fault_label = "FAULT INJECTED" if fault_active else "HEALTHY"

    inc_rows = []
    for inc in incs:
        sev = html.escape(str(inc.get("severity", "ERROR")))
        badge_cls = "badge-crit" if sev in ("CRITICAL", "FATAL") else "badge-err"
        inc_rows.append(f"""
        <div class="card">
          <div class="card-head">
            <div>
              <span class="badge {badge_cls}">{sev}</span>
              <strong>#{html.escape(str(inc.get('incident_id', '-')))} {html.escape(str(inc.get('title', 'Incident')))}</strong>
            </div>
            <div class="meta">
              Service: <b>{html.escape(str(inc.get('service', '-')))}</b> &middot;
              Hits: <b>{html.escape(str(inc.get('occurrence_count', 1)))}</b> &middot;
              LLM: <b>{html.escape(str(inc.get('llm_provider', 'mock')))}</b> &middot;
              Conf: <b>{html.escape(str(inc.get('ai_confidence', '-')))}</b> &middot;
              Ref: <b>{html.escape(str(inc.get('external_ref', '-')))}</b>
            </div>
          </div>
          <div class="card-body">
            <p><b>AI Summary:</b> {html.escape(str(inc.get('ai_summary', '')))}</p>
            <p><b>Root Cause:</b> {html.escape(str(inc.get('ai_root_cause', '')))}</p>
            <p><b>Suggested Fix:</b> {html.escape(str(inc.get('ai_suggested_fix', '')))}</p>
            <div class="fp">Fingerprint: <code>{html.escape(str(inc.get('fingerprint', '')))}</code> &middot; Received: {html.escape(str(inc.get('received_at', '')))}</div>
          </div>
        </div>""")

    if not inc_rows:
        inc_rows.append('<div class="empty">No incidents received yet. Send logs via webhook or trigger LA - 06 Demo Log Storm.</div>')

    deliveries = []
    for ch, lst in [("GitHub", gh), ("Slack", sl), ("Telegram", tg)]:
        for item in lst[:10]:
            deliveries.append(
                f"<tr><td>{ch}</td><td>#{html.escape(str(item.get('incident_id','-')))}</td>"
                f"<td>{html.escape(str(item.get('ref', item.get('summary', ''))[:90]))}</td>"
                f"<td>{html.escape(str(item.get('received_at','')))}</td></tr>"
            )
    if not deliveries:
        deliveries.append('<tr><td colspan="4" class="empty">No channel deliveries yet.</td></tr>')

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>n8n Log Analyzer — Incident &amp; AI Summary Inbox</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #ffffff; color: #111111; line-height: 1.45; }}
  header {{ border-bottom: 2px solid #111111; padding: 18px 28px; display: flex; justify-content: space-between; align-items: baseline; }}
  header h1 {{ margin: 0; font-size: 20px; letter-spacing: -0.01em; }}
  header .sub {{ font-size: 12px; color: #555555; }}
  main {{ max-width: 1180px; margin: 0 auto; padding: 22px 28px 40px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 24px; }}
  .kpi {{ border: 1px solid #d4d4d4; padding: 12px 14px; background: #fafafa; }}
  .kpi .lbl {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: #555555; }}
  .kpi .val {{ font-size: 24px; font-weight: 700; margin-top: 4px; color: #111111; }}
  h2 {{ font-size: 15px; text-transform: uppercase; letter-spacing: 0.06em; border-bottom: 1px solid #d4d4d4; padding-bottom: 6px; margin: 24px 0 14px; }}
  .card {{ border: 1px solid #222222; margin-bottom: 14px; background: #ffffff; }}
  .card-head {{ background: #f4f4f4; border-bottom: 1px solid #d4d4d4; padding: 10px 14px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }}
  .card-body {{ padding: 12px 14px; font-size: 13px; }}
  .card-body p {{ margin: 5px 0; }}
  .meta {{ font-size: 12px; color: #444444; }}
  .fp {{ margin-top: 8px; font-size: 11px; color: #555555; }}
  code {{ background: #efefef; padding: 1px 5px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .badge {{ display: inline-block; padding: 2px 7px; font-size: 11px; font-weight: 700; letter-spacing: 0.04em; margin-right: 8px; }}
  .badge-crit {{ background: #111111; color: #ffffff; }}
  .badge-err {{ background: #e5e5e5; color: #111111; border: 1px solid #111111; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; border-bottom: 1px solid #dcdcdc; padding: 8px 10px; }}
  th {{ background: #f4f4f4; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; }}
  .empty {{ color: #666666; font-style: italic; padding: 16px; text-align: center; border: 1px dashed #cccccc; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>n8n Log Analyzer &mdash; Incident &amp; AI Summary Inbox</h1>
    <div class="sub">Project 9 Local Mock Hub (GitHub Issues + Slack + Telegram + Deterministic AI Summarizer)</div>
  </div>
  <div class="sub">Status: <b>{fault_label}</b> &middot; Port 8099</div>
</header>
<main>
  <div class="kpis">
    <div class="kpi"><div class="lbl">Opened Incidents</div><div class="val">{len(STATE['incidents'])}</div></div>
    <div class="kpi"><div class="lbl">GitHub Issues</div><div class="val">{len(STATE['github'])}</div></div>
    <div class="kpi"><div class="lbl">Slack Alerts</div><div class="val">{len(STATE['slack'])}</div></div>
    <div class="kpi"><div class="lbl">Telegram Alerts</div><div class="val">{len(STATE['telegram'])}</div></div>
    <div class="kpi"><div class="lbl">AI Summaries</div><div class="val">{ai_calls}</div></div>
    <div class="kpi"><div class="lbl">Fault Mode</div><div class="val" style="font-size:15px;padding-top:6px;">{fault_label}</div></div>
  </div>
  <h2>Opened Incidents with AI Root-Cause Summaries</h2>
  {''.join(inc_rows)}
  <h2>Recent Channel Deliveries (GitHub / Slack / Telegram)</h2>
  <table>
    <thead><tr><th>Channel</th><th>Incident</th><th>Reference / Summary</th><th>Delivered At</th></tr></thead>
    <tbody>{''.join(deliveries)}</tbody>
  </table>
</main>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, code: int, obj: dict):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, code: int, body: str):
        raw = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        ln = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(ln) if ln > 0 else b"{}"
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {"raw": raw.decode("utf-8", errors="replace")}

    def do_GET(self):
        p = urlparse(self.path)
        qs = parse_qs(p.query)

        if p.path == "/health":
            return self._send_json(200, {"ok": True, "service": "log-mock-hub"})

        if p.path == "/":
            return self._send_html(200, render_html())

        if p.path == "/api/state":
            with LOCK:
                return self._send_json(200, STATE)

        if p.path == "/generate":
            count = int(qs.get("count", ["12"])[0])
            return self._send_json(200, {"lines": generate_synthetic_logs(count)})

        if p.path == "/logs/files":
            files = []
            if os.path.isdir(LOGS_DIR):
                for name in sorted(os.listdir(LOGS_DIR)):
                    if name.endswith(".log"):
                        full = os.path.join(LOGS_DIR, name)
                        if os.path.isfile(full):
                            st = os.stat(full)
                            files.append({"file": name, "size": st.st_size, "inode": st.st_ino})
            return self._send_json(200, {"files": files})

        if p.path == "/logs/read":
            name = os.path.basename(qs.get("file", [""])[0])
            offset = max(0, int(qs.get("offset", ["0"])[0]))
            prev_inode = int(qs.get("inode", ["0"])[0])
            max_bytes = min(262144, max(1024, int(qs.get("max_bytes", ["65536"])[0])))
            full = os.path.join(LOGS_DIR, name)
            if not name.endswith(".log") or not os.path.isfile(full):
                return self._send_json(404, {"error": "log file not found"})
            st = os.stat(full)
            if (prev_inode and st.st_ino != prev_inode) or offset > st.st_size:
                offset = 0
            with open(full, "rb") as f:
                f.seek(offset)
                chunk = f.read(max_bytes)
                new_offset = f.tell()
            text = chunk.decode("utf-8", errors="replace")
            lines = [ln for ln in text.splitlines() if ln.strip()]
            return self._send_json(200, {
                "file": name,
                "inode": st.st_ino,
                "old_offset": offset,
                "new_offset": new_offset,
                "lines": lines,
                "eof": new_offset >= st.st_size,
            })

        return self._send_json(404, {"error": "not found"})

    def do_POST(self):
        p = urlparse(self.path)
        body = self._read_json()

        if p.path == "/api/reset":
            with LOCK:
                STATE["incidents"] = []
                STATE["github"] = []
                STATE["slack"] = []
                STATE["telegram"] = []
                STATE["ai_calls"] = 0
                STATE["faults"] = {"github": 0, "slack": 0, "telegram": 0, "ai": 0}
                save_state()
            return self._send_json(200, {"ok": True, "reset": True})

        if p.path == "/fault":
            with LOCK:
                if "all" in body:
                    v = int(body["all"])
                    for k in STATE["faults"]:
                        STATE["faults"][k] = v
                else:
                    for k in ("github", "slack", "telegram", "ai"):
                        if k in body:
                            STATE["faults"][k] = int(body[k])
                save_state()
                return self._send_json(200, {"ok": True, "faults": STATE["faults"]})

        if p.path == "/ai/summarize":
            with LOCK:
                fault = STATE["faults"].get("ai", 0)
            if fault:
                return self._send_json(fault, {"error": f"injected ai fault {fault}"})
            result = summarize_deterministic(body)
            with LOCK:
                STATE["ai_calls"] += 1
                save_state()
            return self._send_json(200, result)

        if p.path == "/mock/github" or p.path.startswith("/github/repos/"):
            with LOCK:
                fault = STATE["faults"].get("github", 0)
                if fault:
                    return self._send_json(fault, {"error": f"injected github fault {fault}"})
                num = len(STATE["github"]) + 1
                ref = f"GH-#{num}"
                rec = dict(body)
                rec["ref"] = ref
                rec["received_at"] = now_iso()
                STATE["github"].append(rec)
                inc_id = body.get("incident_id")
                existing = next((x for x in STATE["incidents"] if x.get("incident_id") == inc_id), None)
                if existing:
                    existing.update(rec)
                    existing["external_ref"] = ref
                else:
                    card = dict(rec)
                    card["external_ref"] = ref
                    STATE["incidents"].append(card)
                save_state()
            return self._send_json(201, {"ok": True, "number": num, "ref": ref, "html_url": f"http://127.0.0.1:{PORT}/#issue-{num}"})

        if p.path == "/mock/slack":
            with LOCK:
                fault = STATE["faults"].get("slack", 0)
                if fault:
                    return self._send_json(fault, {"error": f"injected slack fault {fault}"})
                rec = dict(body)
                rec["summary"] = body.get("title") or body.get("text") or "Slack alert"
                rec["received_at"] = now_iso()
                STATE["slack"].append(rec)
                save_state()
            return self._send_json(200, {"ok": True, "channel": "slack"})

        if p.path == "/mock/telegram/sendMessage" or p.path == "/mock/telegram":
            with LOCK:
                fault = STATE["faults"].get("telegram", 0)
                if fault:
                    return self._send_json(fault, {"error": f"injected telegram fault {fault}"})
                rec = dict(body)
                rec["summary"] = body.get("title") or body.get("text") or "Telegram alert"
                rec["received_at"] = now_iso()
                STATE["telegram"].append(rec)
                save_state()
            return self._send_json(200, {"ok": True, "channel": "telegram"})

        return self._send_json(404, {"error": "not found"})


if __name__ == "__main__":
    load_state()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"log-mock-hub listening on :{PORT} (logs={LOGS_DIR})", flush=True)
    srv.serve_forever()
