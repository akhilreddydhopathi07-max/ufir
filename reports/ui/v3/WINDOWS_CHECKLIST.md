# UI v3 — ten-minute check on the presenting laptop (Windows)

None of this has been done on Windows yet. Use the presentation store. **Do not** press Generate, Export or the Ask button, and do not open a link containing `ask=`: each would add an audit entry after 148,594. Preview, filters, tiles, paging and "Verify chain" write nothing.

## Start (1 minute)

    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1

- [ ] The window prints the store (`demo2`) and the address, and the browser opens `http://localhost:8000/app/`.
- [ ] If the script fails, note the red line, then start by hand: `$env:UFIR_STORE = "demo2"; python -m uvicorn src.api.main:app --port 8000` and open the address yourself.
- [ ] Press F12, open the **Network** tab, tick "Preserve log". Leave it open for the whole check.

## Sign-in, three users (2 minutes)

For each: the split sign-in page lists the demo users; click the user; the header shows the title; the scope chip under the page title matches.

- [ ] **Commissioner (HQ)** — Home shows five tiles: 5,098 cases · 761,170 litres · 33,304 kg · 230 vehicles · 4,181 / 1,438. District chips and a station select are shown.
- [ ] **A district officer** — only that district's stations in the station select; no district chips.
- [ ] **SI Korukonda** (`?user=si_krk`) — 710 cases; no station filter anywhere.
- [ ] As the SI, type `/app/reports/scorecard?station=` followed by another station's code in the address bar: the own station's scorecard is shown, nothing of the other station.

## Sidebar groups, as HQ (3 minutes)

Open each group and click every item once. On each page: a title, a sentence, tiles or a table, no blank page, no red error text.

- [ ] **Case work** — Cases, Department forms, Ask u-FIR (look only; do not ask).
- [ ] **Review lists** — eight pages. On Pending arrests click a tile (the table filters) and a row (the detail panel opens beside it).
- [ ] **Patterns** — eight pages. Where next: the switch shows villages first, then map cells; the test line is under the switch. Hotspots: the drawing is no taller than about 420 px.
- [ ] **Reports** — Station scorecard: five tiles on one row; "Cases by year" beside "By offence type". Monthly report: preview table only. Weekly digest: 1 · 4 · 1 · 31 for 25–31 Oct 2026.
- [ ] **Trust** — AI components: the statement at the top, 21 components, the chip shows 5. Audit log: "148,594 entries visible to you"; press **Verify chain**: "Chain intact · 148,594 entries checked · 2ecd5bee21ebd94a…".

## One case and one preview, as SI Korukonda (2 minutes)

- [ ] Cases → open the demo case (Cr. No. on `data\testdata\DEMO2_CARD.md`). The five tabs open. Sections shows "Charged in the register" on the right.
- [ ] Tab **Department forms** → **Preview** under the FIR: the dialog shows "62 fields · 15 pre-filled · 40 for the officer · 7 never pre-filled". Press Escape: the dialog closes. **Do not press Generate.**
- [ ] Case work → Department forms → Korukonda, October 2026: "19 I.D. liquor cases · 245 litres", "83 of 126 fields pre-filled". Open the proposal, look, close. **Do not press Generate.**
- [ ] "Back" from the case returns to the list you came from, with its filters.

## Language and theme (1 minute)

- [ ] Click **తెలుగు** in the header: sidebar, titles, tiles and table headers change; nothing is cut off at the laptop's width. Click **English**.
- [ ] Click the moon: dark theme; text stays readable on Home, a table page and a dialog. Click the sun.
- [ ] Zoom to 125% (Ctrl +): five tiles may wrap to two rows below about 1100 px of width; nothing overlaps.
- [ ] Press Tab a few times on any page: a clear outline moves from control to control.

## Network log (1 minute)

- [ ] In the Network tab, type `-domain:localhost` in the filter box. The list must be empty: every request goes to `localhost:8000`.
- [ ] In the **Console** tab there are no red errors. (A 403 line when an SI is refused another station is expected.)

## Afterwards

- [ ] In the Audit log, the newest entry is still **148,594**. If it is higher, something was generated, exported or asked: run `python -m src.register.demo2 reset` before the presentation (or `tools\run_demo.ps1`, which resets).

## If something looks wrong, note down

1. The address in the address bar (copy it whole).
2. The signed-in user, the language and the theme.
3. What you clicked just before, and what you expected.
4. A screenshot of the page (Win + Shift + S). The presentation store is confidential: keep the screenshot on this laptop and do not send it; describe the fault in words instead.
5. Any red line in the Console tab and any red row in the Network tab (the address and the status number only).
6. The last lines in the PowerShell window that runs the API.
7. Browser and version (Edge or Chrome → Settings → About), and the Windows zoom level.
