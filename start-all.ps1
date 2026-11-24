# start-all-onewindow.ps1 - everything in one window, logs prefixed
$root = $PSScriptRoot; Set-Location $root; . .\.venv\Scripts\Activate.ps1
$env:DEMO_MODE = "true"
New-Item -ItemType Directory -Force logs | Out-Null
$procs = @{
  "leho"        = "python mcp_servers/leho/server.py"
  "internships" = "python mcp_servers/internships/server.py"
  "irail"       = "python mcp_servers/irail/server.py"
  "api"         = "uvicorn app.main:app --reload --app-dir backend"
}
foreach ($name in $procs.Keys) {
  Start-Job -Name $name -ScriptBlock { param($r,$c) Set-Location $r; . .\.venv\Scripts\Activate.ps1; $env:DEMO_MODE="true"; Invoke-Expression "$c 2>&1" } -ArgumentList $root,$procs[$name] | Out-Null
}
Start-Job -Name "frontend" -ScriptBlock { param($r) Set-Location "$r\frontend"; npm run dev 2>&1 } -ArgumentList $root | Out-Null
Write-Host "Running. Ctrl+C stops the log view only. From another window: .\stop-all.ps1"
while ($true) {
  foreach ($j in Get-Job) { Receive-Job $j | ForEach-Object { "[$($j.Name)] $_" | Tee-Object -Append "logs\all.log" } }
  Start-Sleep 1
}