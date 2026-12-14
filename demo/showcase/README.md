# u-FIR showcase pack

Everything needed to present u-FIR end to end, and to check beforehand that every feature works on the site you will present on.
All inputs are invented or come from the pseudonymised Department test register; no real person, vehicle or phone number.

| File | What it is |
|---|---|
| [SHOWCASE_SCRIPT.md](SHOWCASE_SCRIPT.md) | The 20-minute route through all features: 14 stops, what to click, what to say, what the audience sees (with the figures). |
| [run_showcase.py](run_showcase.py) | Automated check of the whole demo: ~100 checks over every screen's data, as Commissioner, district officer and Sub-Inspector; `--write` adds ~20 more that generate every document and upload the sample files. Standard library only. |
| [inputs/ask_questions.txt](inputs/ask_questions.txt) | 35 Ask u-FIR questions in showcase order (English, Telugu, Telugu in English letters), each asked as the right role. |

Files used from elsewhere in `demo/` (not copied here):

| File | Used for |
|---|---|
| `demo/new_fir/sample_fir_en.txt`, `sample_fir_te.txt`, `sample_fir_2_en.txt` | Register a new case from an FIR file (English and Telugu) |
| `demo/jury_tests/case_work/sample_fir_3_en.docx` (`.txt`) | The same from a Word file |
| `demo/jury_tests/forms/station_seizure_memo_template.docx` | Upload a station's own Word form |
| `demo/jury_tests/forms/custom_form_seizure_memo.json` | Make a station form field by field (API body) |
| `demo/jury_tests/reports/report_layout_monthly_review.json` | Report builder: load a saved layout |

## Run the check

Local (start u-FIR first: `tools/run_v3_mac.sh`):

```bash
python3 demo/showcase/run_showcase.py
```

The hosted demo:

```bash
python3 demo/showcase/run_showcase.py --base https://ufir-production.up.railway.app
```

With documents and uploads:

```bash
python3 demo/showcase/run_showcase.py --write
```

It prints PASS / FAIL with the time and the figure each screen shows, then writes `showcase_output/showcase_report.md`.
With `--write`, the generated Word, Excel and zip files are saved next to it. Exit code 0 means every check passed.

What it writes on the site: each Ask question adds one audit entry (counts only), as on screen. `--write` also adds one
audit entry per document, a New FIR draft per uploaded sample (the original file is not kept), and makes and then removes
two station forms named "Showcase check - …". The hosted demo wipes all of that on its next restart.

Last runs, 14 Dec 2026, with `--write`: on this laptop (`demo2`) **119 of 119 checks passed**, Ask u-FIR median 7 ms
(slowest 111 ms); on <https://ufir-production.up.railway.app> **119 of 119 passed**, Ask u-FIR median 236 ms (slowest 650 ms,
including the round trip over the internet). The checker retries once if a hosted site drops a connection.
