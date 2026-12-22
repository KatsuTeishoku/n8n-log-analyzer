#!/usr/bin/env python3
"""
Generate 3 clean monochrome SVG + 2400x1350 PNG diagrams for Project 9 (n8n Log Analyzer).
"""
import os
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "docs", "diagrams")
os.makedirs(OUT, exist_ok=True)

HEADER = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" width="1600" height="900">
<defs>
  <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M 0 1 L 10 5 L 0 9 z" fill="#111111"/>
  </marker>
  <style>
    .bg { fill: #ffffff; }
    .title { font: 700 28px "DejaVu Sans", Arial, sans-serif; fill: #111111; }
    .sub { font: 400 14px "DejaVu Sans", Arial, sans-serif; fill: #555555; }
    .sec { font: 700 13px "DejaVu Sans", Arial, sans-serif; fill: #111111; letter-spacing: 0.06em; }
    .box { fill: #ffffff; stroke: #111111; stroke-width: 2; rx: 6; }
    .box-fill { fill: #f4f4f4; stroke: #111111; stroke-width: 2; rx: 6; }
    .box-dark { fill: #111111; stroke: #111111; stroke-width: 2; rx: 6; }
    .zone { fill: #fafafa; stroke: #999999; stroke-width: 1.5; stroke-dasharray: 6 4; rx: 8; }
    .btitle { font: 700 14px "DejaVu Sans", Arial, sans-serif; fill: #111111; }
    .btitle-w { font: 700 14px "DejaVu Sans", Arial, sans-serif; fill: #ffffff; }
    .bsub { font: 400 12px "DejaVu Sans", Arial, sans-serif; fill: #444444; }
    .bsub-w { font: 400 12px "DejaVu Sans", Arial, sans-serif; fill: #dddddd; }
    .lbl { font: 600 11px "DejaVu Sans", Arial, sans-serif; fill: #333333; }
    .line { stroke: #111111; stroke-width: 2; fill: none; marker-end: url(#arr); }
    .dline { stroke: #555555; stroke-width: 1.6; stroke-dasharray: 5 4; fill: none; marker-end: url(#arr); }
    .foot { font: 400 12px "DejaVu Sans", Arial, sans-serif; fill: #666666; }
  </style>
</defs>
<rect class="bg" width="1600" height="900"/>
'''

FOOTER = '''
<line x1="40" y1="858" x2="1560" y2="858" stroke="#d4d4d4" stroke-width="1"/>
<text x="40" y="880" class="foot">Project 9: n8n Log Analyzer (v1.0.0) — Jhaycee Anthony P. Acain</text>
<text x="1560" y="880" text-anchor="end" class="foot">100% Free &amp; Open Source | Self-Hosted Docker + Postgres 16 + Grafana OSS</text>
</svg>
'''

def box(x, y, w, h, title, line1="", line2="", cls="box"):
    tcls = "btitle-w" if cls == "box-dark" else "btitle"
    scls = "bsub-w" if cls == "box-dark" else "bsub"
    parts = [f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}"/>']
    if line1 and line2:
        parts.append(f'<text class="{tcls}" x="{x+w/2}" y="{y+26}" text-anchor="middle">{title}</text>')
        parts.append(f'<text class="{scls}" x="{x+w/2}" y="{y+46}" text-anchor="middle">{line1}</text>')
        parts.append(f'<text class="{scls}" x="{x+w/2}" y="{y+64}" text-anchor="middle">{line2}</text>')
    elif line1:
        parts.append(f'<text class="{tcls}" x="{x+w/2}" y="{y+h/2-5}" text-anchor="middle">{title}</text>')
        parts.append(f'<text class="{scls}" x="{x+w/2}" y="{y+h/2+15}" text-anchor="middle">{line1}</text>')
    else:
        parts.append(f'<text class="{tcls}" x="{x+w/2}" y="{y+h/2+5}" text-anchor="middle">{title}</text>')
    return "\n".join(parts)

# 1. n8n Workflow Diagram (6 workflows)
wf_svg = HEADER + '''
<text x="40" y="54" class="title">n8n Log Analyzer — Six-Workflow Pipeline Diagram</text>
<text x="40" y="78" class="sub">Real-time webhook ingestion, PII redaction, SHA-256 fingerprinting, AI root-cause summarization, and zero-duplicate outbox delivery</text>
<line x1="40" y1="94" x2="1560" y2="94" stroke="#111111" stroke-width="2"/>

<!-- Lane 1: LA-01 Ingest -->
<rect class="zone" x="40" y="114" width="1520" height="118"/>
<text x="56" y="136" class="sec">LA - 01: LOG INGEST &amp; PARSE (REAL-TIME WEBHOOK)</text>
''' + box(60, 148, 250, 70, "POST /webhook/log-ingest", "HeaderAuth: X-Log-Key", "403 if missing/invalid", "box-dark") + box(370, 148, 340, 70, "Parse, Redact PII &amp; Fingerprint", "Nginx / Caddy / JSON / Stacktrace / Syslog", "SHA-256 normalized fingerprint", "box") + box(770, 148, 350, 70, "Postgres: ingest_batch_b64()", "Atomic batch insert + error_groups upsert", "Dedupe window / Burst cap / Escalation", "box-fill") + box(1180, 148, 350, 70, "HTTP 200 JSON Summary", "ingested, errors, opened, deduped,", "redacted_events, db_ms", "box") + '''
<path class="line" d="M 310 183 L 370 183"/>
<path class="line" d="M 710 183 L 770 183"/>
<path class="line" d="M 1120 183 L 1180 183"/>

<!-- Lane 2: LA-02 AI Summarizer -->
<rect class="zone" x="40" y="248" width="1520" height="156"/>
<text x="56" y="270" class="sec">LA - 02: INCIDENT AI SUMMARIZER &amp; PER-CHANNEL ROUTER (EVERY 5 S OR WEBHOOK)</text>
''' + box(60, 286, 220, 76, "Trigger: Every 5 s", "or POST /log-summarize", "Auth: X-Log-Key", "box-dark") + box(320, 286, 240, 76, "claim_pending_groups()", "Reads needs_summary=true", "+ redacted sample lines", "box-fill") + box(600, 286, 280, 76, "AI Summarize &amp; Validate", "mock | Ollama | Gemini", "Strict JSON + safe fallback", "box") + box(920, 286, 260, 76, "record_incident_b64()", "Upserts incidents table", "Enqueues 3 outbox rows", "box-fill") + box(1220, 286, 310, 76, "Deliver Per-Channel", "GitHub / Slack / Telegram", "Independent retries (0 dupes)", "box") + '''
<path class="line" d="M 280 324 L 320 324"/>
<path class="line" d="M 560 324 L 600 324"/>
<path class="line" d="M 880 324 L 920 324"/>
<path class="line" d="M 1180 324 L 1220 324"/>
<text x="740" y="388" text-anchor="middle" class="lbl">mark_outbox_b64() writes delivered_at &amp; GH-# ref, or schedules exponential backoff retry on HTTP 5xx</text>

<!-- Lane 3: LA-03 File Scanner & LA-04 Watchdog -->
<rect class="zone" x="40" y="422" width="745" height="190"/>
<text x="56" y="444" class="sec">LA - 03: FILE BATCH LOG SCANNER (EVERY 60 S)</text>
''' + box(60, 462, 200, 72, "Schedule 60 s", "or /log-scan-files", "", "box-dark") + box(295, 462, 220, 72, "Read /logs/*.log", "Checks inode + byte_offset", "Zero duplicate re-reads", "box") + box(550, 462, 215, 72, "Ingest + Checkpoint", "ingest_batch_b64()", "upsert_checkpoint_b64()", "box-fill") + '''
<path class="line" d="M 260 498 L 295 498"/>
<path class="line" d="M 515 498 L 550 498"/>
<text x="412" y="575" text-anchor="middle" class="bsub">Handles log rotation automatically when inode changes or file truncates</text>

<rect class="zone" x="815" y="422" width="745" height="190"/>
<text x="831" y="444" class="sec">LA - 04: INCIDENT OUTBOX WATCHDOG (EVERY 15 S)</text>
''' + box(835, 462, 195, 72, "Schedule 15 s", "or /log-watchdog", "", "box-dark") + box(1065, 462, 220, 72, "claim_due_outbox()", "status='pending' &amp; due", "+ releases burst-cap", "box-fill") + box(1320, 462, 220, 72, "Retry &amp; Mark Result", "Up to 40 tries / 1 hr", "UNIQUE(incident,channel)", "box") + '''
<path class="line" d="M 1030 498 L 1065 498"/>
<path class="line" d="M 1285 498 L 1320 498"/>
<text x="1187" y="575" text-anchor="middle" class="bsub">Proven under HTTP 503 outage: failed channels recover with 0 duplicates</text>

<!-- Lane 4: LA-05 Digest & LA-06 Demo Storm -->
<rect class="zone" x="40" y="630" width="745" height="196"/>
<text x="56" y="652" class="sec">LA - 05: DAILY LOG DIGEST (08:00 PHT)</text>
''' + box(60, 676, 200, 72, "Daily 08:00 PHT", "or /log-digest", "", "box-dark") + box(295, 676, 220, 72, "build_daily_digest()", "24h logs, errors, groups,", "open incidents, top 5", "box-fill") + box(550, 676, 215, 72, "Notify Channels", "Posts summary to", "Slack + Telegram", "box") + '''
<path class="line" d="M 260 712 L 295 712"/>
<path class="line" d="M 515 712 L 550 712"/>

<rect class="zone" x="815" y="630" width="745" height="196"/>
<text x="831" y="652" class="sec">LA - 06: DEMO LOG STORM INJECTOR (PORTFOLIO DEMO)</text>
''' + box(835, 676, 205, 72, "POST /log-demo-storm", "HeaderAuth: X-Log-Key", "Default: 24 mixed lines", "box-dark") + box(1075, 676, 215, 72, "Fetch Synthetic Logs", "GET mock-hub/generate", "Nginx + JSON + Traces", "box") + box(1325, 676, 215, 72, "Parse &amp; Ingest Batch", "Feeds log_events &amp;", "triggers LA-02 AI", "box-fill") + '''
<path class="line" d="M 1040 712 L 1075 712"/>
<path class="line" d="M 1290 712 L 1325 712"/>
''' + FOOTER

# 2. System Architecture Diagram
sys_svg = HEADER + '''
<text x="40" y="54" class="title">n8n Log Analyzer — System &amp; Security Architecture</text>
<text x="40" y="78" class="sub">Localhost-only bindings, zero exposed Postgres ports, least-privilege grafana_ro views, and pluggable AI / alert providers</text>
<line x1="40" y1="94" x2="1560" y2="94" stroke="#111111" stroke-width="2"/>

<!-- Left: Producers -->
<rect class="zone" x="40" y="120" width="310" height="700"/>
<text x="58" y="146" class="sec">LOG PRODUCERS</text>
''' + box(65, 175, 260, 90, "Web / Reverse Proxies", "Nginx &amp; Caddy access/error logs", "HTTP 502 / 504 upstream faults", "box") + box(65, 305, 260, 90, "Application Services", "Structured JSON app logs", "Billing, Auth, Orders APIs", "box") + box(65, 435, 260, 90, "Background Workers", "Python &amp; Node.js stack traces", "Multi-line exceptions + PII", "box") + box(65, 565, 260, 90, "Mounted Server Log Files", "./sample-logs/*.log (ro)", "Incremental inode + byte offset", "box-fill") + box(65, 695, 260, 90, "Demo / Benchmark Clients", "verify.sh, verify.ps1, load-test.py", "Authenticated via X-Log-Key", "box") + '''

<!-- Middle: Docker Bridge Network -->
<rect class="zone" x="390" y="120" width="790" height="700"/>
<text x="410" y="146" class="sec">DOCKER BRIDGE NETWORK: n8n-log-analyzer_net (INTERNAL)</text>
''' + box(420, 175, 340, 115, "Self-Hosted n8n (6 Workflows)", "Project 1 n8n (https://localhost:8443)", "OR Standalone log-n8n (:5679)", "box-dark") + box(810, 175, 340, 115, "log-postgres (PostgreSQL 16)", "NO host port exposed | 512 MiB cap", "log_events, error_groups, incidents, outbox", "box-fill") + box(420, 360, 340, 120, "log-mock-hub (Python 3.12)", "127.0.0.1:8099 | read_only rootfs", "Inbox UI + AI Mock + Fault Injection", "box") + box(810, 360, 340, 120, "log-grafana (Grafana OSS 13)", "127.0.0.1:3001 | Monochrome Theme", "12-panel dashboard via grafana_ro", "box") + box(420, 540, 730, 110, "Security &amp; Secret Isolation Boundary", "N8N_BLOCK_ENV_ACCESS_IN_NODE=true | Runtime config in analyzer_config", "grafana_ro has SELECT ONLY on loganalyzer.v_* views (denied analyzer_config)", "box-fill") + box(420, 685, 730, 100, "PII Redaction &amp; Grouping Engine (Pre-Storage)", "Emails, Bearer JWTs, API keys, passwords, credit cards redacted before DB &amp; LLM", "Measured: 240/240 captured | 96.0% noise reduction | 0 PII leaks", "box") + '''

<!-- Right: Optional Live Providers -->
<rect class="zone" x="1220" y="120" width="340" height="700"/>
<text x="1238" y="146" class="sec">OPTIONAL LIVE PROVIDERS</text>
''' + box(1245, 185, 290, 105, "Local Ollama (Free)", "LLM_MODE=ollama", "host.docker.internal:11434", "box") + box(1245, 325, 290, 105, "Google Gemini API", "LLM_MODE=gemini", "Free-tier gemini-2.0-flash", "box") + box(1245, 485, 290, 95, "GitHub Issues API", "INCIDENT_MODE=live", "Opens tracked issue per group", "box-fill") + box(1245, 605, 290, 95, "Slack Incoming Webhook", "INCIDENT_MODE=live", "Real-time AI summary alert", "box-fill") + box(1245, 725, 290, 75, "Telegram Bot API", "INCIDENT_MODE=live", "Mobile on-call alerts", "box-fill") + '''

<!-- Arrows -->
<path class="line" d="M 325 220 L 420 220"/>
<path class="line" d="M 325 350 L 370 350 L 370 245 L 420 245"/>
<path class="line" d="M 325 480 L 378 480 L 378 265 L 420 265"/>
<path class="line" d="M 325 610 L 385 610 L 385 420 L 420 420"/>
<path class="line" d="M 760 220 L 810 220"/>
<path class="line" d="M 590 290 L 590 360"/>
<path class="line" d="M 980 290 L 980 360"/>
<path class="dline" d="M 760 190 L 785 190 L 785 160 L 1200 160 L 1200 235 L 1245 235"/>
<path class="dline" d="M 760 275 L 785 275 L 785 325 L 1200 325 L 1200 532 L 1245 532"/>
''' + FOOTER

# 3. Windows 11 Architecture & Startup Diagram
win_svg = HEADER + '''
<text x="40" y="54" class="title">Windows 11 + Docker Desktop + Self-Hosted n8n Deployment</text>
<text x="40" y="78" class="sub">Two replication modes on Windows 11: attach to Project 1 n8n (default) or run completely standalone (--profile standalone)</text>
<line x1="40" y1="94" x2="1560" y2="94" stroke="#111111" stroke-width="2"/>

<!-- Top: Prerequisites -->
<rect class="zone" x="40" y="116" width="1520" height="128"/>
<text x="58" y="140" class="sec">STEP 0: WINDOWS 11 PREREQUISITES (ALL FREE)</text>
''' + box(60, 156, 330, 72, "Windows 11 + WSL2", "64-bit, virtualization enabled", "wsl --install", "box") + box(430, 156, 330, 72, "Docker Desktop", "WSL2 backend running", "Compose v2 included", "box") + box(800, 156, 330, 72, "PowerShell 7 (pwsh) + Git", "winget install Microsoft.PowerShell", "winget install Git.Git", "box") + box(1170, 156, 370, 72, "Optional: Ollama (Local AI)", "winget install Ollama.Ollama", "ollama pull llama3.2:3b", "box-fill") + '''

<!-- Middle: Two Modes -->
<rect class="zone" x="40" y="266" width="740" height="295"/>
<text x="58" y="290" class="sec">MODE A: ATTACH TO PROJECT 1 n8n (DEFAULT)</text>
''' + box(65, 310, 690, 66, "1. ./scripts/windows/setup.ps1", "Generates .env targeting N8N_CONTAINER=n8n (https://localhost:8443)", "", "box") + box(65, 392, 690, 66, "2. ./scripts/windows/start.ps1", "Starts log-postgres + log-mock-hub (:8099) + log-grafana (:3001)", "", "box-fill") + box(65, 474, 690, 66, "3. ./scripts/windows/import-workflows.ps1", "Joins Project 1 n8n to n8n-log-analyzer_net &amp; publishes LA-01..LA-06", "", "box-dark") + '''

<rect class="zone" x="820" y="266" width="740" height="295"/>
<text x="838" y="290" class="sec">MODE B: STANDALONE (NO PROJECT 1 NEEDED)</text>
''' + box(845, 310, 690, 66, "1. ./scripts/windows/setup.ps1 -Standalone", "Generates .env targeting N8N_CONTAINER=log-n8n (http://127.0.0.1:5679)", "", "box") + box(845, 392, 690, 66, "2. ./scripts/windows/start.ps1 -Standalone", "Starts log-postgres + log-mock-hub + log-grafana + log-n8n (:5679)", "", "box-fill") + box(845, 474, 690, 66, "3. ./scripts/windows/import-workflows.ps1", "Imports credentials + 6 workflows into log-n8n &amp; syncs analyzer_config", "", "box-dark") + '''

<!-- Bottom: Verify & Inspect -->
<rect class="zone" x="40" y="584" width="1520" height="245"/>
<text x="58" y="608" class="sec">STEP 4: VERIFY, DEMO &amp; VIEW DASHBOARDS (IDENTICAL IN BOTH MODES)</text>
''' + box(65, 632, 340, 84, "./scripts/windows/verify.ps1", "11 live checks: containers, 403 auth,", "PII redaction, incidents, outbox", "box") + box(445, 632, 340, 84, "./scripts/windows/send-sample-logs.ps1", "Sends Nginx 502, JSON DB error,", "and Python stacktrace + triggers AI", "box") + box(825, 632, 340, 84, "./scripts/windows/open-dashboard.ps1", "Opens Grafana (127.0.0.1:3001)", "and Incident Inbox (127.0.0.1:8099)", "box-fill") + box(1205, 632, 335, 84, "./scripts/windows/stop.ps1", "Clean shutdown of all services", "Optional -RemoveVolumes reset", "box") + '''
<path class="line" d="M 405 674 L 445 674"/>
<path class="line" d="M 785 674 L 825 674"/>
<path class="line" d="M 1165 674 L 1205 674"/>
<text x="800" y="768" text-anchor="middle" class="lbl">All 8 Windows 11 PowerShell scripts verified with PSScriptAnalyzer (0 findings) and live pwsh 7.5.0 execution (11/11 PASS)</text>
<text x="800" y="794" text-anchor="middle" class="bsub">Non-conflicting localhost ports: Grafana 3001 | Mock Hub 8099 | Standalone n8n 5679 | Project 1 n8n 8443</text>
''' + FOOTER

diagrams = {
    "n8n-log-analyzer-workflow": wf_svg,
    "system-architecture": sys_svg,
    "windows11-architecture": win_svg,
}

for name, svg in diagrams.items():
    svg_path = os.path.join(OUT, f"{name}.svg")
    png_path = os.path.join(OUT, f"{name}.png")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg)
    subprocess.run(
        ["rsvg-convert", "-w", "2400", "-h", "1350", "-b", "#ffffff", svg_path, "-o", png_path],
        check=True,
    )
    print(f"Built {name}.svg & {name}.png ({os.path.getsize(png_path):,} bytes)")
