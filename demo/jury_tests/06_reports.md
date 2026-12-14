# 6. Reports - builder, clickable counts, monthly report, weekly digest

## Report builder (`/app/reports/builder`)

| Step | Do | Expect |
|---|---|---|
| 1 | Sidebar *Reports* -> **Report builder** | Left: the design. Right: a live preview with every section's count. |
| 2 | Rename a section, use ↑ ↓ to reorder, ✕ to remove | The preview follows at once. |
| 3 | *Add a missing section* -> pick a removed one, or **Write your own section** | The section is added; your text shows in the preview. |
| 4 | Add a note under a section | Shown under its heading. |
| 5 | Layout: Standard / Compact (one summary table) / Landscape; language English / తెలుగు | Preview and Word file follow. |
| 6 | Select a count badge in the preview (for example *1,321 →* on pending arrests) | Opens the screen behind the count, where the cases can be checked or changed. |
| 7 | **Generate the report (.docx)** -> **Download** | A Word file marked "u-FIR report, not a Department form"; the page shows the audit entry number. |
| 8 | **Print or save as PDF** | Prints the preview only. |
| 9 | **Load a layout file** -> `reports/report_layout_monthly_review.json` | Title, sections, notes and the officer's section load. **Save layout to a file** writes the same format. |

## Monthly report and digest

| Step | Do | Expect |
|---|---|---|
| 1 | *Reports* -> **Monthly report**, pick a month | Select any row of the preview -> that month's cases of that offence type. *Customise in the report builder* opens the builder. |
| 2 | *Reports* -> **Weekly digest** | Four coloured cards with meters, a ring of the week's changes and a legend; select a card or colour to show only that block, again to show all. |
