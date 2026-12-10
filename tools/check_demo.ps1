<#
u-FIR presentation build (P24): self-check on this computer. Prints PASS or FAIL per line. Nothing to type or edit.

    powershell -ExecutionPolicy Bypass -File tools\check_demo.ps1

It checks: packages present; the Department's forms folder; the store (both copies, audit chain and head, review lists, rules
index, name scan); every page of proposal\demo-script-v3.md renders with no exception; both forms generate on the Department's
layout; zero external requests. It does not start or stop the dashboards and does not change the store: page views write
nothing, and the two forms are generated on a temporary copy that is deleted afterwards.
Run tools\run_demo.ps1 first if the store has not been reset since the last rehearsal.
#>
$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$env:UFIR_STORE = "demo2"
$env:UFIR_FEATURES_OFF = "form_intimation48,form_advice"
python --version
if ($LASTEXITCODE -ne 0) { Write-Host "FAIL  Python was not found on the PATH" -ForegroundColor Red; exit 1 }
python tools\check_demo.py
$code = $LASTEXITCODE
if ($code -eq 0) { Write-Host "Self-check passed." -ForegroundColor Green } else { Write-Host "Self-check found a problem: read the FAIL lines above." -ForegroundColor Red }
exit $code
