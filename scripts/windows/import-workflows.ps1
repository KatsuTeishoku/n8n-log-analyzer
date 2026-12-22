<#
.SYNOPSIS
Connects the target n8n container to n8n-log-analyzer_net, imports credentials and 6 workflows, and publishes them.
#>
[CmdletBinding()]
param()
. (Join-Path $PSScriptRoot 'common.ps1')

$root = Get-ProjectRoot
$envMap = Get-EnvMap -Root $root
$n8nContainer = if ($envMap.ContainsKey('N8N_CONTAINER')) { $envMap['N8N_CONTAINER'] } else { 'n8n' }
$netName = 'n8n-log-analyzer_net'

$netsJson = (Invoke-DockerCommand -Arguments @('inspect', $n8nContainer, '--format', '{{json .NetworkSettings.Networks}}')) -join ''
if ($netsJson -notmatch [regex]::Escape($netName)) {
    Invoke-DockerCommand -Arguments @('network', 'connect', $netName, $n8nContainer)
    Write-Output "Connected $n8nContainer to $netName"
}

$genDir = Join-Path $root 'workflows\.generated'
if (-not (Test-Path $genDir)) {
    $null = New-Item -ItemType Directory -Path $genDir -Force
}

$creds = @(
    @{
        id   = 'lapgcred00000001'
        name = 'Log Analyzer DB (Project 9)'
        type = 'postgres'
        data = @{
            host                   = 'log-postgres'
            port                   = 5432
            database               = if ($envMap.ContainsKey('LOG_DB')) { $envMap['LOG_DB'] } else { 'loganalyzer' }
            user                   = if ($envMap.ContainsKey('LOG_DB_USER')) { $envMap['LOG_DB_USER'] } else { 'logadmin' }
            password               = $envMap['LOG_DB_PASSWORD']
            ssl                    = 'disable'
            allowUnauthorizedCerts = $false
            sshTunnel              = $false
            maxConnections         = 20
        }
    },
    @{
        id   = 'lahdrcred0000001'
        name = 'Log Analyzer API Key (Project 9)'
        type = 'httpHeaderAuth'
        data = @{
            name  = 'X-Log-Key'
            value = $envMap['LOG_API_KEY']
        }
    }
)
$credPath = Join-Path $genDir 'credentials.json'
Set-Content -Path $credPath -Value ($creds | ConvertTo-Json -Depth 6) -Encoding UTF8

Invoke-DockerCommand -Arguments @('exec', '-u', 'node', $n8nContainer, 'sh', '-c', 'rm -rf /tmp/la-import && mkdir -p /tmp/la-import && chmod 700 /tmp/la-import')
Invoke-DockerCommand -Arguments @('cp', $credPath, "${n8nContainer}:/tmp/la-import/credentials.json")
Invoke-DockerCommand -Arguments @('exec', '-u', 'node', $n8nContainer, 'n8n', 'import:credentials', '--input=/tmp/la-import/credentials.json') | Out-Null
Remove-Item -Path $credPath -Force -ErrorAction SilentlyContinue

$wfFiles = Get-ChildItem -Path (Join-Path $root 'workflows') -Filter '[0-9]*.json' | Sort-Object Name
foreach ($wf in $wfFiles) {
    $wfJson = Get-Content -Path $wf.FullName -Raw | ConvertFrom-Json
    $wfId = $wfJson.id
    Invoke-DockerCommand -Arguments @('cp', $wf.FullName, "${n8nContainer}:/tmp/la-import/$($wf.Name)")
    Invoke-DockerCommand -Arguments @('exec', '-u', 'node', $n8nContainer, 'n8n', 'import:workflow', "--input=/tmp/la-import/$($wf.Name)") | Out-Null
    Invoke-DockerCommand -Arguments @('exec', '-u', 'node', $n8nContainer, 'n8n', 'publish:workflow', "--id=$wfId") | Out-Null
    Write-Output "Imported & published $($wf.Name) (id=$wfId)"
}

Invoke-DockerCommand -Arguments @('exec', '-u', 'node', $n8nContainer, 'rm', '-rf', '/tmp/la-import')

$cfgPairs = @{
    llm_mode           = if ($envMap.ContainsKey('LLM_MODE')) { $envMap['LLM_MODE'] } else { 'mock' }
    ollama_url         = if ($envMap.ContainsKey('OLLAMA_URL')) { $envMap['OLLAMA_URL'] } else { 'http://host.docker.internal:11434' }
    ollama_model       = if ($envMap.ContainsKey('OLLAMA_MODEL')) { $envMap['OLLAMA_MODEL'] } else { 'llama3.2:3b' }
    gemini_api_key     = if ($envMap.ContainsKey('GEMINI_API_KEY')) { $envMap['GEMINI_API_KEY'] } else { '' }
    incident_mode      = if ($envMap.ContainsKey('INCIDENT_MODE')) { $envMap['INCIDENT_MODE'] } else { 'mock' }
    mock_hub_url       = 'http://log-mock-hub:8099'
    file_source_url    = 'http://log-mock-hub:8099'
    dedupe_window_min  = if ($envMap.ContainsKey('DEDUPE_WINDOW_MIN')) { $envMap['DEDUPE_WINDOW_MIN'] } else { '15' }
    burst_cap          = if ($envMap.ContainsKey('BURST_CAP')) { $envMap['BURST_CAP'] } else { '10' }
    escalate_threshold = if ($envMap.ContainsKey('ESCALATE_THRESHOLD')) { $envMap['ESCALATE_THRESHOLD'] } else { '5' }
    log_api_key        = $envMap['LOG_API_KEY']
}
foreach ($k in $cfgPairs.Keys) {
    $val = ($cfgPairs[$k] -replace "'", "''")
    $null = Invoke-PsqlQuery -Sql "INSERT INTO loganalyzer.analyzer_config(key,value,updated_at) VALUES ('$k','$val',now()) ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, updated_at=now();"
}
Write-Output 'Synced .env configuration into loganalyzer.analyzer_config.'
