# u-FIR — demo video script (3:00 max)

**Story:** a Sub-Inspector in Machilipatnam opens a Telugu FIR. u-FIR pulls the facts out of the Telugu text with the evidence
highlighted, summarises the case in English and Telugu, suggests sections from verified statute text and flags a cited section
the facts do not support. The accused turns out to be a repeat offender across three districts under eight spellings — which the
SI is told exists but cannot open, and which HQ sees in full: network (links versus leads), risk card with its guardrail, one
identity decision, and the audit log that recorded every step. It ends on the privacy screen and one line on on-premise deployment.

**Case used:** `MTM_2021_002` (Machilipatnam, Krishna — FIR `01_fir.txt` is in Telugu) · **accused:** Chintala Bhaskar (`RP0065`)
· **network:** `NET003` · **review card:** `CARD0086` (card 86 for HQ) · **blocked case:** `PDP_2025_002`.
All data is synthetic.

**Before recording:** start from a fresh demo store so card numbers and the audit log match this script — hosted app: **Manage
app → ⋮ → Reboot app**; local app: run with your normal `data/ufir.db` (no decisions recorded yet) or `UFIR_DEMO=1`. Open the app
once and click through every screen so nothing loads for the first time on camera.

Total narration ≈ 420 words (≈ 2:50 at a calm pace). Times are targets, not limits — trim narration rather than rush.

---

### Scene 1 — Sign in (0:00–0:12)

| | |
|---|---|
| **Click** | App open on **Search**. In the sidebar, **Sign in as** → *Mekala Prasad — SI, Machilipatnam station*. Point at **Language: English / తెలుగు**. |
| **Say** | "This is u-FIR, an AI layer over the Excise Department's case records. I'm signed in as the Sub-Inspector of Machilipatnam station. Everything I see is limited to my station — and the whole screen works in English or Telugu." |
| **Notice** | The banner shows the officer and jurisdiction (*Sub-Inspector · MTM*). |

### Scene 2 — A Telugu FIR, facts highlighted in the source (0:12–0:40)

| | |
|---|---|
| **Click** | **Case** → in **Cases in your jurisdiction** pick `MTM_2021_002` → tab **Document & extracted facts** → document `01_fir.txt`. Hover over the yellow **96 bottles** and the blue **చ. భాస్కర్**. Scroll the **Extracted facts** table a little. |
| **Say** | "Here is an FIR written in Telugu. u-FIR has read it and pulled out the facts: the station, the sections cited, the complainant, the accused — *Cha. Bhaskar* — the place, ninety-six bottles seized and the tractor's number plate. Every fact is highlighted in the original text, with a confidence score. Low-confidence facts — the ones with a dashed red outline — go to an officer instead of being accepted automatically." |
| **Notice** | Colour-coded highlights inside Telugu text; next to the document, this document's facts in reading order — most auto-accepted, the one needing review marked (the case header: 87 facts, 7 needing review). |

### Scene 3 — Summary in English and Telugu (0:40–0:55)

| | |
|---|---|
| **Click** | Tab **Summary & timeline**. Then in the sidebar switch **Language** to **తెలుగు**; after a second switch back to **English**. |
| **Say** | "From five documents — FIR, three case diaries, chargesheet — it writes a short summary and a dated timeline. The accused appears under three spellings in this one file: u-FIR knows they are one person. And the same summary, in Telugu, at one click." |
| **Notice** | "also written as CHINTALA BHASKAR, Chintala Bhaskar, చ. భాస్కర్"; timeline from raid to chargesheet; the whole UI flips to Telugu. |

### Scene 4 — Verified section suggestions and a consistency flag (0:55–1:20)

| | |
|---|---|
| **Click** | Tab **Suggested sections · Consistency checks**. Point at the first card **A.P. Excise Act, 1968 s.34(a)**: *Why suggested*, *Statute text (verified)*, the **indiacode.gov.in** link. On the right, the first flag (*s.34(e) is cited; the stored facts … do not show the elements*) → **Record decision** → **Acknowledge**, reason "Will confirm 34(e) with the legal cell" → **Record decision**. |
| **Say** | "Section suggestions come only from a verified index of statute text, fetched from India Code — each card shows the exact passage, the official source and the facts that triggered it. On the right, consistency checks for review: the FIR cites section 34(e), but nothing in the record shows its elements. I acknowledge it — and that decision goes into the audit log." |
| **Notice** | Green "Decision recorded in the audit log (entry #…)" message; flags are worded "for officer / prosecutor review", never as conclusions. |

### Scene 5 — The accused exists in other districts — but the SI can't open them (1:20–1:35)

| | |
|---|---|
| **Click** | Tab **Persons in this case**. Point at **Chintala Bhaskar** and the line under him. |
| **Say** | "Bhaskar is accused here. u-FIR also knows he appears in other districts — but as a Sub-Inspector I only see that a linked record exists in East Godavari and Guntur, and that I must ask the District office for access. No content from outside my station." |
| **Notice** | "↳ a linked record exists in East Godavari; request access from the District office" (and Guntur). |

### Scene 6 — HQ view: one person, eight spellings, three districts (1:35–1:55)

| | |
|---|---|
| **Click** | Sidebar **Sign in as** → *Commissioner, Prohibition & Excise (HQ)*. **Search** → click the example button **చ. భాస్కర్** (no Telugu keyboard needed; or type it if you have one) → on **Chintala Bhaskar** click **Open**. |
| **Say** | "Now the Commissioner's view. I search in Telugu — *Cha. Bhaskar* — and get one person: eight spellings across English and Telugu, initials and surname-first, five cases in Krishna, East Godavari and Guntur. A repeat offender that no single station could have joined up by hand." |
| **Notice** | Spellings chips (*C. BHASKAR, Bhaskara Rao Chintala, చ. భాస్కర్ …*); **Cases by district**: Krishna 1, East Godavari 3, Guntur 1. |

### Scene 7 — Network: links versus leads (1:55–2:10)

| | |
|---|---|
| **Click** | Sidebar **Networks** → network `NET003` is selected. Show the hero graph, scroll to **Links** and **Leads**. |
| **Say** | "He belongs to a nine-person coastal network spanning three districts. Links — shown solid — are corroborated: co-accused, a shared vehicle or phone. A single uncorroborated statement is only a lead — dashed, listed separately, to be verified before anyone acts on it." |
| **Notice** | The two leads: *Chintala Bhaskar – Sivudu* and *Chintala Bhaskar – Kakarla Sivaiah*, from one case diary. |

### Scene 8 — Risk card with its guardrail (2:10–2:22)

| | |
|---|---|
| **Click** | Sidebar **Person** (Chintala Bhaskar is still selected) → point at **Reoffending risk — decision support** and the blue guardrail box. Do not open *Details*. |
| **Say** | "His reoffending risk: medium — top sixteen percent in his district — with three plain reasons. And a fixed guardrail: this prioritises review and follow-up; it is never a basis for arrest or bail on its own, and every factor can be contested." |
| **Notice** | Rank-based band, not a raw probability; the score itself is secondary. |

### Scene 9 — A review decision (2:22–2:37)

| | |
|---|---|
| **Click** | Sidebar **Review queue** → **Identity cards** → set **Card** to `86`. Read *What the records say*. Choose **Different people**, reason "Officer in Kakinada cases, not the accused" → **Record decision**. |
| **Say** | "Where the match is uncertain, a person decides. This card asks whether an officer named Bathula Bhaskar and the accused Bhaskara Rao Chintala are the same man. The system says why it won't decide alone: different spelling, and one is an accused, the other an officer. Different people — recorded." |
| **Notice** | Plain-language reasons and the *Moderate match* badge — no internal codes or raw scores. |

### Scene 10 — The audit log saw every step (2:37–2:50)

| | |
|---|---|
| **Click** | Sidebar **Audit log** → **Entries: Officer decisions** → point at the two rows (the SI's *acknowledged* flag, HQ's *different people*) → click **Verify chain**. |
| **Say** | "Every AI output and every officer decision is in an append-only log, each entry chained to the one before it by a hash. Here are both decisions we just made, with role, reason and time — and the chain verifies intact." |
| **Notice** | "Chain intact — 20,849 entries re-hashed and linked." |

### Scene 11 — Privacy, and where it runs (2:50–3:00)

| | |
|---|---|
| **Click** | Sidebar **Sign in as** → *Mekala Prasad — SI*. **Case** → in **…or type a case ID** type `PDP_2025_002` → Enter. |
| **Say** | "And back as the Sub-Inspector: a case from another district shows nothing but where to ask for access. u-FIR is designed to run on-premise in the State Data Centre — no case data leaves the Department." |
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
`?user=si_mtm&page=case&case=MTM_2021_002` · `…&tab=legal` · `?user=hq&page=person&person=RP0065` · `?user=hq&page=networks&network=NET003` ·
`?user=hq&page=review&card=86` · `?user=hq&page=audit` · `?user=si_mtm&page=case&case=PDP_2025_002` · add `&lang=te` for Telugu.
