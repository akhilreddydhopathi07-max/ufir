# UI v3: the landing page at the front door

Branch `ui-v3-landing` (from `ui-v3` at `fcc3ca6`). Not merged into `ui-v3` or `main`.

## Stage A: landing page served at `/` (tag `ui-v3-landing-a`)

### What was added

| Part | Where |
|---|---|
| The landing page (a copy of the designer's `u-FIR-landing` folder) | `landing/` : `src/`, `scripts/`, `design/figures/`, `dist/`, `package.json`, `package-lock.json`, `site.config.json`, `README.md`, `.gitignore` |
| Serving | `src/api/main.py`: `GET /` returns `landing/dist/index.html` (`Cache-Control: no-cache`); `GET /assets/...` returns the page's style sheet, script, fonts, images and icon. Added only when `landing/dist/index.html` exists. |
| Start script | `tools/run_v3.ps1`: opens `http://localhost:8000/` when the landing page is there and prints both addresses; `-App` opens `/app/` directly |
| Tests | `tests/test_landing.py` (5 tests) |
| Browser check | `tools/ui_v3_landing_check.py` (50 checks, invented register only) |

Not copied from the designer's folder: `node_modules/`, `preview/`, `.claude/`, and the image files its README lists as unused
(`src/img/hero-laptop-*.webp`, four files, and `src/img/dashboard-home-hq-1920-en.png`). The designer's folder was only read.

### Edits made in the `landing/` copy

1. `site.config.json`: `DEMO_URL` is `/app/`. All four "See the demo" controls lead there; the page adds `?lang=en` or `?lang=te`.
2. "Talk to us": no contact address has been given, so its controls carry the `hidden` attribute. There are four in the page
   source, not two: the hero button, the same button in the phone menu, the button in the closing band and the footer link.
   All four are hidden. The footer line "Built by CittaAI for the u-FIR challenge." is kept.
3. The data-centre trust point:

   | | Before | Now |
   |---|---|---|
   | Sentence | The system runs, and the case records stay, inside the Department's own data centre. | u-FIR is designed to run, and to keep the case records, inside the Department's own data centre. Today's prototype runs on one laptop, offline. |
   | Pill | Inside the Department's data centre | Designed for the Department's data centre |
   | Telugu sentence | వ్యవస్థ, కేసు రికార్డులు శాఖ సొంత డేటా సెంటర్‌లోనే నడుస్తాయి, అక్కడే ఉంటాయి. | u-FIR శాఖ సొంత డేటా సెంటర్‌లోనే నడిచేలా, కేసు రికార్డులను అక్కడే ఉంచేలా రూపొందించబడింది. నేటి నమూనా ఒకే ల్యాప్‌టాప్‌లో, ఆఫ్‌లైన్‌లో నడుస్తుంది. |
   | Telugu pill | శాఖ సొంత డేటా సెంటర్‌లోనే | శాఖ డేటా సెంటర్ కోసం రూపొందించబడింది |

   Places where the same claim appeared:
   - `landing/src/index.html`, trust point 3: the sentence and its pill (English and Telugu). Fixed.
   - `landing/README.md`, "Built for trust" list, point 3. Fixed.
   - `landing/dist/index.html` and `landing/dist/telugu-strings.csv`: rebuilt from the source, so fixed.
   - Nowhere else. `components.html` does not carry it. The pilot section's "An on-premise language model for free text"
     is tagged "Pilot work" and is not a claim about today, so it was left.

   The new Telugu was written here and has not been read by a Telugu speaker.

### The build

`landing/dist` was rebuilt with the landing page's own build (`npm ci`, then `node scripts/build.mjs`) in a copy outside the
repository, checked from there, and copied over `landing/dist` as the last step. Three files changed: `index.html`,
`telugu-strings.csv` and `assets/css/site.css`. The fonts, images, script, icon and `components.html` are byte-identical to
the designer's build.

`site.css` is 53,839 bytes against the designer's 56,775: 42 utility classes are gone (for example `bg-paper`, `grid-cols-5`,
`size-28`). None of them is used by `index.html`, `components.html` or `site.js`; they came from other files in the designer's
folder that Tailwind also scanned. No class was added.

The build deletes and rewrites `dist/assets/fonts` and `dist/assets/img` and writes `preview/`. That is why it is run in a
copy. Nothing under `landing/` was deleted.

### What is served and what is not

- `GET /` : the page. No sign-in, no store read, no audit entry.
- `GET /assets/<file>` : only `.css`, `.js`, `.woff2`, `.webp` and `.svg` files inside `landing/dist/assets`. Content types
  are set in the code, because Python's own table does not know `.webp` on every machine.
- Not served: `components.html`, `telugu-strings.csv`, `/index.html`, folder listings.
- `/app` and every API route are unchanged. No API path starts with `/assets`; the app's own files stay under `/app/assets`.
- `UFIR_LANDING_DIST` points the app at another build folder. It exists so a build can be checked before it replaces
  `landing/dist`; leave it unset otherwise.
- `web/` is unchanged; the app build is byte-identical.

### Checks

- Tests: 388 passed, 4 skipped (383 before, plus the 5 in `tests/test_landing.py`).
- Browser (`tools/ui_v3_landing_check.py`, Chrome on Linux, invented register): 50 of 50. At 390 and 1366 px, English and
  Telugu: page, style sheet, script, fonts and images load; no request to another host; no console errors; no sideways
  scrolling; "Talk to us" hidden; the agreed wording shown; "See the demo" lands on the app's sign-in in the same language;
  opening the page writes no audit entry; `/app/` still returns the app; the two extra files answer 404.
- The app opens `/app/?lang=te` and then shows its sign-in at `/app/login?lang=te`. That redirect is the app's own and was
  there before.

### Screenshots (`reports/ui/v3/landing/`, invented register)

For each of 390 and 1366 px, English (`en`) and Telugu (`te`):
`a_landing_<width>_<lang>_top.png`, `a_landing_<width>_<lang>_full.png`, `a_landing_<width>_<lang>_trust.png`,
`a_handoff_signin_<width>_<lang>.png`. Sixteen files. The full-page and trust pictures were taken with reduced motion, so
all four trust points show lit.

### Not run on Windows

The landing page in a Windows browser, and the changed `tools/run_v3.ps1` (opening `/`, the two printed addresses, `-App`).

## Stage C: the landing hero shows the restyled app (tag `ui-v3-theme-c`)

- C1. The headquarters Home screen was retaken at 1920 x 1216, English, light, on the invented test register, in the new look:
  `python tools/ui_v3_theme_check.py --hero <file>`. The "Department test data" chip and the footer line are hidden **at
  capture time, in that script only** (a style added to the page for the one picture). The app is not changed. So the mask in
  `landing/scripts/hero-images.py` is no longer needed: `MASK_BADGE = False`, and its note says why.
- C2. `landing/scripts/hero-images.py` was run on it. It rewrote `landing/src/img/dashboard-{960,1280,1920}.webp`,
  `dashboard-mobile-{640,960}.webp` and `landing/design/figures/screen-home-hq.webp`; the screenshot itself replaced
  `landing/design/figures/dashboard-home-hq-1920-en.png`. The landing page was rebuilt with its own build in a copy outside
  the repository, and the five image files were copied over `landing/dist/assets/img/` under the same names.
  `index.html`, the script and the fonts came out byte-identical. `site.css` was left as committed in stage A, because
  `input.css` did not change (the rebuild in the scratch copy picked up nine unused utility classes from its own earlier
  output, which is not a change worth shipping).
- C3. The caption is unchanged: "The headquarters Home screen from the working prototype, taken on an invented register."
  The two role tags and the two floating result cards sit inside the window at 1280, 1366 and 1920 px, in English and Telugu
  (checked by the browser script and by eye on the `c_` pictures). Below 1280 px the cards are hidden by the page's own rules.
- C4. `tools/ui_v3_landing_check.py c_`: 102 of 102 (the stage A checks at 390, 1280, 1366 and 1920 px, English and Telugu,
  plus the hero check at the three wide sizes). For its pictures the script now asks the browser to decode every image
  first; without that, one full-page picture (1920, English) came out with an empty hero frame although the page was fine.
- Pictures: `reports/ui/v3/landing/c_landing_<390|1280|1366|1920>_<en|te>_<top|full|trust>.png` and
  `c_handoff_signin_<width>_<lang>.png` (32 files). The sign-in pictures show the restyled sign-in.
- Tests: 394 passed, 4 skipped.
