# Exam readiness: wait for the API, then print green/red lines. Exit 1 if anything is red.
# When .env has MATCHING_MODE=a2a, also checks the A2A Matching Agent card on 8104.
$ErrorActionPreference = "Continue"
$fail = 0
$root = $PSScriptRoot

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

function Write-Line([string] $label, [bool] $ok, [string] $detail) {
    $mark = if ($ok) { "OK" } else { "FAIL" }
    $color = if ($ok) { "Green" } else { "Red" }
    if (-not $ok) { $script:fail++ }
    Write-Host ("{0,-22} {1,-4} {2}" -f $label, $mark, $detail) -ForegroundColor $color
}

function Test-Url([string] $url) {
    try {
        $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5
        return @{ Ok = $true; Status = [int]$response.StatusCode }
    } catch {
        $status = $_.Exception.Response.StatusCode.value__
        if ($status) { return @{ Ok = $true; Status = [int]$status } }
        return @{ Ok = $false; Status = 0 }
    }
}

Write-Host "Waiting for http://127.0.0.1:8000/health …"
$health = $null
$deadline = (Get-Date).AddSeconds(120)
while ((Get-Date) -lt $deadline) {
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 3
        if ($health.ok) { break }
    } catch {
        $health = $null
    }
    Start-Sleep 1
}

if (-not $health -or -not $health.ok) {
    Write-Line "API (8000)" $false "no /health"
    exit 1
}

$deep = $null
try { $deep = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health?deep=true" -TimeoutSec 5 } catch { $deep = $health }

$api = Test-Url "http://127.0.0.1:8000/health"
Write-Line "API (8000)" $api.Ok "HTTP $($api.Status)"

$mcp = @(
    @{ Name = "internships (8101)"; Url = "http://127.0.0.1:8101/mcp" }
    @{ Name = "LEHO (8102)"; Url = "http://127.0.0.1:8102/mcp" }
    @{ Name = "iRail (8103)"; Url = "http://127.0.0.1:8103/mcp" }
)
foreach ($server in $mcp) {
    $hit = Test-Url $server.Url
    Write-Line $server.Name $hit.Ok $(if ($hit.Ok) { "HTTP $($hit.Status)" } else { "not answering" })
}

if ((Get-DotEnvValue "MATCHING_MODE") -eq "a2a") {
    $a2a = Test-Url "http://127.0.0.1:8104/.well-known/agent-card.json"
    Write-Line "A2A matching (8104)" $a2a.Ok $(if ($a2a.Ok) { "HTTP $($a2a.Status)" } else { "not answering" })
}

$front = Test-Url "http://127.0.0.1:5173/"
Write-Line "frontend (5173)" $front.Ok $(if ($front.Ok) { "HTTP $($front.Status)" } else { "not answering" })

$ollamaOk = $false
if ($null -ne $deep.ollama) {
    $ollamaOk = [bool]$deep.ollama
} else {
    try {
        Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 | Out-Null
        $ollamaOk = $true
    } catch {
        $ollamaOk = $false
    }
}
Write-Line "Ollama" $ollamaOk $(if ($ollamaOk) { "up" } else { "not running" })

$provider = [string]$health.active_provider
Write-Line "active provider" ($provider -eq "claude") $provider

$outfitOk = $false
$outfitDetail = "unknown"
try {
    $outfit = Invoke-RestMethod -Uri "http://127.0.0.1:8000/outfit/status" -TimeoutSec 5
    $outfitOk = [bool]$outfit.enabled
    $outfitDetail = if ($outfitOk) { "enabled" } else { "disabled" }
} catch {
    $outfitDetail = "no /outfit/status"
}
Write-Line "outfit" $outfitOk $outfitDetail

$askOk = $false
$askDetail = "request failed"
$elapsed = 0
try {
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    $ask = Invoke-RestMethod -Uri "http://127.0.0.1:8000/ask" -Method POST -ContentType "application/json" -Body '{"question":"Which Python internships fit a Howest student?"}' -TimeoutSec 120
    $timer.Stop()
    $elapsed = [math]::Round($timer.Elapsed.TotalSeconds, 1)
    $askOk = $ask.allowed -eq $true -and [string]$ask.answer
    $askDetail = if ($askOk) { "$elapsed s, allowed" } else { "$elapsed s, blocked or empty" }
} catch {
    $askDetail = $_.Exception.Message
}
Write-Line "/ask" $askOk $askDetail

if ($fail -gt 0) {
    Write-Host "$fail check(s) failed." -ForegroundColor Red
    exit 1
}
Write-Host "All checks passed." -ForegroundColor Green
exit 0
