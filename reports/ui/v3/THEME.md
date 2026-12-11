# UI v3: the app in the landing page's look

Branch `ui-v3-landing`. Not merged into `ui-v3` or `main`.

## Stage B: app restyled to the landing page's design (tag `ui-v3-theme-b`)

Source of the look: `landing/src/input.css` (the `@theme` tokens and the components layer) and the built page. It is ported
into `web/src/theme.css` as plain CSS variables and rules. No Tailwind and no other new dependency in `web/`.

### What changed

| Item | What was done |
|---|---|
| B1 Typeface | Manrope for Latin text and Noto Sans Telugu for Telugu, from `web/src/fonts/` (byte-identical to the landing page's three files), with the landing page's fallback stack. Telugu: no negative letter spacing, body line height 1.75, headings 1.45. |
| B2 Colour | The landing page's tokens: ink `#0A1F38`, body `#44505F`, muted `#56616F`, lines `#E1E6ED` and `#C9D1DC`, control borders `#74808F`, soft background `#F3F6FA`, navy `#12355B` (hover `#0D2A4A`), saffron `#B45309` with tint and line, officer green `#046A38` with tint, suggestion blue `#2457B3` with tint. Focus ring: 3 px suggestion blue on every control. |
| B3 Shapes | Buttons, tabs, chips, tags, selects and inputs are pills; buttons are at least 44 px high. Cards have a 20 px radius (24 px for the sign-in card, the header band and dialogs) and the landing page's soft shadow. |
| B4 Surfaces | Soft page background. The sky wash with its faint 48 px grid is on the sign-in page and in a band behind each page header (`.page-band`), nowhere else. |
| B5 Meaning marks | See the table below. |
| B6 Shell | Top bar (translucent, blurred), language switch and user pill in the landing page's style. The sidebar keeps its structure and items. |
| B7 Sign-in | Redesigned on the sky wash: the brand on the left, the sign-in card on the right, and a link "About u-FIR" back to `/` in the chosen language. Same demo users, same behaviour; `?user=` and `?lang=` still work. |
| B8 Charts | Series are navy (`#1B4A7A`; the selected bar or line `#0A1F38`). Saffron is no longer used for a selected bar. Offence symbols keep their shapes and take navies, blues and greys from the palette. |
| B9 Dark mode | Kept, with colours re-derived from `#0A1F38` (page `#06162A`, cards `#0A1F38`, lines `#1F3A5C`). |

### Meaning marks, on states that already existed

| Mark | Where |
|---|---|
| Dashed blue outline: "AI suggests / for review" | Section suggestions on a register case; match candidates in New FIR step 3 and on the Persons tab of a registered case; the "for review" line on review and pattern pages and on Home; answers on Ask u-FIR |
| Solid green with a tick: the officer decided | "Same person" (the pressed button in step 3, the decision on the Persons tab); facts corrected, added or accepted by an officer (New FIR step 2, the Facts, Sections and Persons tabs of a registered case); life-cycle steps marked done; the "generated" and "exported" lines |
| Saffron: attention only | Review counts on Home; "check this one"; the next pending life-cycle step; alerts; the store, sample and invented-data badges and footer dot; the two "pilot work" notes |

No state and no wording was added for the marks. The tick is drawn by the style sheet.

### Files

- `web/src/theme.css` (rewritten head: fonts, tokens, base, small parts, sign-in; the rest edited rule by rule), `web/src/fonts/` (3 files)
- `web/src/Shell.tsx` (the header band wraps the breadcrumb and page head), `web/src/Login.tsx` (the "About u-FIR" link)
- `web/src/pages/Case.tsx`, `Home.tsx`, `NewFir.tsx`, `RegisteredCase.tsx` (class names for the marks only), `web/src/ui.tsx` (offence symbol colours)
- `web/src/strings/v3.json`, `reports/ui/v3/new_telugu_strings.csv`: one new string, `about_ufir` ("About u-FIR" / "u-FIR గురించి"). 446 strings.
- `web/dist/` rebuilt
- `tools/ui_v3_theme_check.py`, `tools/ui_v3_contrast.py`, `tests/test_ui_v3_theme.py` (6 tests)
- `tools/ui_v3_screenshots3.py`: two stale checks updated (see "Differs")

### What did not change

No wording, number, column, order, route, API, store or behaviour. No screen added or removed. Labels stay 16 px. Offence types
stay ranked bars. Home tiles still switch the charts. `src/ui` (v1, v2) is untouched.

### Checks

- Tests: 394 passed, 4 skipped (388 plus the 6 in `tests/test_ui_v3_theme.py`) **at tag `ui-v3-theme-c`**. At tag `ui-v3-theme-b` it is 393 passed, 1 failed: `tests/test_ui_v3_api.py::test_the_built_app_is_served_under_app_and_loads_nothing_from_outside` read every file in `web/dist/assets` as text and stopped on the new font files. The app was right and the test was not; I had run that part of the suite before the new build replaced `web/dist`, so I missed it. The test now scans the script and style sheet and checks that the fonts are served. The fix is in the stage C commit.
- Browser scripts on the invented register (Chrome on Linux): stage 2 script 21 of 21; stage 3 script 89 of 89; stage 4 script
  38 of 38; stage 5 script 45 of 45 (axe: 0 violations); New FIR 82 of 82; theme 45 of 45.
- Stage 2 comparison on the presentation store, read-only: 223 of 223 (77 + 75 + 71), store unchanged by the runs.
- Theme check: 1366x768 and 1920x1080, English and Telugu, light and dark, 17 pages each (136 page views): no sideways
  scrolling; no clipped text in pills, tabs, chips, tags or buttons; a 3 px focus ring in the focus colour on every control;
  the app's own fonts in use; no console errors; no request to another host.
- Table rows: 936 rows on 26 pages (1366 and 1920, English and Telugu) measured against the build before the theme: none is
  taller. Telugu tables use a line height of 1.45 for this (1.5 made a few mixed Latin and Telugu rows 1 px taller).
- Contrast (`tools/ui_v3_contrast.py`, 34 text pairs at 4.5:1 and 10 control pairs at 3:1, per theme): all meet WCAG AA.

  | Theme | Lowest three text pairs |
  |---|---|
  | Light | saffron on its tint 4.58:1 (badges); saffron on an even table row 4.76:1 ("check this one"); muted on the header band 4.85:1 (breadcrumb) |
  | Dark | muted on the header band 6.12:1; muted inside a suggestion 6.85:1; "for review" blue on its tint 7.26:1 |

  Lowest control pair: light, control border on the page 3.71:1; dark, station square on a map 5.00:1.

### Pictures (`reports/ui/v3/theme/`, invented register, 1366 px)

Light, English: `01_signin`, `02_home`, `03_cases`, `05a_register_case_facts`, `05b_…_summary`, `05c_…_sections`, `05d_…_persons`,
`05e_…_forms`, `06_review_quantity`, `07_patterns_hotspots`, `08_forms`, `08b_ask`, `09_new_fir_step2_facts`,
`10_new_fir_step3_already_known`, `11a_registered_case_facts`, `11b_…_persons`, `11c_…_life_cycle`, `12_audit_log`.
Dark (`…_en_dark.png`) and Telugu (`…_te.png`): `01_signin`, `02_home`, `05a_register_case_facts`, `05c_register_case_sections`,
`11b_registered_case_persons`, `11c_registered_case_life_cycle`.
Before and after: `before_signin` / `01_signin`, `before_home` / `02_home`, `before_register_case_facts` / `05a_register_case_facts`
(all `_1366_en.png`).

### Differs from the brief, and why

1. Telugu line height: the landing page's taller leading (1.75) is used everywhere except inside tables, where it would make
   rows taller. Tables use 1.5 in English and 1.45 in Telugu.
2. Small buttons inside a table (Correct, Remove in New FIR step 2) stay 34 px high, for the same reason. Every other button
   is at least 44 px.
3. The header band is a rounded panel around the breadcrumb, title and sentence. It adds about 30 px to the top of each page.
4. The sections on a registered case's Sections tab are what the FIR charged, not suggestions, so they do not get the dashed
   outline. Only the suggestions on a register case do.
5. A "Different" or "Not sure" decision gets no mark. Only "Same person" is green, as the brief lists.
6. The yellow highlight on facts in the FIR text became a navy tint with a navy underline, because yellow is not in the palette
   and saffron is for attention only.
7. Strength chips ("Strong match", "Likely match") and the AI components status chips lost their green and amber borders, so
   that green means only "the officer decided" and saffron only "attention". Their symbols and words are unchanged.
8. `tools/ui_v3_screenshots3.py` had 35 checks that already failed on the build before the theme (54 of 89): 34 looked for the
   "Showing 1 to N of N" line that stage 5 hides unless a list is paged or filtered, and 1 expected both "where next" test
   lines although the page has shown one view at a time since stage 4. Both checks now test what the page shows. 89 of 89.
9. One new string, "About u-FIR", because B7 asks for that link.

Nothing was cut. Dark mode is complete and its switch is kept.

### Not measured

- Row heights were measured in Chrome on Linux, where the old build fell back to a system font. On Windows the old build used
  Segoe UI, which is narrower than Manrope, so a cell could wrap there where it did not before.
- Real Windows, Edge, a projector.
