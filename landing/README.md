# u-FIR landing page

The front door of the u-FIR app: one scrolling page in English and Telugu that explains the solution and leads into the app's sign-in page. Built from `u-FIR landing page: design brief` (11 Dec 2026), in a government SaaS style: calm, plain and professional, with a clean technical look.

## What is in this folder

| Path | What it is |
| --- | --- |
| `dist/` | **The page to ship.** `index.html`, `components.html` (component sheet), `assets/` (CSS, JS, fonts, images, favicon). Copy this folder into the app as it is. No outside requests of any kind. |
| `dist/telugu-strings.csv` | Every English line with its Telugu, for a Telugu speaker to proofread (opens in Excel). |
| `preview/` | The same two pages as single files with everything inlined, for a quick look or sharing. Do not ship these. |
| `src/` | The files you edit: `index.html`, `components.html`, `input.css` (Tailwind source and design tokens), `site.js`, `favicon.svg`, `img/`. |
| `src/img/` | The images the page uses: the hero dashboard (desktop and phone crops), the role figures and the trust avatar (WebP). The build ships only images the pages reference. |
| `site.config.json` | Where "See the demo" and "Talk to us" lead. |
| `scripts/` | `dev.mjs` (local server), `build.mjs` (build), `hero-images.py` (remakes the hero images from a screenshot). |
| `design/figures/` | The 3D sources: `scene.html` (role figures and trust avatar), `laptop.html` (an optional laptop mock-up, not used today), the original app screenshot, and `render.py`, which re-renders them. |

## Run and build

```bash
npm install        # once, and again after this update (the fonts changed)
npm run dev        # http://localhost:5173: rebuilds and reloads the browser when you save anything in src/ or site.config.json
npm start          # builds once and serves, without watching
npm run build      # builds dist/ and preview/ only
```

Set `PORT` to use another port (for example `set PORT=8080 && npm run dev` in cmd). If 5173 is taken, the next free port is used and printed. If a save breaks the build, the error is printed and the last good build stays on screen. In local runs "See the demo" opens a note saying the app's sign-in page goes there; inside the app it opens the real sign-in page.

## Stack

- **Tailwind CSS v4**, compiled at build time (no CDN). All design tokens live in `@theme` in `src/input.css`; shared components (`.shell`, `.section`, `.eyebrow`, `.btn-*`, `.navpill`, `.lang-switch`, `.card`, `.browser`, `.float-card`, `.mark-*`, `.handoff`) live in `@layer components`.
- **Lucide icons**, inlined as SVG at build time (1.5 px stroke, `aria-hidden`).
- **Fontsource fonts**, stored with the page: **Manrope** for Latin text and **Noto Sans Telugu**, which takes over automatically for Telugu glyphs.
- **Plain JavaScript** (`site.js`) for the language switch, the menu below 1024 px, the top bar's scrolled state and the hand-off into the app. With JavaScript off, the page still reads in full in English.

## Design spec

### Colour: government palette

Built on the app's own navy and review amber, so the page and the sign-in screen read as one product. Each colour has one job. Contrast is measured against white.

| Role | Token | Value | Used for | Contrast |
| --- | --- | --- | --- | --- |
| Ink | `navy-950` / `ink` | `#0A1F38` | Headings, body ink, the dark trust band | 16.6:1 |
| Primary | `navy-800` / `navy` | `#12355B` | Buttons, links, key numbers (the app's navy) | 12.5:1 |
| Primary hover | `navy-900` | `#0D2A4A` | Button hover | |
| Gradient end | `navy-700` | `#1B4A7A` | The highlighted problem card | 9.1:1 |
| Tints | `navy-200` / `100` / `50` | `#C7D5E6` `#E6EDF5` `#F3F6FA` | Timeline, icon tiles, soft sections | |
| Body text | `body` | `#44505F` | Paragraphs | 8.2:1 |
| Muted text | `muted` | `#56616F` | Captions, labels | 6.3:1 (4.9:1 on the wash) |
| Lines | `line` / `line-strong` | `#E1E6ED` / `#C9D1DC` | Dividers, card borders | |
| Control borders | `control` | `#74808F` | Secondary buttons, language switch, menu button | 4.0:1 |
| Wash | `wash-top` → `wash-mid` | `#D9E3EF` → `#EBF0F6` → white | Hero and closing, with a 48 px grid at 6% | |
| Accent | `saffron` | `#B45309` (tint `#FDF3E7`, line `#F0D2AE`) | Eyebrow dots, "Pilot work", "What we do not claim yet". This is the app's review colour, used sparingly | 5.0:1 |
| Officer decides | `officer` | `#046A38` (tint `#E7F3EC`) | Step 5 and accepted facts only | 6.7:1 |
| AI suggests | `suggest` | `#2457B3` (tint `#EBF1FB`) | Dashed suggestion marks and the focus ring | 6.8:1 |

### Type

Manrope 700 for headings (tracking −0.03em) and 400–600 for body. Noto Sans Telugu handles Telugu, with headings one step smaller, no negative tracking, and line heights of 1.45 (headings) and 1.75 (body).

| Style | Phone | Tablet | Laptop | 1440+ |
| --- | --- | --- | --- | --- |
| H1 | 36 | 48 | 60 | 64 |
| H2 | 32 | 40 | 48 | 48 |
| H3 | 20–24 | 20–24 | 20–24 | 20–24 |
| Lead / body / small / label | 16 / 16 / 14 / 12 | 18 / 16 / 14 / 12 | 18 / 16 / 14 / 12 | 18 / 16 / 14 / 12 |

### Spacing by screen (8-pt grid; CittaAI SOP values)

| Screen | Width | Gutter | Section padding | Header to content | What changes |
| --- | --- | --- | --- | --- | --- |
| Phone | 320–479 | 16 | 48 | 40 | One column, full-width buttons, menu button, cropped dashboard |
| Large phone | 480–767 | 24 | 48 | 40 | Buttons side by side; "See the demo" in the bar from 640 |
| Tablet | 768–1023 | 32 | 64 | 48 | Full dashboard; steps two-up; cards stack |
| Laptop (office 1366) | 1024–1439 | 40 | 96 | 64 | Pill navigation, 12 columns, five steps in a row, bento grid; floating result cards from 1280 |
| Desktop, projector | 1440+ | 64 | 120 | 64 | Content capped at 1280 |

Radii: 10 (fields and marks), 14–16 (panels), 20–24 (cards), 32 (feature cards), full (pills and buttons).

### Visual grammar

A dashed blue outline means "AI suggests", and a solid green outline with a tick means "the officer decides". They run through the hero line, the five steps, the case and forms drawings and the paperwork legend, so the key line is something the page shows as well as says.

### UI laws

- **Fitts:** 48 px pill buttons (44 px in the bar); the primary action sits top right, in the hero and in the closing card.
- **Hick:** five section links, one primary action, one secondary.
- **Jakob:** logo top left, language switch and action top right, menu button on small screens, a standard footer.
- **Miller and proximity:** 3 problems, 5 steps, 4 feature groups, 6 trust points, 6 numbers; 8–16 px inside groups, 48–120 px between sections.
- **Von Restorff:** navy fill only on "See the demo"; green only for officer decisions; saffron only for what is not built or not claimed.

## Hero

The sky-wash hero: an eyebrow pill, the headline, pill buttons, the "AI suggests, the officer decides." line, and the app's headquarters Home screen in a browser frame rising out of the sky, with two floating result cards (from 1280 px) and role tags (from 1024 px). Desktop and tablet get the screen as WebP at 960, 1280 and 1920 px wide; phones get a crop of the title, filters, counts and chart, so it stays readable.

The screenshot (`design/figures/dashboard-home-hq-1920-en.png`) still carries the leftover "Department test data" badge, which the brief says goes in the corrected set. `scripts/hero-images.py` paints it out and drops the footer line under the screen. When the corrected screenshot arrives, set `MASK_BADGE = False` in the script, run `python scripts/hero-images.py <file>`, then `npm run build`.

## How it works (flow)

The five steps as one flow inside a white card: records come in on the left (FIR, case diary, register, with their language), meet in the navy u-FIR card (steps 2 and 3: facts with their source; people, places and cases linked), fan out as suggestions marked "For review" with the dashed suggestion mark (step 4), and arrive at the officer's review (step 5: accept, edit or reject; recorded in the tamper-evident log). From 1024 px the four columns sit side by side and the connecting lines, with a slow moving dash, are drawn by `site.js` from the boxes' real positions, so they stay joined at any width and in Telugu. Below 1024 px the steps stack with a dashed line between them.

## Pilot (timeline)

The heading with a navy rule, the line "u-FIR is a working prototype. The proposed next step is this pilot." and three chips (60 days, 3 districts, 5 to 10 officers), with a large faded "60 days" on wide screens. Below is an eight-week timeline: the phases (Weeks 1–2, 3–6, 7–8) sit above a navy line with dots at the phase boundaries, faint week lines run behind, and the brief's activities cascade as fading bars: Load records and Measure today's times (weeks 1–2), Daily use (weeks 3–6), Evaluate and decide (weeks 7–8). No activities were added beyond the brief. On phones the bars stack full width with their week range.

## Built for trust (scroll sequence)

Laid out like an empathy map: the heading top left, "Four safeguards" with a step counter top right, and four safeguards in the quarters around a round avatar of the station officer, with a blue glow behind each quarter.

The brief's six points are merged into four, keeping all six facts:

1. **The officer decides:** every suggestion waits for the officer, and every output shows its source line.
2. **Every action is logged:** a tamper-evident log of every AI output and decision.
3. **Designed for the Department's data centre:** u-FIR is designed to run, and to keep the case records, inside the Department's own data centre. Today's prototype runs on one laptop, offline.
4. **Access by jurisdiction:** each officer sees only their own jurisdiction; personal details stay masked and are never filled into forms.

On tablet and larger, the section holds in place while you scroll, and the quarters light up one at a time, clockwise from top left (pill turns navy, text darkens, that quarter's glow comes on). Once all four are lit, the page scrolls on. The hold lasts 240% of the screen height. A tighter layout lets it fit screens as short as 600 px, which covers laptop browsers. If the map does not fit the screen, or on phones, the section does not hold: each card lights as it reaches the middle of the screen. With reduced motion, or without JavaScript, all four show lit. The text is always readable, whether lit or not.

## Role figures

The "Who uses it" cards carry three 3D figures that stand in each card's top panel and rise 64 px above its edge: a station Sub-Inspector, a district officer (a woman officer) and a headquarters building. They are clay-style renders made with three.js from simple shapes and real lighting.

- **Sub-Inspector:** khaki shirt and peaked cap with a black band, one rank stud, a whistle cord, and a floating case document with a green check.
- **District officer:** khaki shirt, peaked cap with a navy band and gold braid, three rank studs, and a floating chart.
- **Headquarters:** a white building with a columned portico, a navy dome and trees.

The uniforms are generic: no Department emblem, state emblem or real insignia appears. The figures are transparent WebP files at 240 px and 480 px tall (`src/img/role-*.webp`, 9–31 KB each). They are decorative (`alt=""`), because each card's heading names the role.

To change them, edit `design/figures/scene.html` and run `design/figures/render.py` (instructions are at the top of the file).

## Editing copy

English is written in the HTML. Telugu sits beside it in a `data-te` attribute on the same element (`data-te-aria-label`, `data-te-alt` and `data-te-content` for attributes). An element with `data-te` must hold text only; the build stops if it does not. Numbers, labels and the "do not say" list from the brief are kept as written.

## Checks run

- 320, 390, 768, 1024, 1366 and 1920 px wide, English and Telugu: no horizontal scrolling, no console errors, no outside requests; the right laptop image and role figures load at each size (2x files on retina screens).
- Trust sequence: holds and lights 0 → 4 at 1366×657 (a real laptop browser), 1280×720, 1366×768, 1440×760 in Telugu, 1024×600, 768×1024 and 1920×1080, with everything on screen; on a 390 px phone the cards light one by one; with reduced motion all four show lit.
- WCAG AA contrast: all 32 text and control pairs pass (lowest: muted on the wash, 4.9:1).
- How it works: 11 connecting lines drawn at 1024, 1366 and 1920 px and in Telugu; steps stack cleanly at 768 and 390 px.
- Keyboard: skip link first, a visible 3 px focus ring on every control; the menu opens with Enter, closes with Escape or a link, and returns focus to its button.
- Language: all 221 strings switch; the choice survives a reload and is passed to the app as `?lang=`.
- Copy: none of the brief's "do not say" words appear; "AI suggests, the officer decides." and the footer line appear word for word; the "Designed & Developed by CittaAI" credit is in both footers.

Not tested: real Safari, iOS or Android devices, or a real projector.

## Open items for CittaAI

1. **Hero screenshot:** besides the painted-out badge, it shows the Department's name, a "Commissioner" user, the district "Eluru" and counts. The brief says this set was taken on an invented register. Please confirm that before the page goes public, or swap in the corrected set.
2. **Links:** `DEMO_URL` is `/login` and `TALK_URL` is `#`. Put the app's sign-in path and CittaAI's contact address in `site.config.json`.
3. **Telugu:** written for this page and not yet checked by a Telugu speaker; see `dist/telugu-strings.csv`.
4. **Naming:** the page copy says "Built by CittaAI for the u-FIR challenge" and does not name the Government of Andhra Pradesh or AI Living Labs, or use their logos, until permission is confirmed.
5. **"Who uses it":** what each role sees is drawn from the brief's feature groups; please confirm it matches the app.
6. **CittaAI logo:** not supplied; the footer uses text only.
7. **Trust points:** the brief asks for six short points; at your request the page shows four, merged so that all six facts remain (see "Built for trust").
8. **Unused image files:** `src/img/hero-laptop-*.webp` and `src/img/dashboard-home-hq-1920-en.png` are no longer used (the original screenshot now lives in `design/figures/`). They are not shipped and can be deleted.

## In the u-FIR repository (added when the page was copied in)

- This folder is a copy of the designer's `u-FIR-landing` folder. `node_modules/`, `preview/` and the unused image files named in open item 8 were not copied.
- `site.config.json`: `DEMO_URL` is `/app/` (the app's sign-in). "Talk to us" has no address yet, so its four controls carry the `hidden` attribute in `src/index.html`.
- The data-centre trust point was reworded to say what is designed and what runs today.
- The app serves `dist/index.html` at `/` and `dist/assets/` at `/assets/` (`src/api/main.py`). `components.html` and `telugu-strings.csv` are not served.
- The build deletes and rewrites `dist/assets/fonts` and `dist/assets/img` and writes `preview/`. In this repository, build in a copy outside the served folder and replace `dist/` afterwards.
- The hero screenshot (`design/figures/dashboard-home-hq-1920-en.png`) is the restyled app's headquarters Home screen on the invented test register, taken by `tools/ui_v3_theme_check.py --hero` in the repository. That script hides the "Department test data" chip and the footer line at capture time, so `scripts/hero-images.py` has `MASK_BADGE = False`. This settles open item 1.
