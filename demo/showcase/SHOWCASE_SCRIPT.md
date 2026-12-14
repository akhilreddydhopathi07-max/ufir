# u-FIR showcase script: the whole demo in about 20 minutes

A stop-by-stop route through every feature, for presenting u-FIR live. Each stop says where to click, what to say, and what
the audience should see. Figures are from the Department test register (`demo2`) as it stood on 14 Dec 2026. The live
site at <https://ufir-production.up.railway.app> runs the same store; it restarts clean on every deploy, so audit entry
numbers may differ.

**Before you start (2 minutes):**

1. Run the automated check against the site you'll present on. It should report every check passed:
   `python3 demo/showcase/run_showcase.py --base https://ufir-production.up.railway.app`
2. Open the site, choose **Quick login as Commissioner (HQ)**, and keep a second browser tab ready for the station officer.
3. Have these files open in Finder: `demo/new_fir/sample_fir_en.txt`, `demo/jury_tests/case_work/sample_fir_3_en.docx`,
   `demo/jury_tests/forms/station_seizure_memo_template.docx`, `demo/jury_tests/reports/report_layout_monthly_review.json`.
4. The questions to type are in `inputs/ask_questions.txt`, in this order.

Everything in the register is pseudonymised ("Test Accused-791"), and personal details are masked. Say so once at the start.

---

| # | Stop (time) | Click | Say | They should see |
|---|---|---|---|---|
| 1 | **Landing page** (1 min) | Open `/` | "One app for every Prohibition & Excise station: register, review, patterns, reports, forms, with an audit trail behind every answer." | Landing page with the app's own screens. **See the demo** goes to sign-in. |
| 2 | **Sign-in by role** (1 min) | *Quick login as Commissioner (HQ)* | "The demo has 17 accounts: the Commissioner, district officers and station Sub-Inspectors. Each sees only their own jurisdiction." | Home for all 14 stations: **5,098 cases, 761,170 L seized**. |
| 3 | **Home: every number opens its screen** (2 min) | Click **Cases**, then *By month*; back; click **Litres seized** | "Nothing on the home page is a dead number. Each one opens the list or chart behind it." | Metric pages with month and offence-type charts; the review queue on Home. |
| 4 | **Ask u-FIR** (3 min) | 🤖 **Ask u-FIR**, bottom right. Type: `top hotspots in my jurisdiction`, then `pending arrests in my station`, then `పెండింగ్ అరెస్టులు ఎన్ని` | "No language model. It reads the register directly, answers in milliseconds, cites its source and logs the question." | Answers in under a second, with *Continue with* follow-ups and *See it in full*. Telugu works, and so does Telugu typed in English letters (`pending arrestlu enni`). |
| 5 | **Hotspots on the map of Andhra Pradesh** (3 min) | Patterns › **Hotspots**. Press **+** twice, then **AP**; click marker **1**; click **See its 195 cases** | "222 hotspots: at least 5 cases of one offence within 1 km, ranked by how recent and serious they are. It's a prompt for patrol planning, not a forecast." | The state's districts, with mandals once zoomed in, and a km scale. The inset shows where you are in AP. Marker 1 is **Illicitly Distilled Liquor, 195 cases**, at Rajamahendravaram. The pop-up shows the details and the case list opens below. |
| 6 | **Data quality, caught** (1 min) | URL `/app/patterns/hotspots?station=CTP` | "Four Chintalapudi hotspots carry placeholder coordinates outside their district. The map draws them dashed at the station and says why, instead of hiding the problem." | 4 dashed markers fanned out around Chintalapudi; the pop-up note explains why. |
| 7 | **All patterns, one page** (2 min) | Patterns › **All patterns** | "Hotspots, where next, manufacturing belts, movement, co-accused groups, brand words and spike alerts, in decision order." | Cards with counts: **27 villages recently risen**, **6 belts**, **763 accused moved**, **26 groups**, **2 spike alerts** (Chintalapudi duty-paid liquor: 15 seen against 6 expected). |
| 8 | **Review lists** (2 min) | Review lists › **All review items** | "What needs an officer's eye: arrests pending, cases with no named accused, repeat accused, quantity and substance mismatches." | **1,321 arrests pending**, **390 cases with no named accused** (111 with a lead), **35 repeat accused**. Filters and a detail panel. |
| 9 | **One case, end to end** (2 min) | Search box `KRK`, open a case › *Legal* › *Forms* | "Facts read from the FIR with the evidence highlighted, law sections from a verified index, how similar cases were charged, and every Department form pre-filled." | Section suggestions such as **A.P. Excise Act s.34(a)**; *charged PA 7B r/w 8B, like 88% of similar cases*; forms FIR, charge sheet, advice, case diary, notice 35; **Case file** downloads a zip. |
| 10 | **Register a new case from a file** (2 min) | Sign in as **Sub-Inspector, Korukonda** (second tab) › Case work › **Register or upload a case** › upload `sample_fir_en.txt` | "The station uploads its FIR; u-FIR reads it, checks whether the accused are already known, and suggests the station and officer." | **23 facts read**, each with its evidence. Match step; register. The `.docx` sample reads **25 facts**; the Telugu sample reads **20**. |
| 11 | **Station's own forms** (1 min) | Case work › **Department forms** › *Upload a Word form (.docx)* › `station_seizure_memo_template.docx` | "Stations keep their own formats. u-FIR fills the placeholders from the FIR." | **8 placeholders found**; *Fill for a case* fills 7 of 8 and generates Word. |
| 12 | **Reports** (2 min) | Reports › **Report builder** › *Load a layout file* › `report_layout_monthly_review.json` › Generate; then **Weekly digest** | "Build the meeting report from any of 13 sections, reorder, rename and add notes; it comes out as Word." | Word file downloads; monthly review, station scorecards (14 stations) and the weekly digest. |
| 13 | **Trust** (1 min) | Trust › **Audit log**, then *Verify chain*; Trust › **AI components** | "Every answer, form and export is in a hash-chained audit log. Change one row and the check fails. Every analytic component states its method and how it was tested." | **Chain intact** over about 148,700 entries; 21 components with their 2025 and 2026 test figures. |
| 14 | **Phone and Telugu** (1 min) | Switch **తెలుగు**; narrow the browser or open on a phone | "Every screen in Telugu, and every screen fits a phone." | Telugu labels throughout; the map's pop-up becomes a bottom sheet on a phone. |

**Showing access control** (when asked): sign in as *Sub-Inspector, Korukonda*. Home shows **710 cases**; *District
officer, Eluru* shows **2,115**. *Yield by detecting unit* is Commissioner-only: a Sub-Inspector is refused.

**If something goes wrong:** run `run_showcase.py` against the site. It names the failing check and the screen behind it.
The site cold-starts in about 30 s after a deploy; open it a minute before presenting.

Deeper walkthroughs of each feature, with every step: `demo/jury_tests/01_*.md` to `09_*.md`.
