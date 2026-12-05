# Stops the servers started by start-all.ps1. Ollama is left running.
$ErrorActionPreference = "Continue"
$root = $PSScriptRoot
$rootPattern = [regex]::Escape($root)
$orphanPattern = "spawn_main|uvicorn"

$ports = @(
    @{ Port = 8000; Name = "API" }
    @{ Port = 8101; Name = "internships" }
    @{ Port = 8102; Name = "LEHO" }
    @{ Port = 8103; Name = "iRail" }
    @{ Port = 8104; Name = "A2A matching" }
    @{ Port = 5173; Name = "frontend" }
)

Get-Job -ErrorAction SilentlyContinue | Stop-Job -ErrorAction SilentlyContinue
Get-Job -ErrorAction SilentlyContinue | Remove-Job -Force -ErrorAction SilentlyContinue

function Get-ProcessRow([int] $procId) {
    Get-CimInstance Win32_Process -Filter "ProcessId=$procId" -ErrorAction SilentlyContinue
}

function Get-Listeners([int] $port) {
    try {
        return @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction Stop)
    } catch {
        return @()
    }
}

function Get-Children([int] $parentId) {
    Get-CimInstance Win32_Process -Filter "ParentProcessId=$parentId" -ErrorAction SilentlyContinue
}

$protected = @{}
$walk = $PID
while ($walk -gt 0 -and -not $protected.ContainsKey($walk)) {
    $protected[$walk] = $true
    $row = Get-ProcessRow $walk
    if (-not $row) { break }
    $walk = [int]$row.ParentProcessId
}

$killed = @{}

function Stop-PidTree([int] $procId, [string] $why) {
    if ($procId -le 4 -or $protected.ContainsKey($procId) -or $killed.ContainsKey($procId)) { return }
    foreach ($child in @(Get-Children $procId)) {
        Stop-PidTree ([int]$child.ProcessId) "child of $procId"
    }
    $row = Get-ProcessRow $procId
    $killed[$procId] = $true
    $name = if ($row) { $row.Name } else { "?" }
    $cmd = if ($row -and $row.CommandLine) { $row.CommandLine } else { "" }
    if ($cmd.Length -gt 160) { $cmd = $cmd.Substring(0, 160) + "…" }
    Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    Write-Host "Killed pid $procId $name ($why) $cmd"
}

foreach ($server in $ports) {
    $seen = @{}
    foreach ($listener in (Get-Listeners $server.Port)) {
        $procId = [int]$listener.OwningProcess
        if ($procId -le 4 -or $seen.ContainsKey($procId)) { continue }
        $seen[$procId] = $true
        Stop-PidTree $procId "$($server.Name) $($server.Port)"
    }
}

$python = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^python' })
foreach ($row in $python) {
    $procId = [int]$row.ProcessId
    $parentId = [int]$row.ParentProcessId
    $cmd = [string]$row.CommandLine
    $parentGone = $parentId -le 4 -or -not (Get-ProcessRow $parentId)
    $fromRepo = $cmd -match $rootPattern -or $cmd -match "app\.main:app" -or $cmd -match "mcp_servers"
    $orphan = $cmd -match $orphanPattern
    if ($parentGone -and $fromRepo -and $orphan -and -not $protected.ContainsKey($procId)) {
        Stop-PidTree $procId "orphan spawn_main/uvicorn"
    }
}

if ($killed.Count -eq 0) {
    Write-Host "No InternAgent servers were listening."
}

Start-Sleep -Seconds 1
$busy = $false
foreach ($server in $ports) {
    $left = Get-Listeners $server.Port
    if ($left.Count -gt 0) {
        $busy = $true
        $owners = ($left | ForEach-Object { $_.OwningProcess }) -join ", "
        Write-Warning "$($server.Name) port $($server.Port) is still in use (pid $owners)"
    } else {
        Write-Host "$($server.Name) port $($server.Port) is free"
    }
}
if ($busy) { exit 1 }
