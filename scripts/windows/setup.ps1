<#
.SYNOPSIS
Generates a local .env with cryptographic random secrets for Project 9 (n8n Log Analyzer).
#>
[CmdletBinding()]
param(
    [switch]$Standalone,
    [switch]$Force
)
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-ProjectRoot
$envPath = Join-Path $root '.env'
if ((Test-Path $envPath) -and -not $Force) {
    Write-Output ".env already exists at $envPath. Pass -Force to overwrite."
    exit 0
}

$n8nContainer = if ($Standalone) { 'log-n8n' } else { 'n8n' }
$n8nBaseUrl = if ($Standalone) { 'http://127.0.0.1:5679' } else { 'https://localhost:8443' }

$lines = @(
    "N8N_CONTAINER=$n8nContainer"
    "N8N_BASE_URL=$n8nBaseUrl"
    "STANDALONE_N8N_PORT=5679"
    "STANDALONE_N8N_ENCRYPTION_KEY=$(Get-RandomHex -ByteCount 16)"
    ""
    "LOG_DB=loganalyzer"
    "LOG_DB_USER=logadmin"
    "LOG_DB_PASSWORD=$(Get-RandomHex -ByteCount 16)"
    "GRAFANA_DB_PASSWORD=$(Get-RandomHex -ByteCount 16)"
    ""
    "GRAFANA_HOST_PORT=3001"
    "GRAFANA_ADMIN_PASSWORD=$(Get-RandomHex -ByteCount 12)"
    "GRAFANA_ANONYMOUS=true"
    "MOCK_HOST_PORT=8099"
    ""
    "LOG_API_KEY=$(Get-RandomHex -ByteCount 20)"
    ""
    "LLM_MODE=mock"
    "OLLAMA_URL=http://host.docker.internal:11434"
    "OLLAMA_MODEL=llama3.2:3b"
    "GEMINI_API_KEY="
    ""
    "INCIDENT_MODE=mock"
    "GITHUB_REPO="
    "GITHUB_TOKEN="
    "SLACK_WEBHOOK="
    "TELEGRAM_TOKEN="
    "TELEGRAM_CHAT_ID="
    ""
    "DEDUPE_WINDOW_MIN=15"
    "BURST_CAP=10"
    "ESCALATE_THRESHOLD=5"
)

Set-Content -Path $envPath -Value ($lines -join [Environment]::NewLine) -Encoding UTF8
Write-Output "Created .env at $envPath (mode: $(if ($Standalone) { 'standalone' } else { 'Project 1 attach' }))."
