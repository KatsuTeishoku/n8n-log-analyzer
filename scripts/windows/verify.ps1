<#
.SYNOPSIS
Runs end-to-end live verification of Project 9 (n8n Log Analyzer) from PowerShell 7.
#>
[CmdletBinding()]
param()
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-ProjectRoot
$envMap = Get-EnvMap -Root $root
$n8nContainer = if ($envMap.ContainsKey('N8N_CONTAINER')) { $envMap['N8N_CONTAINER'] } else { 'n8n' }
$baseUrl = ($envMap['N8N_BASE_URL']).TrimEnd('/')
$mockPort = if ($envMap.ContainsKey('MOCK_HOST_PORT')) { $envMap['MOCK_HOST_PORT'] } else { '8099' }
$grafPort = if ($envMap.ContainsKey('GRAFANA_HOST_PORT')) { $envMap['GRAFANA_HOST_PORT'] } else { '3001' }
$apiKey = $envMap['LOG_API_KEY']

$pass = 0
$fail = 0
function Test-Step {
    param([string]$Name, [scriptblock]$Check)
    try {
        $ok = & $Check
        if ($ok) {
            Write-Output "  [PASS] $Name"
            $script:pass++
        } else {
            Write-Output "  [FAIL] $Name"
            $script:fail++
        }
    } catch {
        Write-Output "  [FAIL] $Name ($($_.Exception.Message))"
        $script:fail++
    }
}

Write-Output '=== Project 9: n8n Log Analyzer -- PowerShell 7 Verification ==='

foreach ($c in @('log-postgres', 'log-mock-hub', 'log-grafana', $n8nContainer)) {
    Test-Step "container $c healthy" {
        $st = ((Invoke-DockerCommand -Arguments @('inspect', '-f', '{{.State.Health.Status}}', $c)) -join '').Trim()
        return ($st -eq 'healthy')
    }
}

Test-Step "mock-hub /health (127.0.0.1:$mockPort)" {
    $r = Invoke-RestMethod -Uri "http://127.0.0.1:$mockPort/health" -TimeoutSec 5
    return ($r.ok -eq $true)
}

Test-Step "grafana /api/health (127.0.0.1:$grafPort)" {
    $r = Invoke-RestMethod -Uri "http://127.0.0.1:$grafPort/api/health" -TimeoutSec 5
    return ($r.database -eq 'ok')
}

Test-Step "n8n /healthz ($baseUrl)" {
    $r = Invoke-WebRequest -Uri "$baseUrl/healthz" -SkipCertificateCheck -TimeoutSec 5
    return ($r.StatusCode -eq 200)
}

Test-Step 'webhook rejects missing X-Log-Key (HTTP 403)' {
    $code = 0
    try {
        $null = Invoke-WebRequest -Uri "$baseUrl/webhook/log-ingest" -Method Post -ContentType 'application/json' -Body '{"line":"unauth"}' -SkipCertificateCheck -TimeoutSec 5
    } catch {
        if ($_.Exception.Response) {
            $code = [int]$_.Exception.Response.StatusCode
        }
    }
    return ($code -eq 403)
}

Test-Step 'authenticated ingest + PII redaction' {
    $headers = @{ 'X-Log-Key' = $apiKey; 'Content-Type' = 'application/json' }
    $body = @{
        source = 'verify-ps1'
        lines  = @(
            '{"ts":"2026-12-21T10:05:00+08:00","level":"ERROR","service":"ps1-verify","msg":"DB timeout for secret_ps1@verify.test password=TopSecret99!"}'
        )
    } | ConvertTo-Json -Depth 4
    $resp = Invoke-RestMethod -Uri "$baseUrl/webhook/log-ingest" -Method Post -Headers $headers -Body $body -SkipCertificateCheck -TimeoutSec 10
    $r = if ($resp.result) { $resp.result } else { $resp }
    return ($r.ingested -eq 1 -and $r.redacted_events -eq 1)
}

Test-Step 'zero leaked PII in log_events' {
    $leaks = [int](Invoke-PsqlQuery -Sql "SELECT COUNT(*) FROM loganalyzer.log_events WHERE raw_line ILIKE '%secret_ps1@verify.test%' OR raw_line ILIKE '%TopSecret99%';")
    return ($leaks -eq 0)
}

Test-Step 'AI incidents & outbox deliveries present in Postgres' {
    $inc = [int](Invoke-PsqlQuery -Sql 'SELECT COUNT(*) FROM loganalyzer.incidents;')
    $del = [int](Invoke-PsqlQuery -Sql "SELECT COUNT(*) FROM loganalyzer.incident_outbox WHERE status='delivered';")
    return ($inc -ge 1 -and $del -ge 3)
}

Write-Output "=== PowerShell Verification Summary: PASS=$pass FAIL=$fail ==="
if ($fail -ne 0) { exit 1 }
