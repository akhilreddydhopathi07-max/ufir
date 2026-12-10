<#
u-FIR presentation build (P24): start the demo in one step. Nothing to type or edit.

    powershell -ExecutionPolicy Bypass -File tools\run_demo.ps1

What it does, in order:
  1. stops anything already listening on ports 8501 and 8502;
  2. resets the presentation store (data\testdata\ufir_demo2.db := the frozen copy), so the audit log starts at the same entry every time;
  3. makes sure the review lists file and the rules index are there (builds them only if they are missing or out of date);
  4. starts UI v2 on the test data on port 8501 and v1 on synthetic data on port 8502, each in its own window;
  5. opens the browser at the first page of proposal\demo-script-v3.md (HQ overview).
The store is built once with:  python -m src.register.demo2 build --xlsx "<folder>\TESTDATA.xlsx"
The arrest intimation and the letter of advice are switched off for this run: they are not in the script.
#>
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$off = "form_intimation48,form_advice"

function Stop-Port([int]$port) {
  try {
    $ids = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($id in $ids) { if ($id -and $id -ne 0) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue } }
  } catch { }
}

Write-Host "1/5  stopping anything on ports 8501 and 8502"
Stop-Port 8501
Stop-Port 8502
Start-Sleep -Seconds 1

Write-Host "2/5  resetting the presentation store"
python -m src.register.demo2 reset
if ($LASTEXITCODE -ne 0) {
  Write-Host ""
  Write-Host "The presentation store is not built on this computer. Build it once (about 3 minutes):" -ForegroundColor Yellow
  Write-Host '  python -m src.register.demo2 build --xlsx "$env:USERPROFILE\Downloads\Datasets for u-FIR\TESTDATA.xlsx"' -ForegroundColor Yellow
  exit 1
}

Write-Host "3/5  review lists and rules index"
$env:UFIR_STORE = "demo2"
python -c "import sys; from src import service as S; S.select_store(); from src.insights import views as V; sys.exit(0 if V.status().get('ok') else 1)"
if ($LASTEXITCODE -ne 0) { python -m src.insights.build | Out-Null }
if (-not (Test-Path (Join-Path $repo "data\testdata\dept_rules.json"))) {
  python -m src.rules.build | Out-Null
  if ($LASTEXITCODE -ne 0) { Write-Host "     the Department's Act and order PDFs were not found: the rules look-up will use the verified index only" -ForegroundColor Yellow }
}

Write-Host "4/5  starting the two dashboards (two new windows; leave them open)"
$v2 = "Set-Location '$repo'; `$env:UFIR_STORE = 'demo2'; `$env:UFIR_FEATURES_OFF = '$off'; python -m streamlit run src/ui/app_v2.py --server.port 8501 --server.headless true"
$v1 = "Set-Location '$repo'; Remove-Item Env:UFIR_STORE -ErrorAction SilentlyContinue; Remove-Item Env:UFIR_FEATURES_OFF -ErrorAction SilentlyContinue; python -m streamlit run src/ui/app.py --server.port 8502 --server.headless true"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $v2
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $v1

function Wait-Port([int]$port, [int]$seconds) {
  for ($i = 0; $i -lt $seconds; $i++) {
    try {
      $r = Invoke-WebRequest -Uri "http://localhost:$port/_stcore/health" -UseBasicParsing -TimeoutSec 2
      if ($r.StatusCode -eq 200) { return $true }
    } catch { }
    Start-Sleep -Seconds 1
  }
  return $false
}
$ok1 = Wait-Port 8501 120
$ok2 = Wait-Port 8502 120
if (-not $ok1) { Write-Host "UI v2 did not answer on port 8501 within 2 minutes. Look at its window for the error." -ForegroundColor Red; exit 1 }
if (-not $ok2) { Write-Host "v1 (synthetic) did not answer on port 8502. The test-data demo still works; segment 4 would be skipped." -ForegroundColor Yellow }

Write-Host "5/5  opening the first page of the script"
Start-Process "http://localhost:8501/?user=hq&page=overview"
Write-Host ""
Write-Host "Ready. Script: proposal\demo-script-v3.md   Demo card (case id, entry numbers): data\testdata\DEMO2_CARD.md" -ForegroundColor Green
Write-Host "Self-check (does not change the store):  powershell -ExecutionPolicy Bypass -File tools\check_demo.ps1"
