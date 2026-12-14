# 7. Department forms - a station's own forms

Open *Case work* -> **Department forms** -> tab **Station's own forms** (`/app/forms?tab=custom`). The *Department forms* tab is unchanged.

| Step | Do | Expect |
|---|---|---|
| 1 | **Make a new form**: name it, pick stations (HQ may choose *All stations*), **Add the common fields**, add a field *written by the officer*, **Save the form** | The form appears as a card: "8 fields, 7 filled from the register". |
| 2 | **Fill for a case** -> pick a case | Every field pre-filled from that case's FIR fields, with the source shown (register column and fact id). Edit any value. |
| 3 | **Generate the form (.docx)** -> **Download** | A Word table form; the page shows the audit entry number. |
| 4 | **Upload a Word form (.docx)** -> `forms/station_seizure_memo_template.docx` | "8 fields, 7 filled from the register" (`{{remarks}}` is left for the officer). |
| 5 | Fill it for a case and generate | The station's **own layout** comes back with the blanks filled - paragraphs, the table and the footer. |
| 6 | **Change** / **Remove** | Only HQ or the station that made the form may; removing keeps it in the audit log. |
| 7 | Sign in as a Sub-Inspector of another station | A form made for Korukonda only is not listed. |
| 8 | Ask u-FIR -> `department forms` | The widget lists the same forms with direct links. |

API alternative: `POST /forms/custom` with the body in `forms/custom_form_seizure_memo.json` (headers `X-Role: HQ`, `X-User: hq.commissioner`).
Templates are stored in `data/custom_forms/` (not in git; `UFIR_CUSTOM_FORMS_DIR` moves it).
