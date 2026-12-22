<#
.SYNOPSIS
Stops the Project 9 (n8n Log Analyzer) Docker Compose stack cleanly.
#>
[CmdletBinding()]
param(
    [switch]$RemoveVolumes
)
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-ProjectRoot
Push-Location $root
try {
    $composeArgs = @('compose', '--profile', 'standalone', 'down')
    if ($RemoveVolumes) {
        $composeArgs += '-v'
    }
    Invoke-DockerCommand -Arguments $composeArgs
    Write-Output 'Stopped n8n Log Analyzer stack.'
} finally {
    Pop-Location
}
