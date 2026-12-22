<#
.SYNOPSIS
Shared helpers for Project 9 (n8n Log Analyzer) Windows 11 PowerShell 7 scripts.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-ProjectRoot {
    [CmdletBinding()]
    param()
    return (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
}

function Get-EnvMap {
    [CmdletBinding()]
    [OutputType([hashtable])]
    param(
        [string]$Root = (Get-ProjectRoot)
    )
    $envPath = Join-Path $Root '.env'
    if (-not (Test-Path $envPath)) {
        throw "Missing .env at $envPath. Run scripts/windows/setup.ps1 first."
    }
    $map = @{}
    foreach ($line in (Get-Content -Path $envPath -Encoding UTF8)) {
        $trimmed = $line.Trim()
        if ($trimmed -and -not $trimmed.StartsWith('#') -and $trimmed.Contains('=')) {
            $idx = $trimmed.IndexOf('=')
            $k = $trimmed.Substring(0, $idx).Trim()
            $v = $trimmed.Substring($idx + 1).Trim()
            $map[$k] = $v
        }
    }
    return $map
}

function Invoke-DockerCommand {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments
    )
    $useSudo = $false
    if ($IsLinux) {
        $null = & docker info 2>&1
        if ($LASTEXITCODE -ne 0) {
            $useSudo = $true
        }
    }
    if ($useSudo) {
        & sudo docker @Arguments
    } else {
        & docker @Arguments
    }
}

function Invoke-PsqlQuery {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Sql
    )
    $out = Invoke-DockerCommand -Arguments @(
        'exec', '-i', 'log-postgres', 'sh', '-c',
        'psql -v ON_ERROR_STOP=1 -X -q -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "$1"',
        '--', $Sql
    )
    return ($out -join [Environment]::NewLine).Trim()
}

function Get-RandomHex {
    [CmdletBinding()]
    param(
        [int]$ByteCount = 16
    )
    $bytes = [byte[]]::new($ByteCount)
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return ([System.BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
}
