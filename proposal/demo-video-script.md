# u-FIR — demo video script (3:00 max)

**Story:** a Sub-Inspector in Machilipatnam opens a Telugu FIR. u-FIR pulls the facts out of the Telugu text with the evidence
highlighted, summarises the case in English and Telugu, suggests sections from verified statute text, flags a cited section
the facts do not support, and drafts the charge sheet with blanks instead of guesses. Asked about the accused, it tells the SI
only that records exist elsewhere; HQ sees the full picture: one person under eight spellings in three districts, the network
(links versus leads), the risk card with its guardrail, one identity decision, and the audit log that recorded every step.
It ends on the privacy screen and one line on on-premise deployment.

**Case used:** `MTM_2021_002` (Machilipatnam, Krishna — FIR `01_fir.txt` is in Telugu) · **accused:** Chintala Bhaskar (`RP0065`)
· **network:** `NET003` · **review card:** `CARD0086` (card 86 for HQ) · **blocked case:** `PDP_2025_002`.
All data is synthetic.

**Before recording:** start from a fresh demo store so entry numbers and the audit log match this script — hosted app: **Manage
app → ⋮ → Reboot app**; local app: run with your normal `data/ufir.db` (no decisions recorded yet) or `UFIR_DEMO=1`. Open the app
once and click through every screen so nothing loads for the first time on camera — but do not generate or accept a draft, ask a
question or record a decision before the take: each of those writes an audit entry and shifts the numbers below.

Total narration ≈ 410 words (≈ 2:50 at a calm pace; scenes end at 2:56). Times are targets, not limits — trim narration rather than rush.
P10 added scene 5 (Draft, 15 s) and scene 6 (Ask u-FIR, 10 s); scenes 1–4 and 7–11 were shortened, and the old
"Persons in this case" scene is now covered by Ask u-FIR.

---

### Scene 1 — Sign in (0:00–0:10)

| | |
|---|---|
| **Click** | App open on **Search**. In the sidebar, **Sign in as** → *Mekala Prasad — SI, Machilipatnam station*. Point at **Language: English / తెలుగు**. |
| **Say** | "This is u-FIR, an AI layer over the Excise Department's case records. I'm the Sub-Inspector of Machilipatnam: I see only my station — in English or Telugu." |
| **Notice** | The banner shows the officer and jurisdiction (*Sub-Inspector · MTM*). |

### Scene 2 — A Telugu FIR, facts highlighted in the source (0:10–0:32)

| | |
|---|---|
| **Click** | **Case** → in **Cases in your jurisdiction** pick `MTM_2021_002` → tab **Document & extracted facts** → document `01_fir.txt`. Hover over the yellow **96 bottles** and the blue **చ. భాస్కర్**. |
| **Say** | "Here is an FIR written in Telugu. u-FIR has pulled out the facts — station, sections, the accused *Cha. Bhaskar*, ninety-six bottles, the tractor's number — each highlighted in the original text with a confidence. Low-confidence facts go to an officer instead of being accepted." |
| **Notice** | Colour-coded highlights inside Telugu text; next to the document, this document's facts in reading order — most auto-accepted, the one needing review marked (the case header: 87 facts, 7 needing review). |

### Scene 3 — Summary in English and Telugu (0:32–0:44)

| | |
|---|---|
| **Click** | Tab **Summary & timeline**. Then in the sidebar switch **Language** to **తెలుగు**; after a second switch back to **English**. |
| **Say** | "From five documents it writes a summary and a dated timeline. Three spellings of the accused — one person. And the same summary in Telugu, at one click." |
| **Notice** | "also written as CHINTALA BHASKAR, Chintala Bhaskar, చ. భాస్కర్"; the whole UI flips to Telugu. |

### Scene 4 — Verified section suggestions and a consistency flag (0:44–1:06)

| | |
|---|---|
| **Click** | Tab **Suggested sections · Consistency checks**. Point at the first card **A.P. Excise Act, 1968 s.34(a)**: *Why suggested*, *Statute text (verified)*, the **indiacode.gov.in** link. On the right, the first flag (*s.34(e) is cited; the stored facts … do not show the elements*) → **Record decision** → **Acknowledge**, reason "Will confirm 34(e) with the legal cell" → **Record decision**. |
| **Say** | "Sections are suggested only from verified statute text from India Code — with the passage, the source and the facts behind it. On the right, a check for review: the FIR cites 34(e), but nothing in the record shows its elements. I acknowledge it, and that goes into the audit log." |
| **Notice** | Green "Decision recorded in the audit log (entry #20848)"; flags are worded "for officer / prosecutor review", never as conclusions. |

### Scene 5 — A charge-sheet draft that never guesses (1:06–1:21)

| | |
|---|---|
| **Click** | Tab **Draft** → *Charge sheet*, *English* (the defaults) → **Generate draft**. Hover the small number after **Crime No.: 2/2021** to show its source. Point at a yellow **[to be filled by officer]** and at the note under **A2**. Scroll the right-hand panel → **Accept draft**. |
| **Say** | "u-FIR drafts the charge sheet too — every line with its source. What the record doesn't hold, like the court or the accused's status, stays a yellow blank, never a guess. It even warns that A1 and A2 may be one person. Accepted — and logged." |
| **Notice** | "51 lines · 39 built from facts · 10 placeholders"; the note "possibly the same person as A1 — identity review CARD0051 is pending"; after Accept: "Draft saved … (entry #20849)". |

### Scene 6 — Ask u-FIR: the SI learns records exist, but not what is in them (1:21–1:31)

| | |
|---|---|
| **Click** | Sidebar **Ask u-FIR** → under *Questions u-FIR understands* click **cases against Chintala Bhaskar**. |
| **Say** | "I can also just ask. One case here — and for East Godavari, Guntur and other Krishna stations, only where to request access." |
| **Notice** | "accused in 1 case(s) — MTM_2021_002"; three orange "Outside your jurisdiction" lines — East Godavari, Guntur and "another station in Krishna district"; "Question and answer recorded in the audit log (entry #20850)". |

### Scene 7 — HQ view: one person, eight spellings, three districts (1:31–1:49)

| | |
|---|---|
| **Click** | Sidebar **Sign in as** → *Commissioner, Prohibition & Excise (HQ)*. **Search** → click the example button **చ. భాస్కర్** (no Telugu keyboard needed) → on **Chintala Bhaskar** click **Open**. |
| **Say** | "The Commissioner's view. One search in Telugu finds one person: eight spellings across English and Telugu, five cases in Krishna, East Godavari and Guntur — a repeat offender no single station could have joined up by hand." |
| **Notice** | Spellings chips (*C. BHASKAR, Bhaskara Rao Chintala, చ. భాస్కర్ …*); **Cases by district**: Krishna 1, East Godavari 3, Guntur 1. |

### Scene 8 — Network: links versus leads (1:49–2:03)

| | |
|---|---|
| **Click** | Sidebar **Networks** → network `NET003` is selected. Show the hero graph, scroll to **Links** and **Leads**. |
| **Say** | "He belongs to a nine-person coastal network across three districts. Solid links are corroborated: co-accused, a shared vehicle or phone. One uncorroborated statement is only a lead — dashed, to be verified." |
| **Notice** | The two leads: *Chintala Bhaskar – Sivudu* and *Chintala Bhaskar – Kakarla Sivaiah*, from one case diary. |

### Scene 9 — Risk card with its guardrail (2:03–2:14)

| | |
|---|---|
| **Click** | Sidebar **Person** (Chintala Bhaskar is still selected) → point at **Reoffending risk — decision support** and the blue guardrail box. Do not open *Details*. |
| **Say** | "His risk: medium — top sixteen percent in his district — with three plain reasons, and a guardrail: it prioritises review, never arrest or bail on its own." |
| **Notice** | Rank-based band, not a raw probability; the score itself is secondary. |

### Scene 10 — A review decision (2:14–2:29)

| | |
|---|---|
| **Click** | Sidebar **Review queue** → **Identity cards** → set **Card** to `86`. Read *What the records say*. Choose **Different people**, reason "Officer in Kakinada cases, not the accused" → **Record decision**. |
| **Say** | "Where a match is uncertain, a person decides. Is the officer Bathula Bhaskar the accused Bhaskara Rao Chintala? Different spelling, and one is an officer. Different people — recorded." |
| **Notice** | Plain-language reasons and the *Moderate match* badge — no internal codes or raw scores. |

### Scene 11 — The audit log saw every step (2:29–2:44)

| | |
|---|---|
| **Click** | Sidebar **Audit log** → **Entries: Officer decisions** → point at the three rows (the SI's *acknowledged* flag, the SI's accepted draft, HQ's *different people*) → click **Verify chain**. |
| **Say** | "Every AI output, every question and every officer decision is in an append-only log, each entry chained to the one before. Here are today's decisions — and the chain verifies intact." |
| **Notice** | "Chain intact — 20,851 entries re-hashed and linked." (20,847 + flag + draft + question + identity decision.) |

### Scene 12 — Privacy, and where it runs (2:44–2:56)

| | |
|---|---|
| **Click** | Sidebar **Sign in as** → *Mekala Prasad — SI*. **Case** → in **…or type a case ID** type `PDP_2025_002` → Enter. |
| **Say** | "Back as the Sub-Inspector: a case from another district shows nothing but where to ask for access. u-FIR is designed to run on-premise in the State Data Centre — no case data leaves the Department." |
| **Notice** | "a linked record exists in East Godavari; request access from the District office". End on this screen for two seconds. |

---

## Recording tips (Windows)

**Screen and browser**
- Display: **Settings → System → Display** → resolution **1920 × 1080**, scale **100 %** (125 % if text is too small on your laptop).
- Chrome or Edge in full screen (**F11**), bookmarks bar hidden (**Ctrl + Shift + B**), one tab only, a clean profile with no extensions showing.
- Browser zoom **110–125 %** (**Ctrl + +**) so table text is readable on a phone; check that the Case page's document and facts panel still sit side by side.
- Turn on **Do not disturb** (click the clock → bell icon) so no notifications pop up.

**Option 1 — Xbox Game Bar (built in, quickest)**
- Click into the browser window, press **Win + Alt + R** to start and again to stop. **Win + Alt + M** toggles the microphone.
- Game Bar records only the active app window (fine: everything happens in the browser). The file lands in **Videos → Captures**.
- First time: **Win + G** → **Capture** widget → settings cog → set *Recorded audio* to include the microphone.

**Option 2 — Clipchamp (Windows 11, records and edits)**
- Open **Clipchamp** → **Create a new video** → **Record & create** → **Screen** (or **Screen and camera**) → choose the browser tab or screen → record.
- Trim pauses on the timeline, add a 2-second title card ("u-FIR — AI-Enabled Unified FIR · CittaAI") and an end card, then **Export** → **1080p**.

**Voice**
- Use a headset mic in a quiet room; speak slower than feels natural. If a scene goes wrong, pause two seconds and repeat the sentence — cut it later in Clipchamp.
- Option: record the screen silently first, then record the narration over it in Clipchamp (**Record & create → Audio**), which is easier to keep under 3:00.

**Final file**
- MP4, 1080p, **≤ 3:00**. Watch it once on a phone to check readability. Upload as YouTube *Unlisted* or a shared Drive link, as the application form asks.

**Shortcuts if you need to re-shoot one scene** (paste after the app's address):
`?user=si_mtm&page=case&case=MTM_2021_002` · `…&tab=legal` · `…&tab=draft` · `?user=si_mtm&page=ask` · `?user=hq&page=person&person=RP0065` · `?user=hq&page=networks&network=NET003` ·
`?user=hq&page=review&card=86` · `?user=hq&page=audit` · `?user=si_mtm&page=case&case=PDP_2025_002` · add `&lang=te` for Telugu.
