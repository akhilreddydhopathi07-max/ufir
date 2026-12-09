<#
P15: screenshots of every demo page with Edge headless, saved under data\testdata\screenshots\<Label>\ (git-ignored).
Test-data screens never leave this folder. Nothing is uploaded; Edge only opens http://localhost.

Before running, start both dashboards from the repo folder (see proposal\demo-script-testdata.md):
  Terminal A:  $env:UFIR_STORE = "demo"; streamlit run src/ui/app.py --server.port 8501
  Terminal B:  streamlit run src/ui/app.py --server.port 8502

  "after"  (current code):   powershell -ExecutionPolicy Bypass -File tools\p15_screenshots.ps1 -Label after
  "before" (the safe tag):   stop both dashboards, git checkout demo-safe, start them again, run with -Label before,
                             then stop them, git checkout main, start them again.

The demo case id is read from data\testdata\DEMO_CARD.md; pass -Case <id> to override.
Opening pages writes "viewed" rows to the audit log, so reset the demo store afterwards:
  python -m src.register.demo_store reset
#>
param(
  [ValidateSet("before", "after")] [string]$Label = "after",
  [string]$Case = "",
  [string]$Station = "si_krk",
  [int]$WaitMs = 20000
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$out = Join-Path $repo "data\testdata\screenshots\$Label"
New-Item -ItemType Directory -Force -Path $out | Out-Null

$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") |
  Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw "Microsoft Edge was not found. Install it or edit the path in this script." }

if (-not $Case) {
  $card = Join-Path $repo "data\testdata\DEMO_CARD.md"
  if (Test-Path $card) {
    $m = Select-String -Path $card -Pattern "[?&]case=([A-Za-z0-9_\-]+)" | Select-Object -First 1
    if ($m) { $Case = $m.Matches[0].Groups[1].Value }
  }
}
if (-not $Case) { throw "No demo case id. Pass -Case <id> (it is in data\testdata\DEMO_CARD.md)." }

$reg = "http://localhost:8501/"
$syn = "http://localhost:8502/"
$q = [uri]::EscapeDataString("how many cases by offence type in 2025")
$pages = [ordered]@{
  "td_hq_overview"       = "$reg`?user=hq&page=overview"
  "td_hq_overview_te"    = "$reg`?user=hq&page=overview&lang=te"
  "td_hq_hotspots"       = "$reg`?user=hq&page=hotspots"
  "td_si_overview"       = "$reg`?user=$Station&page=overview"
  "td_si_case_legal"     = "$reg`?user=$Station&page=case&case=$Case&tab=legal"
  "td_si_case_legal_te"  = "$reg`?user=$Station&page=case&case=$Case&tab=legal&lang=te"
  "td_si_ask"            = "$reg`?user=$Station&page=ask&ask=$q"
  "td_hq_audit"          = "$reg`?user=hq&page=audit"
  "syn_si_case"          = "$syn`?user=si_mtm&page=case&case=MTM_2021_002"
  "syn_si_case_te"       = "$syn`?user=si_mtm&page=case&case=MTM_2021_002&lang=te"
  "syn_hq_hotspots"      = "$syn`?user=hq&page=hotspots"
  "syn_hq_audit"         = "$syn`?user=hq&page=audit"
}

foreach ($name in $pages.Keys) {
  $png = Join-Path $out "$name.png"
  $profile = Join-Path $env:TEMP "ufir_p15_edge_$name"
  $a = @("--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--window-size=1920,1080",
         "--user-data-dir=$profile", "--virtual-time-budget=$WaitMs", "--screenshot=$png", $pages[$name])
  Start-Process -FilePath $edge -ArgumentList $a -Wait -NoNewWindow
  if (Test-Path $png) { Write-Host "saved $png" } else { Write-Warning "no screenshot for $name" }
}
Write-Host ""
Write-Host "Done: $out"
Write-Host "Open the first image. If it shows a blank or half-loaded page, run again with -WaitMs 40000."
Write-Host "Then reset the demo store:  python -m src.register.demo_store reset"
