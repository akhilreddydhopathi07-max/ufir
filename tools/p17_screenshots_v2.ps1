<#
P17: screenshots of the UI v2 screens with Edge headless, saved under data\testdata\screenshots\v2\ (git-ignored).
Test-data screens never leave this folder. Edge only opens http://localhost.

Start v2 first (repo folder):   $env:UFIR_STORE = "demo"; streamlit run src/ui/app_v2.py --server.port 8501
Then:                            powershell -ExecutionPolicy Bypass -File tools\p17_screenshots_v2.ps1
The demo case id is read from data\testdata\DEMO_CARD.md; pass -Case <id> to override.
No page here asks a question or generates a form, so the audit log is not changed.
#>
param([string]$Case = "", [string]$Station = "si_krk", [int]$WaitMs = 20000)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$out = Join-Path $repo "data\testdata\screenshots\v2"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") |
  Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw "Microsoft Edge was not found." }
if (-not $Case) {
  $card = Join-Path $repo "data\testdata\DEMO_CARD.md"
  if (Test-Path $card) { $m = Select-String -Path $card -Pattern "[?&]case=([A-Za-z0-9_\-]+)" | Select-Object -First 1; if ($m) { $Case = $m.Matches[0].Groups[1].Value } }
}
if (-not $Case) { throw "No demo case id. Pass -Case <id> (it is in data\testdata\DEMO_CARD.md)." }
$b = "http://localhost:8501/"
$pages = [ordered]@{
  "hq_overview" = "$b`?user=hq"; "hq_hotspots" = "$b`?user=hq&page=hotspots"; "hq_cases" = "$b`?user=hq&page=case"; "hq_audit" = "$b`?user=hq&page=audit"
  "si_overview" = "$b`?user=$Station"; "si_case_sections" = "$b`?user=$Station&page=case&case=$Case&tab=legal"
  "si_case_forms" = "$b`?user=$Station&page=case&case=$Case&tab=draft"; "si_ask" = "$b`?user=$Station&page=ask"; "si_forms" = "$b`?user=$Station&page=forms"
}
foreach ($size in @("1920,1080", "1024,768", "390,844")) {
  foreach ($lang in @("en", "te")) {
    foreach ($name in $pages.Keys) {
      $w = $size.Split(",")[0]
      $png = Join-Path $out "$($name)_$($w)_$lang.png"
      $profile = Join-Path $env:TEMP "ufir_p17_edge_$($name)_$($w)_$lang"
      $url = $pages[$name] + "&lang=$lang"
      $a = @("--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--window-size=$size", "--user-data-dir=$profile", "--virtual-time-budget=$WaitMs", "--screenshot=$png", $url)
      Start-Process -FilePath $edge -ArgumentList $a -Wait -NoNewWindow
      if (Test-Path $png) { Write-Host "saved $png" } else { Write-Warning "no screenshot for $name $size $lang" }
    }
  }
}
Write-Host "Done: $out . If an image is blank or half-loaded, run again with -WaitMs 40000."
