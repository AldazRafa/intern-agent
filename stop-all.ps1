# Stops the servers started by start-all.ps1. Ollama is left running.
$ErrorActionPreference = "Stop"

$servers = @(
    @{ Port = 8102; Name = "LEHO" }
    @{ Port = 8101; Name = "internships" }
    @{ Port = 8103; Name = "iRail" }
    @{ Port = 8000; Name = "API" }
    @{ Port = 5173; Name = "frontend" }
)

# A command is one of ours when it is a server from this repo.
# uvicorn.exe and vite.js do not contain the words "uvicorn app.main:app" or "node_modules\vite".
$serverPattern = 'mcp_servers[\\/](leho|internships|irail)[\\/]server\.py|app\.main:app|vite[\\/]bin[\\/]vite\.js|npm run dev|start-all\.ps1'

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

# This window and its parents stay alive, so the script cannot stop itself.
$protected = @{}
$walk = $PID
while ($walk -gt 0 -and -not $protected.ContainsKey($walk)) {
    $protected[$walk] = $true
    $row = Get-ProcessRow $walk
    if (-not $row) { break }
    $walk = [int]$row.ParentProcessId
}

$targets = @{}
foreach ($server in $servers) {
    foreach ($listener in (Get-Listeners $server.Port)) {
        $procId = [int]$listener.OwningProcess
        if ($procId -le 4) { continue }

        $chain = @()
        $seen = @{}
        $current = $procId
        while ($current -gt 4 -and -not $seen.ContainsKey($current)) {
            $seen[$current] = $true
            $row = Get-ProcessRow $current
            if (-not $row) { break }
            $chain += $row
            $current = [int]$row.ParentProcessId
        }

        # The listener can be a worker whose command line does not name the server.
        # Kill the highest parent that is still one of these servers.
        $match = $chain | Where-Object {
            $_.CommandLine -match $serverPattern -and -not $protected.ContainsKey([int]$_.ProcessId)
        } | Select-Object -Last 1
        if (-not $match) { continue }

        $root = [int]$match.ProcessId
        if (-not $targets.ContainsKey($root)) { $targets[$root] = @() }
        $targets[$root] += "$($server.Name) $($server.Port)"
    }
}

if ($targets.Count -eq 0) {
    Write-Host "No InternAgent servers were listening."
} else {
    foreach ($root in @($targets.Keys)) {
        & taskkill.exe /F /T /PID $root | Out-Host
        Write-Host "Stopped $($targets[$root] -join ', ') (pid $root)"
    }
}

Start-Sleep -Seconds 1
foreach ($server in $servers) {
    if ((Get-Listeners $server.Port).Count -gt 0) {
        Write-Host "Still listening: $($server.Name) on $($server.Port)"
    } else {
        Write-Host "$($server.Name) port $($server.Port) is free"
    }
}
