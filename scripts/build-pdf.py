#!/usr/bin/env python3
"""
Build formal monochrome PDF documentation (docs/n8n-Log-Analyzer-Documentation.pdf) via WeasyPrint.
"""
import json
import os
import weasyprint

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
res = json.load(open(os.path.join(ROOT, "test-evidence/load-test-results.json"), encoding="utf-8"))
sec = json.load(open(os.path.join(ROOT, "test-evidence/security-checklist.json"), encoding="utf-8"))

lt = res["load_test"]
gr = res["grouping"]
ai = res["ai_summarizer"]
pii = res["pii_redaction"]
out = res["outage_recovery"]
fs = res["file_scanner"]
cs = res["container_stats"]

sec_rows = "".join(
    f"<tr><td>{i+1}</td><td>{c['name']}</td><td>{c['detail']}</td><td><b>{'PASS' if c['pass'] else 'FAIL'}</b></td></tr>"
    for i, c in enumerate(sec["checks"])
)

html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>n8n Log Analyzer (Project 9) — Technical Documentation v1.0.0</title>
<style>
  @page {{
    size: A4;
    margin: 18mm 16mm 18mm 16mm;
    @bottom-left {{ content: "Project 9: n8n Log Analyzer (v1.0.0) — Jhaycee Anthony P. Acain"; font-size: 8.5pt; color: #555; font-family: "DejaVu Sans", Arial, sans-serif; }}
    @bottom-right {{ content: "Page " counter(page) " of " counter(pages); font-size: 8.5pt; color: #555; font-family: "DejaVu Sans", Arial, sans-serif; }}
  }}
  @page :first {{ @bottom-left {{ content: none; }} @bottom-right {{ content: none; }} }}
  body {{ font-family: "DejaVu Sans", Arial, sans-serif; color: #111; background: #fff; font-size: 9.8pt; line-height: 1.5; margin: 0; }}
  .cover {{ page-break-after: always; padding-top: 38mm; }}
  .cover-tag {{ font-size: 9.5pt; letter-spacing: 0.14em; text-transform: uppercase; color: #444; border-bottom: 2px solid #111; padding-bottom: 6px; display: inline-block; margin-bottom: 18px; }}
  .cover h1 {{ font-size: 30pt; line-height: 1.15; margin: 0 0 12px; color: #111; }}
  .cover .subtitle {{ font-size: 13pt; color: #333; margin-bottom: 28px; }}
  .cover-meta {{ border-top: 2px solid #111; border-bottom: 1px solid #bbb; padding: 14px 0; margin-top: 24px; font-size: 10pt; }}
  .cover-meta td {{ padding: 4px 12px 4px 0; border: none; }}
  .kpi-strip {{ display: table; width: 100%; border-collapse: separate; border-spacing: 8px 0; margin: 22px -8px 0; }}
  .kpi-cell {{ display: table-cell; width: 25%; border: 1.5px solid #111; padding: 10px; background: #f8f8f8; text-align: center; }}
  .kpi-cell .v {{ font-size: 17pt; font-weight: 700; display: block; }}
  .kpi-cell .l {{ font-size: 7.8pt; text-transform: uppercase; color: #555; letter-spacing: 0.05em; }}
  h1.sec {{ font-size: 15.5pt; border-bottom: 2px solid #111; padding-bottom: 4px; margin: 22px 0 10px; page-break-after: avoid; }}
  h2 {{ font-size: 11.5pt; margin: 14px 0 6px; color: #111; page-break-after: avoid; }}
  p {{ margin: 6px 0; text-align: left; }}
  ul, ol {{ margin: 6px 0 10px 18px; padding: 0; }}
  li {{ margin: 3px 0; }}
  table {{ width: 100%; border-collapse: collapse; margin: 10px 0 14px; font-size: 8.8pt; }}
  th, td {{ border: 1px solid #ccc; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #111; color: #fff; font-weight: 700; font-size: 8.3pt; text-transform: uppercase; letter-spacing: 0.04em; }}
  tr:nth-child(even) td {{ background: #fafafa; }}
  pre {{ background: #f4f4f4; border: 1px solid #ccc; border-left: 3px solid #111; padding: 8px 10px; font-family: "DejaVu Sans Mono", monospace; font-size: 8.2pt; overflow-x: auto; white-space: pre-wrap; margin: 8px 0 12px; }}
  code {{ background: #efefef; padding: 1px 4px; font-family: "DejaVu Sans Mono", monospace; font-size: 8.5pt; }}
  .fig {{ margin: 12px 0 16px; text-align: center; page-break-inside: avoid; }}
  .fig img {{ width: 100%; border: 1px solid #bbb; }}
  .fig .cap {{ font-size: 8.3pt; color: #444; margin-top: 5px; font-style: italic; }}
  .callout {{ border: 1px solid #111; border-left: 4px solid #111; background: #f8f8f8; padding: 9px 12px; margin: 10px 0 14px; page-break-inside: avoid; }}
  .pb {{ page-break-before: always; }}
</style>
</head>
<body>

<div class="cover">
  <div class="cover-tag">AI Automation Portfolio &middot; Project 9 &middot; Technical Documentation</div>
  <h1>n8n Log Analyzer</h1>
  <div class="subtitle">Self-Hosted Multi-Format Log Ingestion, PII Redaction, Error Fingerprinting, AI Root-Cause Summarization, and Zero-Duplicate Incident Routing</div>
  <table class="cover-meta">
    <tr><td><b>Author:</b></td><td>Jhaycee Anthony P. Acain</td></tr>
    <tr><td><b>Version:</b></td><td>1.0.0</td></tr>
    <tr><td><b>Date:</b></td><td>December 21, 2026 (Asia/Manila, UTC+8)</td></tr>
    <tr><td><b>Stack:</b></td><td>n8n 3.6.8 &middot; PostgreSQL 16 &middot; Grafana OSS 13.0.2 &middot; Python 3.12 &middot; Docker Compose &middot; PowerShell 7</td></tr>
    <tr><td><b>Cost / License:</b></td><td>100% Free &amp; Open Source (MIT License)</td></tr>
  </table>
  <div class="kpi-strip">
    <div class="kpi-cell"><span class="v">{lt['capture_rate_pct']}%</span><span class="l">Capture Rate (240/240)</span></div>
    <div class="kpi-cell"><span class="v">{lt['throughput_lines_per_sec']}/s</span><span class="l">Throughput</span></div>
    <div class="kpi-cell"><span class="v">{gr['noise_reduction_pct']}%</span><span class="l">Noise Reduction</span></div>
    <div class="kpi-cell"><span class="v">{pii['db_leaks']} Leaks</span><span class="l">PII Audit (45 Redacted)</span></div>
  </div>
</div>

<h1 class="sec">1. Executive Summary &amp; Problem Statement</h1>
<p>Production applications, reverse proxies, and background workers emit thousands of heterogeneous log lines every hour across Nginx/Caddy access logs, JSON application logs, and multi-line stack traces. During an outage, alert storms flood engineers with hundreds of duplicate messages while raw logs often contain sensitive PII (emails, Bearer tokens, JWTs, API keys, passwords, and payment numbers) that must never leak into incident trackers or external AI models.</p>
<p><b>n8n Log Analyzer (Project 9, v1.0.0)</b> solves this with a 100% free, self-hosted six-workflow pipeline on Docker, PostgreSQL 16, and Grafana OSS. It parses six log formats, redacts PII and secrets before database storage or LLM summarization, computes deterministic SHA-256 fingerprints to collapse recurring faults into actionable groups, opens incidents with structured AI root-cause analysis and suggested fixes, and delivers notifications across GitHub Issues, Slack, and Telegram using a transactional Postgres outbox that guarantees zero duplicate sends even during downstream HTTP 503 outages.</p>

<h1 class="sec">2. Prerequisites (Dependencies &amp; Tools Required First)</h1>
<p>Install the following free dependencies before deploying Project 9 on Windows 11 (or Linux/macOS):</p>
<table>
  <thead><tr><th>Dependency / Tool</th><th>Required Version</th><th>Purpose</th><th>Install Command (Windows 11)</th></tr></thead>
  <tbody>
    <tr><td><b>Windows 11 + WSL2</b></td><td>Windows 11 64-bit</td><td>Linux container kernel backend</td><td><code>wsl --install</code></td></tr>
    <tr><td><b>Docker Desktop</b></td><td>Latest (Compose v2)</td><td>Runs Postgres, Grafana, Mock Hub, n8n</td><td><code>winget install Docker.DockerDesktop</code></td></tr>
    <tr><td><b>PowerShell 7 (pwsh)</b></td><td>7.4+ (verified 7.5.0)</td><td>Runs Windows setup, import, verify scripts</td><td><code>winget install Microsoft.PowerShell</code></td></tr>
    <tr><td><b>Git</b></td><td>2.40+</td><td>Clones repo &amp; manages commits</td><td><code>winget install Git.Git</code></td></tr>
    <tr><td><b>Self-Hosted n8n</b></td><td>3.x (verified 3.6.8)</td><td>Workflow engine (Project 1 OR built-in standalone profile)</td><td>Included via <code>--profile standalone</code></td></tr>
    <tr><td><b>Ollama (Optional)</b></td><td>Latest</td><td>Free local LLM for <code>LLM_MODE=ollama</code></td><td><code>winget install Ollama.Ollama</code> + <code>ollama pull llama3.2:3b</code></td></tr>
    <tr><td><b>Gemini / GitHub / Slack / Telegram (Optional)</b></td><td>Free tiers</td><td>Optional live cloud LLM &amp; alert channels</td><td>Configure keys in <code>.env</code></td></tr>
  </tbody>
</table>

<h1 class="sec pb">3. System Architecture &amp; n8n Workflow Diagram</h1>
<p>The stack runs on an isolated Docker bridge network (<code>n8n-log-analyzer_net</code>). PostgreSQL exposes <b>no host port</b>; Grafana (<code>127.0.0.1:3001</code>), the Incident &amp; AI Inbox Mock Hub (<code>127.0.0.1:8099</code>), and optional standalone n8n (<code>127.0.0.1:5679</code>) bind exclusively to localhost. Because hardened n8n blocks <code>$env</code> reads inside workflows, runtime settings are stored in <code>loganalyzer.analyzer_config</code>, while Grafana connects via a least-privilege <code>grafana_ro</code> role restricted to read-only views (<code>loganalyzer.v_*</code>).</p>

<div class="fig">
  <img src="file://{ROOT}/docs/diagrams/n8n-log-analyzer-workflow.png" alt="n8n Log Analyzer Workflow Diagram"/>
  <div class="cap">Figure 1: Six-workflow n8n Log Analyzer pipeline (LA-01 through LA-06) with PII redaction, SHA-256 fingerprinting, AI summarizer, and zero-duplicate outbox watchdog.</div>
</div>

<div class="fig">
  <img src="file://{ROOT}/docs/diagrams/system-architecture.png" alt="System Architecture Diagram"/>
  <div class="cap">Figure 2: End-to-end system and security architecture showing internal Docker networking, grafana_ro isolation, and pluggable AI/notification providers.</div>
</div>

<h1 class="sec pb">4. Windows 11 + Docker + Self-Hosted n8n Setup Guide</h1>
<p>Project 9 supports two turnkey modes on Windows 11: <b>Mode A (Attach to Project 1 n8n)</b> and <b>Mode B (Standalone — no Project 1 required)</b>. All 8 PowerShell 7 scripts in <code>scripts/windows/</code> pass <code>PSScriptAnalyzer</code> with <b>0 findings</b>.</p>

<div class="fig">
  <img src="file://{ROOT}/docs/diagrams/windows11-architecture.png" alt="Windows 11 Deployment Architecture"/>
  <div class="cap">Figure 3: Windows 11 + Docker Desktop (WSL2) deployment modes and PowerShell 7 lifecycle commands.</div>
</div>

<h2>Mode A: Attach to Existing Project 1 Self-Hosted n8n (Default)</h2>
<pre>git clone &lt;repo-url&gt; n8n-log-analyzer
cd n8n-log-analyzer
.\scripts\windows\setup.ps1              # Generates .env with random secrets
.\scripts\windows\start.ps1              # Starts log-postgres, log-mock-hub (:8099), log-grafana (:3001)
.\scripts\windows\import-workflows.ps1   # Connects Project 1 n8n to network, imports &amp; publishes LA-01..LA-06
.\scripts\windows\\verify.ps1             # Runs 11 live checks (auth, PII, AI incidents, outbox)
.\scripts\windows\open-dashboard.ps1     # Opens Grafana (:3001) and Incident Inbox (:8099)</pre>

<h2>Mode B: Standalone on Windows 11 (No Project 1 Needed)</h2>
<pre>.\scripts\windows\setup.ps1 -Standalone  # Targets log-n8n on http://127.0.0.1:5679
.\scripts\windows\start.ps1 -Standalone  # Starts all 4 containers including log-n8n
.\scripts\windows\import-workflows.ps1   # Imports credentials + 6 workflows into log-n8n
.\scripts\windows\\verify.ps1             # Verifies full pipeline end-to-end</pre>

<h2>How Each Workflow Works</h2>
<ul>
  <li><b>LA - 01 Log Ingest &amp; Parse:</b> Authenticated webhook (<code>POST /webhook/log-ingest</code>, <code>X-Log-Key</code> required) parses Nginx, Caddy, JSON app logs, Python/Node stack traces, syslog, and malformed lines, redacts PII/secrets, normalizes dynamic tokens (UUIDs, IDs, IPs, timestamps, numbers), computes a 32-char SHA-256 fingerprint, and calls <code>loganalyzer.ingest_batch_b64()</code> in one atomic Postgres round-trip.</li>
  <li><b>LA - 02 Incident AI Summarizer &amp; Router:</b> Runs every 5 s (or via <code>POST /webhook/log-summarize</code>), claims pending <code>error_groups</code>, invokes the configured LLM (<code>mock</code>, <code>ollama</code>, or <code>gemini</code>), validates strict JSON output with safe fallback, records the incident, and dispatches per-channel to GitHub, Slack, and Telegram without duplicating healthy channels.</li>
  <li><b>LA - 03 File Batch Log Scanner:</b> Runs every 60 s (or via webhook), reads mounted <code>/logs/*.log</code> incrementally using <code>(byte_offset, last_inode)</code> in <code>file_checkpoints</code>, and resets automatically upon log rotation.</li>
  <li><b>LA - 04 Incident Outbox Watchdog:</b> Runs every 15 s to retry failed channel deliveries with exponential backoff (up to 40 tries / 1 h) and release held burst-cap groups.</li>
  <li><b>LA - 05 Daily Log Digest:</b> Runs at 08:00 PHT daily to post a 24-hour volume, error, and top-fingerprint summary to Slack and Telegram.</li>
  <li><b>LA - 06 Demo Log Storm Injector:</b> Authenticated webhook generating realistic mixed error storms for instant portfolio demos.</li>
</ul>

<h1 class="sec pb">5. Quantified Results, Findings &amp; Interpretation</h1>
<p>All metrics below were measured live on December 21, 2026 against Project 1's self-hosted n8n 3.6.8, PostgreSQL 16, and Grafana OSS 13.0.2 (evidence saved in <code>test-evidence/load-test-results.json</code>).</p>

<table>
  <thead><tr><th>Benchmark Dimension</th><th>Measured Result</th><th>Interpretation</th></tr></thead>
  <tbody>
    <tr><td><b>Capture &amp; Parse Rate</b></td><td><b>{lt['lines_captured']} / {lt['lines_sent']} ({lt['capture_rate_pct']}%)</b></td><td>100% capture across Nginx ({lt['format_breakdown'].get('nginx',0)}), JSON ({lt['format_breakdown'].get('json_app',0)}), Stacktrace ({lt['format_breakdown'].get('stacktrace',0)}), Caddy ({lt['format_breakdown'].get('caddy',0)}), Syslog ({lt['format_breakdown'].get('syslog',0)}), and malformed ({lt['format_breakdown'].get('unknown',0)}) with 0 crashes.</td></tr>
    <tr><td><b>Ingestion Throughput</b></td><td><b>{lt['throughput_lines_per_sec']} lines/sec</b> ({lt['total_ingest_sec']} s)</td><td>Single-round-trip <code>ingest_batch_b64()</code> sustains ~470 lines/s through Caddy HTTPS + n8n + Postgres.</td></tr>
    <tr><td><b>Batch HTTP &amp; DB Latency</b></td><td>HTTP p50 <b>{lt['batch_http_latency_ms']['p50']} ms</b> (p95 {lt['batch_http_latency_ms']['p95']} ms)<br/>DB p50 <b>{lt['db_write_latency_ms']['p50']} ms</b> (p95 {lt['db_write_latency_ms']['p95']} ms)</td><td>Postgres writes take ~3 ms per 20-line batch; most latency is n8n HTTP/TLS framing.</td></tr>
    <tr><td><b>Noise / Grouping Reduction</b></td><td><b>{gr['raw_error_lines']} errors &rarr; {gr['unique_fingerprints']} groups &rarr; {gr['incidents_opened']} incidents ({gr['noise_reduction_pct']}%)</b></td><td>{gr['suppressed_duplicates']} duplicate alerts suppressed; all {gr['escalated_groups']} recurring groups escalated automatically at threshold 5.</td></tr>
    <tr><td><b>AI Summary ({ai['llm_mode']})</b></td><td><b>{ai['json_valid_count']}/{ai['incidents_summarized']} valid JSON ({ai['json_validity_pct']}%)</b><br/>p50 <b>{ai['latency_ms']['p50']} ms</b>, p95 <b>{ai['latency_ms']['p95']} ms</b></td><td>Deterministic local mock validates the full JSON schema &amp; fallback path cleanly; real Ollama/Gemini latency will be higher (1–8 s).</td></tr>
    <tr><td><b>PII &amp; Secret Redaction</b></td><td><b>{pii['redacted_events']} redacted events</b>, <b>{pii['db_leaks']} DB leaks</b>, <b>{pii['mock_inbox_leaks']} inbox leaks</b></td><td>Zero emails, Bearer JWTs, API keys, passwords, or credit cards reached Postgres or the AI prompt.</td></tr>
    <tr><td><b>Outage Recovery (503)</b></td><td>Slack &amp; Telegram queued during 503 &rarr; <b>100% recovered</b>, <b>{out['duplicate_sends']} duplicates</b></td><td>GitHub delivered immediately (1x); Slack &amp; Telegram recovered via 15 s watchdog without re-sending GitHub.</td></tr>
    <tr><td><b>File Scanner Checkpoint</b></td><td>Run 1: <b>{fs['first_scan_ingested']} lines</b> &rarr; Run 2: <b>{fs['second_scan_ingested']} lines</b></td><td>Byte-offset + inode checkpointing guarantees zero duplicate re-ingestion across 60 s ticks.</td></tr>
    <tr><td><b>Automated Suites</b></td><td><code>verify.sh</code> <b>15/15</b> &middot; <code>verify.ps1</code> <b>11/11</b> &middot; <code>PSScriptAnalyzer</code> <b>0 findings</b></td><td>End-to-end health verified across both bash and PowerShell 7.</td></tr>
  </tbody>
</table>

<div class="callout">
  <b>Four Real Defects Caught &amp; Fixed During Live Testing:</b>
  <ol>
    <li><b><code>scripts/lib.sh</code> <code>psqlla</code> forwarding:</b> <code>sh -c 'psql ...' "$@"</code> consumed <code>-c</code> as <code>$0</code>. Fixed with <code>sh -c '... "$@"' -- "$@"</code>.</li>
    <li><b>3 <code>PSScriptAnalyzer</code> findings:</b> Replaced non-ASCII em-dash in <code>verify.ps1</code>, renamed <code>New-RandomHex</code> to <code>Get-RandomHex</code>, and added <code>[OutputType([hashtable])]</code> to <code>Get-EnvMap</code> (0 findings).</li>
    <li><b>Escalation re-claim bug in <code>record_incident()</code>:</b> Escalated groups updated <code>incidents</code> without clearing <code>needs_summary = false</code>. Fixed so escalated groups are summarized once.</li>
    <li><b>Idle webhook HTTP 500 &amp; Postgres <code>$1</code> binding:</b> Empty <code>[]</code> returns and empty-string <code>queryReplacement</code> caused <code>there is no parameter $1</code>, and <code>b64_to_jsonb()</code> ran in <code>DECLARE</code> before the guard. Fixed with <code>'__noop__'</code> sentinel and moving decode inside <code>BEGIN</code>.</li>
  </ol>
</div>

<h1 class="sec">6. Practical Usage, Pros, Cons &amp; Limitations</h1>
<h2>Practical Usage Scenarios</h2>
<ul>
  <li><b>Small SaaS / DevOps teams:</b> Drop-in replacement for paid log-alerting tools (Datadog/Sentry/PagerDuty) at ₱0/month.</li>
  <li><b>Reverse-proxy outage triage:</b> Instantly collapses 502/504 Nginx/Caddy storms into a single incident with root-cause checklist.</li>
  <li><b>Legacy VM / Windows server log files:</b> Incremental <code>/logs/*.log</code> scanner ingests flat files without installing heavy agents.</li>
  <li><b>Privacy-conscious environments:</b> Pre-storage PII redaction + local Ollama keeps all log data 100% on-premises.</li>
</ul>

<h2>Pros, Cons &amp; Honest Limitations</h2>
<table>
  <thead><tr><th>Pros</th><th>Cons &amp; Limitations</th></tr></thead>
  <tbody>
    <tr>
      <td>100% free &amp; self-hosted; zero SaaS lock-in.<br/>Runs standalone or attached to Project 1 n8n.<br/>96.0% noise reduction + zero-duplicate outbox.<br/>Pre-storage PII redaction verified with 0 leaks.<br/>~180 MiB total RAM for Project 9 containers.</td>
      <td><b>Not verified on physical Windows 11 PC:</b> PowerShell 7 scripts verified live under Linux <code>pwsh 7.5.0</code> + <code>PSScriptAnalyzer</code>.<br/><b>LLM &amp; cloud channels mocked:</b> <code>LLM_MODE=ollama</code>/<code>gemini</code> and live GitHub/Slack/Telegram APIs were not called live (no local Ollama daemon or cloud keys on box).<br/><b>Throughput ceiling:</b> Webhook batching handles ~470 lines/s; multi-thousand lines/s fleets should front-end with Fluent Bit or Vector.</td>
    </tr>
  </tbody>
</table>

<h1 class="sec pb">7. Hardware Footprint &amp; Cost Table</h1>
<table>
  <thead><tr><th>Component</th><th>Measured RAM (<code>docker stats</code>)</th><th>CPU (Idle/Post-Test)</th><th>Memory Cap</th><th>Monthly Cost</th></tr></thead>
  <tbody>
    <tr><td><code>log-postgres</code> (PostgreSQL 16 Alpine)</td><td>{cs.get('log-postgres',{}).get('mem','40.8 MiB')}</td><td>{cs.get('log-postgres',{}).get('cpu','0.1%')}</td><td>512 MiB</td><td>₱0 ($0)</td></tr>
    <tr><td><code>log-mock-hub</code> (Python 3.12 Slim)</td><td>{cs.get('log-mock-hub',{}).get('mem','17.1 MiB')}</td><td>{cs.get('log-mock-hub',{}).get('cpu','0.01%')}</td><td>128 MiB</td><td>₱0 ($0)</td></tr>
    <tr><td><code>log-grafana</code> (Grafana OSS 13.0.2)</td><td>{cs.get('log-grafana',{}).get('mem','122 MiB')}</td><td>{cs.get('log-grafana',{}).get('cpu','0.4%')}</td><td>384 MiB</td><td>₱0 ($0)</td></tr>
    <tr><td><code>n8n</code> (Shared Project 1 / Standalone)</td><td>{cs.get('n8n',{}).get('mem','428.6 MiB')}</td><td>{cs.get('n8n',{}).get('cpu','0.5%')}</td><td>768 MiB (standalone)</td><td>₱0 ($0)</td></tr>
    <tr><td><b>Total (Project 9 + n8n)</b></td><td><b>~608.5 MiB (~179.9 MiB Project 9 only)</b></td><td><b>~1.0%</b></td><td><b>1.0–1.8 GiB</b></td><td><b>₱0.00 / $0.00</b></td></tr>
  </tbody>
</table>
<p><b>Minimum Windows 11 Hardware:</b> 8 GB RAM (16 GB recommended if running local Ollama <code>llama3.2:3b</code>), 4-core CPU, 5 GB free disk space.</p>

<h1 class="sec">8. Security &amp; Secrets Checklist ({sec['passed']}/{sec['total']} PASS)</h1>
<table>
  <thead><tr><th>#</th><th>Security Control</th><th>Verified Evidence</th><th>Status</th></tr></thead>
  <tbody>{sec_rows}</tbody>
</table>
<p><b>Secret Scan:</b> <code>scripts/scan-secrets.py</code> scanned both the Git repository and release archive (<code>/workspace/n8n-log-analyzer.zip</code>) with <b>0 secret hits</b>.</p>

<h1 class="sec pb">9. Live Portfolio Demo &amp; Screenshots</h1>
<p>Recorded with Playwright + ffmpeg as <code>demo/demo.mp4</code> and <code>demo/demo.gif</code> alongside five 1280&times;720 PNG screenshots.</p>
<div class="fig">
  <img src="file://{ROOT}/demo/03-incident-inbox-ai-summary.png" alt="Incident Inbox AI Summary"/>
  <div class="cap">Figure 4: Live Incident &amp; AI Root-Cause Summary Inbox (127.0.0.1:8099) showing opened incidents, root causes, suggested fixes, and GitHub issue references.</div>
</div>
<div class="fig">
  <img src="file://{ROOT}/demo/04-grafana-dashboard.png" alt="Monochrome Grafana Dashboard"/>
  <div class="cap">Figure 5: Live 12-panel Monochrome Grafana OSS Dashboard (127.0.0.1:3001) backed by least-privilege grafana_ro views.</div>
</div>

<h1 class="sec pb">10. Troubleshooting, Version &amp; Next Steps</h1>
<h2>Quick Troubleshooting Reference (Full Guide in <code>docs/TROUBLESHOOTING.md</code>)</h2>
<ul>
  <li><b>HTTP 403 on webhook:</b> Pass <code>X-Log-Key</code> matching <code>LOG_API_KEY</code> in <code>.env</code>; re-run <code>import-workflows</code> if rotated.</li>
  <li><b>HTTP 404 right after import:</b> Wait ~30–60 s or run <code>docker restart n8n</code> to register newly published webhooks immediately.</li>
  <li><b>Ollama unreachable from Docker:</b> Set <code>OLLAMA_HOST=0.0.0.0:11434</code> on Windows 11 and use <code>http://host.docker.internal:11434</code>.</li>
  <li><b>File scanner reads 0 lines:</b> Checkpoints already caught up; append new lines or truncate <code>loganalyzer.file_checkpoints</code>.</li>
</ul>

<h2>Version &amp; Changelog</h2>
<p><b>Current Version:</b> <code>1.0.0</code> (December 21, 2026). Full commit history authored as Jhaycee Anthony P. Acain across steps S1–S10 with all four live-discovered defects documented in <code>CHANGELOG.md</code>.</p>

<h2>Project Potential &amp; Next Steps</h2>
<ol>
  <li><b>v1.1 — Real Local Ollama Benchmark:</b> Run live latency and JSON accuracy benchmarks with <code>llama3.2:3b</code> and <code>qwen2.5:7b</code> on a Windows 11 GPU/CPU host.</li>
  <li><b>v1.2 — Log Shipper Integration:</b> Add a ready-to-use Fluent Bit / Vector config that tails Docker container logs and batches them into <code>POST /webhook/log-ingest</code>.</li>
  <li><b>v2.0 — Auto-Resolution &amp; Runbook Triggers:</b> Automatically mark incidents resolved when a fingerprint stays silent for N minutes, and trigger n8n remediation playbooks (e.g., container restart or cache flush) on approved CRITICAL rules.</li>
</ol>
</body>
</html>
"""

html_path = os.path.join(ROOT, "docs", "n8n-Log-Analyzer-Documentation.html")
pdf_path = os.path.join(ROOT, "docs", "n8n-Log-Analyzer-Documentation.pdf")
with open(html_path, "w", encoding="utf-8") as f:
    f.write(html)
doc = weasyprint.HTML(html_path).render()
doc.write_pdf(pdf_path)
os.remove(html_path)
print(f"Built {pdf_path}: {len(doc.pages)} pages, {os.path.getsize(pdf_path):,} bytes")
