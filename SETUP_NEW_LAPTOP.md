# u-FIR — setting up the presenting laptop (Windows)

For presenting on a laptop other than the one the work was done on. Allow 30 to 45 minutes, most of it copying. Internet is needed once, in step 3; the demo itself runs offline.

**Not yet verified:** these steps and the two PowerShell scripts have not been run on any Windows laptop. Do this the evening before, not on the day.

## 1. Copy three things from the original laptop

Use a USB drive or an approved internal share. The first two are the Department's confidential files: no email, no public link.

| # | From the original laptop | Size | Needed for |
|---|---|---|---|
| 1 | `Desktop\ap-hackathon\` — the whole folder, including the hidden `.git` folder and `data\testdata\` | about 2.5 GB | everything |
| 2 | `Downloads\Datasets for u-FIR\` | small | rebuilding the store or the rules index, if ever needed |
| 3 | `Desktop\Datasets for u-FIR\formats\` | small | forms filled on the Department's own layout |

To save time you may leave these out of item 1: `Claude outputs\`, `data\testdata\_to_delete\`, `data\testdata\ufir_register.db`, `data\testdata\ufir_testdata.db`.
Do **not** leave out: the four `ufir_demo2*` files, `dept_rules.json`, and `ufir_demo.db`, `ufir_demo_frozen.db`, `ufir_demo.insights.db` (the fallback).

## 2. Put them at these places on the presenting laptop

| Item | Put it at | Why there |
|---|---|---|
| `ap-hackathon` | anywhere, for example `Desktop\ap-hackathon` | the scripts find their own folder |
| `Datasets for u-FIR` (item 2) | `Downloads\Datasets for u-FIR` | the code looks there by default |
| `formats` (item 3) | `Desktop\Datasets for u-FIR\formats` | the code looks there by default |

"Downloads" and "Desktop" mean the ones of the Windows user who will present. If OneDrive has moved the Desktop, put `formats` at `Downloads\Datasets for u-FIR\Formats` instead; the code looks there too.

## 3. Install Python and the packages (once, with internet)

1. Install **Python 3.12** from python.org. Tick **"Add python.exe to PATH"** in the installer.
2. Open PowerShell in the `ap-hackathon` folder (Shift + right-click the folder → "Open PowerShell window here") and run:

       python --version
       python -m pip install -r requirements.txt openpyxl

   The first line must print 3.12 or later. The second takes a few minutes.
3. The laptop also needs Microsoft Word (to open the destruction proposal), PowerPoint (the deck) and Edge or Chrome.

## 4. Start and check

    powershell -ExecutionPolicy Bypass -File tools\run_demo.ps1
    powershell -ExecutionPolicy Bypass -File tools\check_demo.ps1

Expected:

- `run_demo.ps1` prints five steps, opens two extra PowerShell windows (leave them open) and then the browser at the HQ overview. It says "audit log starts at entry 148,594".
- `check_demo.ps1` ends with **ALL CHECKS PASSED**. It takes one to two minutes and copies the store once to a temporary folder (about 430 MB free space needed).
- Windows may ask whether Python may use the network. Either answer is fine: everything runs on this laptop only.

Then follow the top section of `proposal\rehearsal-checklist.md` (warm-up, zoom, offline check, two timed runs).

## 5. If something fails

| What you see | Do this |
|---|---|
| "python is not recognized" | Python is not on the PATH. Re-run the installer, choose Modify, tick "Add Python to environment variables". Open a new PowerShell window. |
| "running scripts is disabled on this system" | Use the full command above; `-ExecutionPolicy Bypass` is what allows it. |
| `run_demo.ps1` says the presentation store is not built | `data\testdata\ufir_demo2_frozen.db` was not copied. Copy it (and `ufir_demo2_frozen.insights.db`), or build it: `python -m src.register.demo2 build --xlsx "$env:USERPROFILE\Downloads\Datasets for u-FIR\TESTDATA.xlsx"` (about 3 minutes). |
| FAIL: packages present | Run the `pip install` line of step 3 again and read its last lines. |
| FAIL: Department forms folder NOT found | Item 3 is not at one of the two places in step 2. |
| FAIL: rules index NOT built | `data\testdata\dept_rules.json` was not copied. Copy it, or run `python -m src.rules.build` (needs item 2 in place). |
| FAIL: working copy is ahead of the frozen copy | Run `run_demo.ps1` again; it resets the store. |
| FAIL: a page does not render | Note which page. Close both dashboard windows, run `run_demo.ps1` again, then the check. If it still fails, use the fallback in `proposal\demo-script-v3.md`. |
| Port 8501 or 8502 is busy | `run_demo.ps1` stops whatever holds them. If it cannot, restart the laptop. |
| A terminal asks for an e-mail address (fallback commands only) | Press Enter. |

## 6. After it works

- Do not ask a question or generate a form after the last `run_demo.ps1`, or the entry numbers in the script move.
- `data\testdata\DEMO2_CARD.md` appears after the first run. It names the demo case: for the presenter only.
- When the presentation is over, remove items 2 and 3 and `data\testdata\` from the presenting laptop unless the Department has agreed that it may keep them.
