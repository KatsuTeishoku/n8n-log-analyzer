<#
.SYNOPSIS
Starts the Project 9 (n8n Log Analyzer) Docker Compose stack on Windows 11.
#>
[CmdletBinding()]
param(
    [switch]$Standalone
)
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-ProjectRoot
Push-Location $root
try {
    if (-not (Test-Path (Join-Path $root '.env'))) {
        & (Join-Path $PSScriptRoot 'setup.ps1') -Standalone:$Standalone
    }
    $composeArgs = @('compose')
    if ($Standalone) {
        $composeArgs += @('--profile', 'standalone')
    }
    $composeArgs += @('up', '-d')
    Invoke-DockerCommand -Arguments $composeArgs

    $containers = @('log-postgres', 'log-mock-hub', 'log-grafana')
    if ($Standalone) {
        $containers += 'log-n8n'
    }
    foreach ($c in $containers) {
        for ($i = 0; $i -lt 45; $i++) {
            $st = (Invoke-DockerCommand -Arguments @('inspect', '-f', '{{.State.Health.Status}}', $c) 2>&1) -join ''
            if ($st.Trim() -eq 'healthy') {
                Write-Output "[OK] $c is healthy"
                break
            }
            Start-Sleep -Seconds 2
        }
    }
} finally {
    Pop-Location
}
