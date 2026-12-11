<#
u-FIR UI v3: start it in one step.

    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1                  # the presentation store (UFIR_STORE=demo2)
    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1 -Store demo      # another store: demo, or the path of a store file
    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1 -Port 8010 -NoBrowser
    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1 -NewFir         # also show the "New FIR" flow (switch new_fir; its cases go to data\intake\ufir_intake.db)
    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1 -FeaturesOff "form_intimation48,form_advice"   # as run_demo.ps1 does for v2

NOT RUN ON WINDOWS YET. This script was written and read through, but it has not been run on Windows. The same steps (set
UFIR_STORE, start the API with uvicorn, open /app/) were run on Linux only. Run it once before relying on it.

What it does, in order:
  1. sets UFIR_STORE for this window (default demo2);
  2. checks that the built app (web\dist\index.html) is there; Node is NOT needed to run, only to rebuild web\;
  3. starts the API in this window on port 8000 (python -m uvicorn src.api.main:app) and, once it answers, opens
     http://localhost:8000/app/ in the default browser.
What it does NOT do: it never resets, rebuilds or copies any store, and it does not build the review lists. If the review lists
are missing, the pages say so and name the command. It does not touch ports 8501 / 8502 (UI v2 and v1), so it can run beside
tools\run_demo.ps1. Stop it with Ctrl+C in this window.
#>
param(
  [string]$Store = "demo2",
  [int]$Port = 8000,
  [string]$FeaturesOff = "",
  [switch]$NewFir,
  [switch]$NoBrowser
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

if (-not (Test-Path (Join-Path $repo "web\dist\index.html"))) {
  Write-Host "web\dist\index.html is missing. The built app is committed; restore it with: git checkout -- web/dist" -ForegroundColor Red
  exit 1
}
$busy = $null
try { $busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue } catch { }
if ($busy) {
  Write-Host "Port $Port is already in use. Close the program using it, or pass another port: -Port 8010" -ForegroundColor Red
  exit 1
}

$env:UFIR_STORE = $Store
if ($FeaturesOff -ne "") { $env:UFIR_FEATURES_OFF = $FeaturesOff }
if ($NewFir) {
  $env:UFIR_FEATURES_ON = "new_fir"
  Write-Host "New FIR flow is ON. Its own store:"
  python -m src.intake status
  Write-Host "To empty the New FIR store (its cases and its own audit log):  python -m src.intake reset" -ForegroundColor Yellow
}
$url = "http://localhost:$Port/app/"
Write-Host "u-FIR UI v3  |  store: $Store  |  $url"
Write-Host "No store is reset or changed by starting. Stop with Ctrl+C."

if (-not $NoBrowser) {
  # A second, hidden PowerShell waits for the API to answer and then opens the browser; the API itself stays in this window.
  $wait = "for (`$i = 0; `$i -lt 90; `$i++) { try { `$r = Invoke-WebRequest -Uri 'http://localhost:$Port/health' -UseBasicParsing -TimeoutSec 2; if (`$r.StatusCode -eq 200) { Start-Process '$url'; break } } catch { }; Start-Sleep -Seconds 1 }"
  Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", $wait
}

python -m uvicorn src.api.main:app --host 127.0.0.1 --port $Port
