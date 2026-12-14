# Jury test pack - u-FIR enhancements (December 2026)

Everything here is **invented** for testing. No real person, vehicle or phone number.

Start u-FIR first (see `CHANGES_JURY_ROUND.md` at the top of the project), open <http://localhost:8000/app/> and sign in with
**Quick login as Commissioner (HQ)**. To check the station view, sign out and pick a Sub-Inspector under *Demo accounts*.

| # | Feature | Walkthrough | Files used |
|---|---|---|---|
| 1 | Home: clickable metrics, insights, review queue | [01_home_metrics.md](01_home_metrics.md) | - |
| 2 | Ask u-FIR widget (bottom right) | [02_ask_ufir.md](02_ask_ufir.md) | - |
| 3 | Case work: register or upload a case file, compare with existing cases | [03_case_work.md](03_case_work.md) | `case_work/sample_fir_3_en.txt`, `.docx` |
| 4 | All review items in one list | [04_review_list.md](04_review_list.md) | - |
| 5 | All patterns on one page, with the decision pathway | [05_patterns.md](05_patterns.md) | - |
| 6 | Reports: report builder, clickable counts, monthly report, weekly digest | [06_reports.md](06_reports.md) | `reports/report_layout_monthly_review.json` |
| 7 | Department forms: a station's own forms (build, upload, fill, generate) | [07_department_forms.md](07_department_forms.md) | `forms/station_seizure_memo_template.docx`, `forms/custom_form_seizure_memo.json` |
| 8 | Trust: audit log picture and chain check | [08_trust_audit.md](08_trust_audit.md) | - |
| 9 | Phone screens and Telugu | [09_phone_and_telugu.md](09_phone_and_telugu.md) | - |

Automated checks for the same features: `tests/test_jury_round.py` (run on an invented register in a temporary folder;
it never touches the demo data):

```bash
.venv/bin/python -m pytest -q tests/test_jury_round.py
```

Figures quoted in the walkthroughs are what the HQ view of the demo register (`UFIR_STORE=demo2`) showed on 14 Dec 2026.
Generating a document adds one entry to the audit log, so the entry numbers you see will be higher.

To present everything in one go, use the showcase pack: `demo/showcase/` (a 20-minute script and an automated check of the
whole demo).
