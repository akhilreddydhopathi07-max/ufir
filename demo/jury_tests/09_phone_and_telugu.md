# 9. Phone screens and Telugu

| Step | Do | Expect |
|---|---|---|
| 1 | Make the browser narrow (or open on a phone, under 760 px wide) | The sidebar shows as icons, the header shrinks, every new page fits the width with no sideways scrolling (tables scroll inside their own box). |
| 2 | Ask u-FIR on a phone | The button shows only 🤖; the panel fits the screen. |
| 3 | Select **తెలుగు** in the header | Every new screen, button and message is in Telugu (the new strings are in `web/src/strings/jury.json`; please have a native speaker review them). |
| 4 | Dark mode (moon button) | All new colours have dark versions; every text colour pair passes WCAG AA (`tools/ui_v3_contrast.py`). |
