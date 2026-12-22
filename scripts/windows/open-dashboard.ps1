<#
.SYNOPSIS
Opens the monochrome Grafana dashboard and Incident Inbox UI in the default browser.
#>
[CmdletBinding()]
param()
. (Join-Path $PSScriptRoot 'common.ps1')

$envMap = Get-EnvMap
$grafPort = if ($envMap.ContainsKey('GRAFANA_HOST_PORT')) { $envMap['GRAFANA_HOST_PORT'] } else { '3001' }
$mockPort = if ($envMap.ContainsKey('MOCK_HOST_PORT')) { $envMap['MOCK_HOST_PORT'] } else { '8099' }

$grafUrl = "http://127.0.0.1:$grafPort"
$mockUrl = "http://127.0.0.1:$mockPort"
Write-Output "Grafana Dashboard : $grafUrl"
Write-Output "Incident Inbox UI : $mockUrl"
if ($IsWindows) {
    Start-Process $grafUrl
    Start-Process $mockUrl
}
