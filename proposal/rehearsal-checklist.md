# u-FIR — rehearsal checklist and backup video (11 Dec 2026)

## P24: the presentation build (use this section; the older sections below are the fallback)

**The two commands** (PowerShell, in the repository folder; nothing to type or edit after them):

    powershell -ExecutionPolicy Bypass -File tools\run_demo.ps1
    powershell -ExecutionPolicy Bypass -File tools\check_demo.ps1

- [ ] `git pull`, then confirm the tag: `git describe --tags` shows `demo-safe-p24`.
- [ ] **`tools\run_demo.ps1`**: resets the presentation store (audit head 148,594), checks the review lists and the rules index, starts v2 on port 8501 and v1 (synthetic) on port 8502 in two windows, opens the HQ overview. Leave both windows open.
- [ ] **`tools\check_demo.ps1`**: every line must say PASS. It checks packages, the Department's forms folder, the store and its audit head, every script page, both forms, and that nothing reaches outside the laptop. It does not change the store. **These two scripts have not been run on Windows by us: run both tonight and read every line.**
- [ ] If a line says FAIL, it also says what to do. The two likely ones: the forms folder is not at `Desktop\Datasets for u-FIR\formats` (forms would be "rebuilt", not filled in place), or the working copy is ahead of the frozen copy (run `run_demo.ps1` again).
- [ ] **Warm-up**, after `run_demo.ps1` and before the jury arrives: open every page of `demo-script-v3.md` once, in order, as HQ and as SI Korukonda, and the synthetic case on port 8502. Click nothing that is logged (no Generate, no question). The first open of a page can take several seconds; the second is fast.
- [ ] **Zoom**: 125% (Ctrl and +) on a 1920 × 1080 screen, full screen (F11). The ten page links must still fit on one line along the top; if they do not, use 110%.
- [ ] **Offline map**: switch Wi-Fi off and reload the HQ overview. The hotspot map and the where-next drawing are drawn in the browser from the data, with no tiles. Leave Wi-Fi off for the demo.
- [ ] **Stopwatch, twice**, with `demo-script-v3.md`: 12:30 before questions. Write the two times here: ______ / ______. Run `run_demo.ps1` between the two runs (the four logged actions move the audit head to 148,598).
- [ ] After the last rehearsal: `run_demo.ps1` once more, then `check_demo.ps1`. Do not ask a question or generate a form after that.
- [ ] Word opens the destruction proposal from the Downloads folder without a "protected view" bar hiding the page (click "Enable editing" once tonight on a test file).
- [ ] Print: `proposal\u-FIR_results_at_a_glance.pdf` (the handout), `proposal\demo-script-v3.md`, `proposal\qa-sheet.md`, and `data\testdata\DEMO2_CARD.md` (do not hand out the card: it names the demo case).
- [ ] **Fallback** if the presentation store or v2 fails on the day: the old store with `demo-script-v2-p19.md`. `python -m src.register.demo_store reset`, then `$env:UFIR_STORE = "demo"; python -m src.insights.build; python -m streamlit run src/ui/app_v2.py --server.port 8501`. Entries there are 148,579 to 148,583. Stay on Korukonda. Its numbers on slides 19 to 21 still hold except the audit head.
- [ ] Not in the demo: the arrest intimation and the letter of advice (switched off by `run_demo.ps1`), the source-word flag, the interactive map.

## The day before (10 Dec)

- [ ] `git pull` / confirm the laptop is on commit "P14".
- [ ] Python environment works: `python -m pytest -q` passes (237 tests, about 2.5 minutes).
- [ ] Test store exists: `python -m src.register.demo_store status` shows a frozen and a working copy, 5,098 cases, chain ok.
      If the frozen copy is missing: `python -m src.register.build --xlsx "<Downloads>\Datasets for u-FIR\TESTDATA.xlsx"`, then `python -m src.register.demo_store freeze`.
- [ ] Disk: the four stores in `data/testdata/` take about 1.6 GB. Keep at least 1 GB free (each reset rewrites 424 MB).
- [ ] Laptop check — open every page in a real browser as HQ and as SI Korukonda and note anything broken, slow, unmasked or English-only. **This has not been done yet**: all testing so far was headless.

## UI v2 or v1? (P17)

**Decision rule: present v2 only if it works on the presenting laptop and the full v2 script (`demo-script-v2.md`) has been run twice tonight. Otherwise present v1 (with the P17a speed fixes) and do not show v2.**

- [ ] Start v2 (test data, port 8501): `$env:UFIR_STORE = "demo"; streamlit run src/ui/app_v2.py --server.port 8501`. The synthetic window stays on v1: `streamlit run src/ui/app.py --server.port 8502`.
- [ ] v2 first look, before the two full runs: the six links are along the top (Overview, Hotspots, Cases, Ask u-FIR, Forms, Audit log); the map draws with Wi-Fi off; clicking the box at the left of a hotspot row shows its cases; clicking a case row opens the case; **Preview** opens a dialog; **Generate** shows a toast; the Telugu switch changes every label.
- [ ] v2 run 1 of `demo-script-v2.md` from a freshly reset store: entries 148,579 to 148,583 in order. Time: ____
- [ ] v2 run 2, again from a freshly reset store. Time: ____
- [ ] Fall back to v1 at any time: stop terminal A, `python -m src.register.demo_store reset`, then `$env:UFIR_STORE = "demo"; streamlit run src/ui/app.py --server.port 8501` and follow `demo-script-testdata.md`.
- [ ] Last resort: `git checkout demo-safe-p16` (the state before P17), reset the store, start v1.
- [ ] **Build the review lists before the warm-up (v2 with the P18–P19 pages, `demo-script-v2-p19.md`):** `$env:UFIR_STORE = "demo"; python -m src.insights.build`. About 2 seconds; it only reads the store and writes `data\testdata\ufir_demo.insights.db`. Run it again after any rebuild of the store (a reset does not need it).
- [ ] **Not in the demo (P20):** do not open the arrest intimation (s.48(1)) or the letter of advice, and do not generate any P20 form or case file on the demo store: each generation adds an audit entry after 148,583. If asked about charging practice, lead with the section-level numbers (92.3% against 87.8%, and 89.5% against 82.6% outside duty-paid liquor); never lead with 81.4% against 57.8%.
- [ ] **Stay on Korukonda; do not browse Nuzvid cases** until the P24 store. 13 stored descriptions (7 at Nuzvid, none at Korukonda) still hold a name that the fixed masking removes; the Review lists and Patterns pages already use the fixed masking, the case pages do not yet.
- [ ] **Warm-up (v1 or v2), after the reset and before the jury arrives:** open every demo page once as HQ and as SI Korukonda — page views only: no questions, no forms generated, no decisions, no example-question or suggestion button. Then `python -m src.register.demo_store status` must show `head_seq` 148578 and "0 audit entries ahead of the frozen copy". Checked on 10 Dec on a fresh copy of the demo store: 52 page views in v1 and 44 in v2 (HQ and SI Korukonda, English and Telugu) left the log at 148,578.
- [ ] **Projector zoom:** browser zoom **125%** (Ctrl and +) on a 1920 × 1080 screen, full screen (F11); 100% on a 1366 × 768 screen. In v2 the text inside the clickable tables is under 16 px at 100%. Check from the back of the room that a table row can be read.
- [ ] **`ask=` in the address.** v1: never reload a page whose address contains `ask=` — each load asks the question again and adds an audit entry; type the questions. v2: the question is asked once and then removed from the address, so a reload or the back button does not log it again.
- [ ] Optional test-data screenshots of v2 (stay in `data\testdata\screenshots\v2\`): `powershell -ExecutionPolicy Bypass -File tools\p17_screenshots_v2.ps1`.

## Offline run from a clean store

- [ ] Turn Wi-Fi off.
- [ ] `python -m src.register.demo_store reset` → prints "audit log starts at entry 148,578".
- [ ] Terminal A: `$env:UFIR_STORE = "demo"; streamlit run src/ui/app.py --server.port 8501` (the offline map is the default; nothing to set)
- [ ] Terminal B (new window): `streamlit run src/ui/app.py --server.port 8502` → the banner badge says "SYNTHETIC DATA" and the footer says "Prototype on synthetic data — no real case records used".
- [ ] Port 8501: the banner badge says "DEPARTMENT TEST DATA — accused pseudonymised · personal details masked" and the footer says "Department test data: accused pseudonymised, personal details masked".
- [ ] Run the whole script in `demo-script-testdata.md`, slides included (presenting path: slides 1, 3, 19 → demo → 20, 21, 16). The three questions in segment 3 must be entries 148,579, 148,580 and 148,581; the destruction proposal must be 148,582 and the demo case's FIR 148,583, in that order.
- [ ] **Department forms — before running:** `pip install python-docx`.
- [ ] **Department forms — the formats folder is on the presenting laptop** (and on the backup laptop): `Desktop\Datasets for u-FIR\formats`, or set `$env:UFIR_FORMS_DIR` to where it is. Check: after **Generate the form**, the green line says "the Department's own form, filled in place", not "rebuilt".
- [ ] **Department forms — during the laptop check, open one generated FIR and one destruction proposal in Word** and look at the layout. In the demo only the destruction proposal is opened in Word; the FIR is shown through the in-app preview, because its blanks print in 7 pt type.
- [ ] Legal block order: Korukonda's own charging → the HQ consistency tab → the demo case's suggestion with statute text → "the officer decides; the offence-to-section map awaits the legal cell's validation".
- [ ] **Map:** the interactive map needs internet — with Wi-Fi off it does not draw at all (its scripts are fetched online, not only the background). The **offline map** is the default on both stores and draws the same ranked hotspots with no network; switch it off only if the room has internet (`UFIR_OFFLINE_MAP=0` starts on the interactive map). Slide 19 carries the same picture (`proposal/assets/testdata_ranked_hotspots_top20.png`). Decide now which one you will show.
- [ ] Synthetic segment: the Telugu FIR renders in Telugu script (font present on this laptop).
- [ ] Telugu toggle on the HQ overview shows Telugu labels. Ask a Telugu speaker on the team to read the two new pages once: the labels were written for this round and have not been proofread.

## Timings (stopwatch, twice)

| Segment | Target | Run 1 | Run 2 |
|---|---|---|---|
| 1 Slides 1, 3, 19 | 2:00 | | |
| 2 HQ view | 2:30 | | |
| 3 SI view: questions, Department forms, legal block | 4:15 | | |
| 4 Beyond the register (synthetic, no draft step) | 1:30 | | |
| 5 Trust | 1:30 | | |
| 6 Slides 20, 21, 16 | 2:00 | | |
| Total before questions | 13:45 | | |

If over 13:45, cut in this order: the FIR half of the forms step (keep the destruction proposal); slide 16; the "Cases and seizures" tab in segment 2.

## Reset between rehearsals

1. Stop terminal A (Ctrl+C). The working copy cannot be replaced while the dashboard has it open.
2. `python -m src.register.demo_store reset`
3. Start terminal A again. Entry numbers begin at 148,579 again.

`python -m src.register.demo_store status` tells you at any time how many entries the working copy is ahead of the frozen one.

## Backup laptop

- [ ] Same commit, same Python packages (`pip install -r requirements.txt`).
- [ ] Copy `data/testdata/ufir_demo_frozen.db` by USB stick, not by cloud or email: it is built from confidential data. Then `python -m src.register.demo_store reset` on that laptop.
- [ ] Check the head matches: `status` must show the same entry number (148,578) and the same hash on both laptops.
- [ ] Both dashboards start; run segments 2 and 3 once.
- [ ] Deck on both laptops: `proposal/u-FIR_CittaAI_Presentation_11Dec.pptx` and the PDF.

## On the day

- [ ] Reset the store. Close every other window. Do Not Disturb on.
- [ ] Browser at 100% zoom, full screen; four tabs open in script order.
- [ ] `DEMO_CARD.md` open on the presenter's side only (it names the demo case).
- [ ] Q&A sheet printed.
- [ ] Charger, HDMI adapter, backup video on the desktop.

## Recording the backup video

Record it after a clean rehearsal, from a freshly reset store, so the entry numbers match the script.

1. Reset the store and start both dashboards as above. The offline map is the default and needs no internet; the interactive map needs Wi-Fi on. Record what you plan to show.
2. Windows: press **Win + Alt + R** (Xbox Game Bar) with the browser window focused, or use OBS at 1920 × 1080, 30 fps. Record the browser window only, never the whole desktop.
3. Before recording, check the screen: no other tabs, no notifications, no file explorer showing the Downloads folder or the register's file name.
4. Follow `demo-script-testdata.md` exactly, with narration. Pause two seconds after each click.
5. Stop with **Win + Alt + R**. The file is in `Videos\Captures`.
6. Watch it once end to end. Check: footers readable; no unmasked name, phone or vehicle number on any frame; entry numbers 148,579–148,583 visible.
7. Keep the file on the two laptops and a USB stick only. It shows the Department's test data: do not upload it or commit it.
8. Reset the store again after recording.
