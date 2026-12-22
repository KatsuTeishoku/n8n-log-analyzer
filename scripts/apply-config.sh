#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
python3 - <<'PY' | psqlla
env = {}
for line in open(".env", encoding="utf-8"):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        env[k] = v

mapping = {
    "llm_mode": env.get("LLM_MODE", "mock"),
    "ollama_url": env.get("OLLAMA_URL", "http://host.docker.internal:11434"),
    "ollama_model": env.get("OLLAMA_MODEL", "llama3.2:3b"),
    "gemini_api_key": env.get("GEMINI_API_KEY", ""),
    "incident_mode": env.get("INCIDENT_MODE", "mock"),
    "mock_hub_url": "http://log-mock-hub:8099",
    "file_source_url": "http://log-mock-hub:8099",
    "github_repo": env.get("GITHUB_REPO", ""),
    "github_token": env.get("GITHUB_TOKEN", ""),
    "slack_webhook": env.get("SLACK_WEBHOOK", ""),
    "telegram_token": env.get("TELEGRAM_TOKEN", ""),
    "telegram_chat_id": env.get("TELEGRAM_CHAT_ID", ""),
    "dedupe_window_min": env.get("DEDUPE_WINDOW_MIN", "15"),
    "burst_cap": env.get("BURST_CAP", "10"),
    "escalate_threshold": env.get("ESCALATE_THRESHOLD", "5"),
    "log_api_key": env.get("LOG_API_KEY", ""),
}

for k, v in mapping.items():
    k_esc = k.replace("'", "''")
    v_esc = v.replace("'", "''")
    print(f"INSERT INTO loganalyzer.analyzer_config(key, value, updated_at) VALUES ('{k_esc}', '{v_esc}', now()) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now();")
PY
echo "Synced .env settings into loganalyzer.analyzer_config."
