"""P14: add the three "on your test data" slides to a COPY of the proposal deck (SUBMIT/ and the proposal deck are not touched).

Record of how proposal/u-FIR_CittaAI_Presentation_11Dec.pptx was made, so the slides can be rebuilt if a number changes:
  1. work.pptx = proposal/u-FIR_CittaAI_Proposal.pptx plus one extra layout "CONTENT_TESTDATA": a copy of the CONTENT layout
     (ppt/slideLayouts/slideLayout3.xml) whose footer reads "u-FIR · CittaAI · Department test data: accused pseudonymised,
     personal details masked", registered in [Content_Types].xml and in the slide master.
  2. sldnum.xml = the slide-number shape copied from any content slide of the deck.
  3. This script (python-pptx) adds slides 19-21 on that layout, before the appendices, so the slide numbers quoted on
     slides 2 and 6 stay right. The 20 original slides keep the synthetic-data footer.
Every number on the three slides comes from reports/testdata/P12_validation.md and P13_improvements.md.
Paths below are the ones used in the build session; adjust the picture path to proposal/assets/testdata_ranked_hotspots_top20.png.
"""
from pptx import Presentation
from pptx.util import Emu, Pt, Inches
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
NAVY, INK, MUTE, LINE, TINT, AMBER, WHITE = (RGBColor.from_string(x) for x in ("12355B", "1F2937", "5B6472", "D0D7DE", "F2F4F7", "B45309", "FFFFFF"))
GREEN, GREY = RGBColor.from_string("067647"), RGBColor.from_string("667085")
prs = Presentation("work.pptx")
lay = next(l for l in prs.slide_layouts if l.name == "CONTENT_TESTDATA")
X0, W = 457200, 11277295

from lxml import etree
from xml.sax.saxutils import escape
TITLE_XML = """<p:sp xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:nvSpPr><p:cNvPr id="2" name="Title"/><p:cNvSpPr/><p:nvPr><p:ph idx="100" type="title" hasCustomPrompt="1"/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="457200" y="640080"/><a:ext cx="11277295" cy="868680"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln/></p:spPr><p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" rtlCol="0" anchor="t"/><a:lstStyle/><a:p><a:pPr algn="l" indent="0" marL="0"><a:buNone/></a:pPr><a:r><a:rPr lang="en-US" sz="2600" b="1" dirty="0"><a:solidFill><a:srgbClr val="12355B"/></a:solidFill><a:latin typeface="Calibri" pitchFamily="34" charset="0"/></a:rPr><a:t>%s</a:t></a:r></a:p></p:txBody></p:sp>"""


NS = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
SLDNUM = open("sldnum.xml", encoding="utf-8").read().replace("<p:sp>", "<p:sp %s>" % NS, 1)


def set_title(slide, t):
    for sh in list(slide.placeholders):
        sh._element.getparent().remove(sh._element)
    slide.shapes._spTree.insert(2, etree.fromstring(TITLE_XML % escape(t)))
    slide.shapes._spTree.append(etree.fromstring(SLDNUM.encode("utf-8")))


def text(slide, x, y, w, h, runs, size=13, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Emu(x), Emu(y), Emu(w), Emu(h)); tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0; tf.vertical_anchor = anchor
    paras = runs if isinstance(runs, list) else [runs]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); para.alignment = align
        for seg in (p if isinstance(p, list) else [p]):
            t, kw = (seg, {}) if isinstance(seg, str) else seg
            r = para.add_run(); r.text = t; f = r.font; f.name = "Calibri"; f.size = Pt(kw.get("size", size)); f.bold = kw.get("bold", bold); f.color.rgb = kw.get("color", color)
        if i:
            para.space_before = Pt(4)
    return tb


def card(slide, x, y, w, h, big, small, big_color=NAVY):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Emu(x), Emu(y), Emu(w), Emu(h)); s.adjustments[0] = 0.08
    s.fill.solid(); s.fill.fore_color.rgb = TINT; s.line.fill.background(); s.shadow.inherit = False
    text(slide, x + 137160, y + 91440, w - 274320, 420000, [(big, {"size": 24, "bold": True, "color": big_color})])
    text(slide, x + 137160, y + 91440 + 430000, w - 274320, h - 560000, small, size=11, color=INK)


def table(slide, x, y, w, col_w, rows, header, row_h=330000, size=11, status_col=None):
    shp = slide.shapes.add_table(len(rows) + 1, len(header), Emu(x), Emu(y), Emu(w), Emu(row_h * (len(rows) + 1)))
    t = shp.table
    tbl = shp._element.graphic.graphicData.tbl
    tbl.tblPr.remove(tbl.tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId")) if tbl.tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId") is not None else None
    t.first_row = True; t.horz_banding = False
    for i, cw in enumerate(col_w):
        t.columns[i].width = Emu(int(w * cw))
    def cell(r, c, val, bold=False, color=INK, fill=WHITE):
        ce = t.cell(r, c); ce.fill.solid(); ce.fill.fore_color.rgb = fill
        ce.margin_left = ce.margin_right = Emu(64008); ce.margin_top = ce.margin_bottom = Emu(36576); ce.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = ce.text_frame; tf.word_wrap = True; p = tf.paragraphs[0]; r_ = p.add_run(); r_.text = val
        r_.font.name = "Calibri"; r_.font.size = Pt(size); r_.font.bold = bold; r_.font.color.rgb = color
    for c, hname in enumerate(header):
        cell(0, c, hname, True, WHITE, NAVY)
    for r, row in enumerate(rows, 1):
        t.rows[r].height = Emu(row_h)
        for c, val in enumerate(row):
            if c == status_col:
                col = {"On the register": GREEN, "Partly": AMBER, "Synthetic only": GREY, "Not yet": AMBER}[val]
                cell(r, c, val, True, col, TINT if r % 2 == 0 else WHITE)
            else:
                cell(r, c, val, c == 0, NAVY if c == 0 else INK, TINT if r % 2 == 0 else WHITE)
    t.rows[0].height = Emu(row_h)
    return shp


# ---------------------------------------------------------------- (a) what we ran and the measured numbers
s = prs.slides.add_slide(lay)
set_title(s, "On your test data: every module ran on all 5,098 register cases, and the register now drives the screens")
cw, ch, gap = 2130000, 1230000, 130000
cards = [("5,098", "cases, 14 stations, 2 districts; every register column stored with its cell as evidence"),
         ("0 of 654", "out-of-scope requests answered with anything but \"restricted\", across 17 role sign-ins"),
         ("91 → 35", "ways of writing a charge reduced to 35 section-level patterns; no cell left unparsed"),
         ("222", "hotspots from the fixed rule (5+ cases of one type within 1 km), ranked for review"),
         ("148,578", "outputs on the hash-chained audit log; chain verified"),
         ("2.1 s", "slowest dashboard page on the test store; full build in 132 seconds")]
y0 = 1640000
for i, (b, sm) in enumerate(cards):
    card(s, X0 + (i % 2) * (cw + gap), y0 + (i // 2) * (ch + gap), cw, ch, b, sm)
pic_x = X0 + 2 * (cw + gap) + 60000
pic_w = X0 + W - pic_x
s.shapes.add_picture("/mnt/user-data/uploads/ap-hackathon/proposal/assets/testdata_ranked_hotspots_top20.png", Emu(pic_x + 150000), Emu(1600000), height=Emu(3950000))
text(s, X0, 5700000, W, 560000,
     [["Run on 9 Dec 2026. Tuned on 2025 cases, scored once on 2026 cases. Personal details are masked before anything is stored: ",
       ("878 place parts, 24 phone numbers and 66 vehicle numbers.", {"bold": True})],
      [("Sources: reports/testdata/P12_validation.md and P13_improvements.md.", {"color": MUTE, "size": 10})]], size=12)

# ---------------------------------------------------------------- (b) what works on the register vs what stays synthetic
s = prs.slides.add_slide(lay)
set_title(s, "What works on the register today, and what a register cannot show")
rows = [
    ("C1 · O1  Structured, searchable data", "On the register", "All register columns stored as facts with evidence. Free-text extractor is weak on register cells (section recall 0.32 on 2026 as built)."),
    ("C2  Understand a case quickly", "On the register", "Summary in English and Telugu for all 5,098 cases; no timeline: one date per case."),
    ("C3  Suggest legal sections", "Partly", "0 suggestions outside the verified index. Against what officers charged in 2026: precision 0.32, recall 0.57."),
    ("C4 · O3  Repeat offenders and networks", "Partly", "286 people in 2+ cases by pseudonymised ID. Matching across spellings and the 5 networks: synthetic only."),
    ("C5 · O2  Diaries and charge sheets", "Synthetic only", "A register row has no narrative and no charge sheet to check a draft against."),
    ("O4  Crime hotspots", "On the register", "222 ranked. Ranking is no better than a plain count at predicting 2026 (12.9% vs 12.1% at top 20)."),
    ("O5  Chatbot answering by role", "On the register", "135 of 135 test questions recognised, 98 with content; every question logged."),
    ("Telugu, scans, name variations", "Synthetic only", "The register is English only, with pseudonymised accused."),
    ("Audit log · API · dashboard", "On the register", "Chain verified; same service layer on either store."),
    ("Risk prediction", "Not yet", "Base rate 9.9%: flagging no one is 90.1% accurate. No score shown on the test data."),
]
table(s, X0, 1560000, W, (0.27, 0.13, 0.60), rows, ("Promised in the proposal", "Status", "Measured on the test register"), row_h=385000, size=11, status_col=1)
text(s, X0, 5870000, W, 300000, [("Synthetic only = shown in the demo on synthetic FIRs, clearly labelled. Nothing on this slide is estimated.", {"color": MUTE, "size": 10})])

# ---------------------------------------------------------------- (c) data issues and pilot asks
s = prs.slides.add_slide(lay)
set_title(s, "What the register showed us, and what we ask for the pilot")
half = (W - 300000) // 2
for k, (head, items) in enumerate((
    ("Found in the register", [
        ("1,920 cases", " carry one of three placeholder accused IDs (4, 7, 23); we never link them."),
        ("4 station–offence pairs", " charge differently from the common practice, e.g. Illicitly Distilled Liquor as 7A r/w 8(e) in 79% of one station's cases. For legal-cell review, not an error."),
        ("\"No.\" column", " rows sum to 2,369.07; the total row says 2,366."),
        ("153 cases", " cite rules or orders; texts of the IMFL, toddy and in-house rules and the Gur Order were not supplied."),
        ("700 place cells", " refer to third parties; 19 descriptions hold phone numbers, 63 vehicle numbers. All masked."),
    ]),
    ("Asked for the 60-day pilot", [
        ("FIR texts and case diaries", ", Telugu and scanned included, so extraction, summaries and drafts can be measured on real records."),
        ("How accused IDs were assigned", ": does one ID always mean one person?"),
        ("A station → circle list", ", to switch on the Circle Inspector view."),
        ("Legal-cell validation", " of the offence → section map, and a standard way to write sections."),
        ("The rule texts", " cited in the register, and the meaning of \"UDC\"."),
    ]))):
    x = X0 + k * (half + 300000)
    bg = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Emu(x), Emu(1560000), Emu(half), Emu(3700000)); bg.adjustments[0] = 0.03
    bg.fill.solid(); bg.fill.fore_color.rgb = TINT; bg.line.fill.background(); bg.shadow.inherit = False
    text(s, x + 182880, 1560000 + 137160, half - 365760, 330000, [(head, {"size": 16, "bold": True, "color": NAVY})])
    paras = [[(a, {"bold": True, "color": NAVY}), b] for a, b in items]
    tb = text(s, x + 182880, 1560000 + 560000, half - 365760, 3600000, paras, size=14)
    for p in tb.text_frame.paragraphs:
        p.space_before = Pt(9)
text(s, X0, 5400000, W, 280000, [("Full list: reports/testdata/DATA_ISSUES_for_Department.md (14 items).", {"color": MUTE, "size": 10})])

# move the three new slides to sit after slide 18 (before the appendices), so slide references on slides 2 and 6 stay right
lst = prs.slides._sldIdLst
ids = list(lst)
new = ids[-3:]
for e in new:
    lst.remove(e)
for i, e in enumerate(new):
    lst.insert(18 + i, e)
prs.save("u-FIR_CittaAI_Presentation_11Dec.pptx")
print(len(prs.slides))
