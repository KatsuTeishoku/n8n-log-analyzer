<#
.SYNOPSIS
Sends a mixed batch of sample Nginx, JSON app (with PII), and Python stacktrace logs to the n8n Log Analyzer webhook.
#>
[CmdletBinding()]
param()
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-ProjectRoot
$envMap = Get-EnvMap -Root $root
$baseUrl = ($envMap['N8N_BASE_URL']).TrimEnd('/')
$apiKey = $envMap['LOG_API_KEY']
$nl = [Environment]::NewLine

$payload = @{
    source = 'windows-ps1-sample'
    lines  = @(
        '203.0.113.71 - - [21/Dec/2026:10:00:01 +0800] "POST /api/v1/checkout HTTP/1.1" 502 552 "-" "PowerShell/7.5"'
        '{"ts":"2026-12-21T10:00:02+08:00","level":"ERROR","service":"orders-api","msg":"PostgreSQL connection pool exhausted (user=ps1user@example.com, token=Bearer ps1secret999)"}'
        ("Traceback (most recent call last):" + $nl + '  File "/app/worker/jobs.py", line 142, in process_payment' + $nl + "KeyError: 'totals'")
    )
} | ConvertTo-Json -Depth 4

$headers = @{ 'X-Log-Key' = $apiKey; 'Content-Type' = 'application/json' }
$resp = Invoke-RestMethod -Uri "$baseUrl/webhook/log-ingest" -Method Post -Headers $headers -Body $payload -SkipCertificateCheck
Write-Output "Ingest response: $($resp | ConvertTo-Json -Compress -Depth 6)"

$null = Invoke-RestMethod -Uri "$baseUrl/webhook/log-summarize" -Method Post -Headers $headers -Body '{}' -SkipCertificateCheck
Write-Output 'Triggered AI incident summarizer.'
