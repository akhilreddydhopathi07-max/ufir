# Proposal deck build (P10)

```
python3 proposal/build/make_images.py      # crops + compresses the screenshots into proposal/build/img/ (not committed)
node proposal/build/build_deck.js          # writes proposal/u-FIR_CittaAI_Proposal.pptx (needs: npm install pptxgenjs react react-dom react-icons sharp)
```

Export to PDF with PowerPoint (File → Export → PDF) or LibreOffice (`soffice --headless --convert-to pdf proposal/u-FIR_CittaAI_Proposal.pptx`),
then check the size is under 4 MB. `python3 proposal/build/contact_sheet.py <folder of slide-NN.jpg> proposal/assets/deck_contact_sheet.png`
rebuilds the contact sheet from page images (`pdftoppm -jpeg -r 150 deck.pdf slide`).

**Placeholders.** Fill the values in `PLACEHOLDERS` at the top of `build_deck.js` and rebuild: a filled value loses its yellow highlight,
and links (https://…) and e-mail addresses become clickable. Or edit the .pptx directly in PowerPoint.

**Fonts.** Calibri for all text; Telugu runs use Nirmala UI (Windows). On Linux the PDF render maps Nirmala UI to Noto Sans Telugu
(fontconfig alias), which is embedded in the PDF.

**Numbers.** Every number on a slide comes from `reports/*.md` or `PROGRESS.md`; Appendix B lists each one with its source.
