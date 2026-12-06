# Starts LEHO, internships, iRail, the API and the dashboard in one window.
# When .env has MATCHING_MODE=a2a, also starts the A2A Matching Agent on 8104.
# DEMO_MODE skips uvicorn --reload so a killed parent cannot leave a worker on 8000.
# Use -Dev for --reload while coding.
param(
    [switch] $Dev
)

$root = $PSScriptRoot
Set-Location $root
. .\.venv\Scripts\Activate.ps1
$env:DEMO_MODE = "true"

function Get-DotEnvValue([string] $key) {
    $path = Join-Path $root ".env"
    if (-not (Test-Path $path)) { return "" }
    foreach ($line in Get-Content -LiteralPath $path) {
        if ($line -match "^\s*$key\s*=\s*(.*?)\s*$") {
            return ($Matches[1] -replace '\s+#.*$', '').Trim().Trim('"').Trim("'")
        }
    }
    return ""
}

Write-Host "Stopping anything still bound to the exam ports…"
& "$root\stop-all.ps1"
if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) {
    Write-Warning "stop-all.ps1 reported a busy port; starting anyway."
}

New-Item -ItemType Directory -Force logs | Out-Null

$reload = @()
if ($Dev) { $reload = @("--reload") }
$api = (@("uvicorn", "app.main:app") + $reload + @("--app-dir", "backend")) -join " "

$procs = [ordered]@{
    "leho"        = "python mcp_servers/leho/server.py"
    "internships" = "python mcp_servers/internships/server.py"
    "irail"       = "python mcp_servers/irail/server.py"
    "api"         = $api
}
$matchingMode = Get-DotEnvValue "MATCHING_MODE"
if ($matchingMode -eq "a2a") {
    $procs["a2a"] = "python a2a_servers/matching/server.py"
}
foreach ($name in $procs.Keys) {
    Start-Job -Name $name -ScriptBlock {
        param($r, $c)
        Set-Location $r
        . .\.venv\Scripts\Activate.ps1
        $env:DEMO_MODE = "true"
        Invoke-Expression "$c 2>&1"
    } -ArgumentList $root, $procs[$name] | Out-Null
}
Start-Job -Name "frontend" -ScriptBlock {
    param($r)
    Set-Location "$r\frontend"
    npm run dev 2>&1
} -ArgumentList $root | Out-Null

if ($Dev) {
    Write-Host "API uses --reload (-Dev). Ctrl+C stops the log view only. From another window: .\stop-all.ps1"
} else {
    Write-Host "API has no --reload (demo). Ctrl+C stops the log view only. From another window: .\stop-all.ps1"
}

Write-Host "Waiting for health, then running check.ps1…"
& "$root\check.ps1"
$checkCode = $LASTEXITCODE

Write-Host "Running. Streaming job logs. From another window: .\stop-all.ps1"
while ($true) {
    foreach ($j in Get-Job) {
        Receive-Job $j | ForEach-Object { "[$($j.Name)] $_" | Tee-Object -Append "logs\all.log" }
    }
    Start-Sleep 1
}

exit $checkCode
