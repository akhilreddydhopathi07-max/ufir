// P10 — u-FIR proposal deck (16:9). Run from the repository root:
//   python3 proposal/build/make_images.py && node proposal/build/build_deck.js
// Writes proposal/u-FIR_CittaAI_Proposal.pptx. Every number on a slide comes from reports/*.md or PROGRESS.md (see Appendix B).
// Placeholders the team must fill are written as {{...}} and highlighted in yellow; fill them in PLACEHOLDERS below and rebuild,
// or edit the .pptx directly.
"use strict";
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..", "..");
const IMG = path.join(__dirname, "img");
const OUT = path.join(ROOT, "proposal", "u-FIR_CittaAI_Proposal.pptx");

const PLACEHOLDERS = {
  LIVE_DEMO_LINK: "{{LIVE_DEMO_LINK}}",
  VIDEO_LINK: "{{VIDEO_LINK}}",
  GITHUB_LINK: "{{GITHUB_LINK}}",
  TEAM: ["{{TEAM: name, role, one line of experience}}", "{{TEAM: name, role, one line of experience}}",
         "{{TEAM: name, role, one line of experience}}", "{{TEAM: name, role, one line of experience}}"],
  ENTITY: "{{ENTITY: CittaAI, entity type, incorporation date, website}}",
  EMAIL: "{{EMAIL}}",
  PHONE: "{{PHONE}}",
};

// ---------- palette (dashboard: navy header #12355b, white background; one accent: amber) ----------
const NAVY = "12355B", INK = "1F2937", MUTED = "5B6472", PANEL = "F2F4F7", BORDER = "D0D7DE";
const AMBER = "B45309", HILITE = "FDE68A", TINT = "FFF7E6", WHITE = "FFFFFF", NAVY_SOFT = "C9D6E8";
const THEME = {
  name: "u-FIR", headFontFace: "Calibri", bodyFontFace: "Calibri",
  colors: { dk1: INK, lt1: WHITE, dk2: NAVY, lt2: PANEL, accent1: NAVY, accent2: AMBER, accent3: HILITE,
            accent4: MUTED, accent5: BORDER, accent6: TINT, hlink: NAVY, folHlink: MUTED },
};
const TE = "Nirmala UI";            // Telugu runs: Windows' Telugu UI font; the PDF render maps it to Noto Sans Telugu (embedded)
const W = 13.333, X0 = 0.5, XW = 12.333, Y0 = 1.72;

// ---------- helpers ----------
function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function img(slide, name, x, y, opts = {}) {
  const f = path.join(IMG, name + ".png");
  const s = pngSize(f);
  let w = opts.w, h = opts.h;
  if (w && !h) h = w * s.h / s.w;
  if (h && !w) w = h * s.w / s.h;
  slide.addImage({ path: f, x, y, w, h, altText: opts.alt || name, objectName: "img_" + name });
  if (opts.border !== false) {
    slide.addShape("rect", { x, y, w, h, fill: { type: "none" }, line: { color: BORDER, width: 0.75 }, objectName: "frame_" + name });
  }
  return { x, y, w, h };
}
function chip(slide, text, x, y, opts = {}) {
  const w = opts.w || (0.3 + text.length * 0.1);
  slide.addText(text, { x, y, w, h: 0.3, shape: "roundRect", rectRadius: 0.06, fill: { color: opts.fill || NAVY },
    color: opts.color || WHITE, fontSize: 11, bold: true, align: "center", valign: "middle", margin: 0, charSpacing: 1,
    isTextBox: true, objectName: "chip_" + text });
  return w;
}
function chips(slide, list) {      // requirement-code chips above the title (the deck's motif)
  let x = X0;
  for (const t of list) x += chip(slide, t, x, 0.34) + 0.12;
}
function title(slide, text) { slide.addText(text, { placeholder: "title" }); }
function stat(slide, num, label, x, y, w, opts = {}) {
  const ns = opts.numSize || 28;
  slide.addText(num, { x, y, w, h: opts.numH || 0.5, fontSize: ns, bold: true, color: opts.numColor || AMBER, margin: 0,
    valign: "bottom", isTextBox: true, objectName: "statnum_" + num });
  slide.addText(label, { x, y: y + (opts.numH || 0.5) + 0.03, w, h: opts.labelH || 0.5, fontSize: opts.labelSize || 14,
    color: INK, margin: 0, valign: "top", isTextBox: true, objectName: "statlabel_" + num });
}
function caption(slide, text, x, y, w, h = 0.4, opts = {}) {
  slide.addText(text, { x, y, w, h, fontSize: opts.size || 12, color: opts.color || MUTED, italic: !!opts.italic, margin: 0,
    valign: "top", isTextBox: true, objectName: opts.name || "caption" });
}
function placeholderBox(slide, text, x, y, w, h, size = 14, onDark = false) {
  if (!text.includes("{{")) {            // filled in: plain text, clickable when it is a link
    const link = /^https?:\/\//.test(text) ? text : (/^[^@\s]+@[^@\s]+$/.test(text) ? "mailto:" + text : null);
    slide.addText(link ? [{ text, options: { hyperlink: { url: link } } }] : text, { x, y, w, h, shape: "roundRect", rectRadius: 0.05,
      fill: { color: onDark ? WHITE : PANEL }, line: { color: onDark ? WHITE : BORDER, width: 0.75 }, color: NAVY, bold: true,
      fontSize: size, align: "left", valign: "middle", margin: [10, 10, 2, 2], isTextBox: true, objectName: "filled" });
    return;
  }
  slide.addText(text, { x, y, w, h, shape: "roundRect", rectRadius: 0.05, fill: { color: HILITE },
    line: { color: AMBER, width: 1, dashType: "dash" }, color: NAVY, bold: true, fontSize: size, align: "left",
    valign: "middle", margin: [10, 10, 2, 2], isTextBox: true, objectName: "placeholder" });
}
function table(slide, header, rows, x, y, colW, opts = {}) {
  const fs_ = opts.fontSize || 13;
  const head = header.map(t => ({ text: t, options: { bold: true, color: WHITE, fill: { color: NAVY }, fontSize: fs_ - 1,
    valign: "middle" } }));
  const body = rows.map((r, i) => r.map((c, j) => {
    const cell = typeof c === "object" && !Array.isArray(c) && c.text !== undefined ? c : { text: c };
    return { text: cell.text, options: Object.assign({ fontSize: fs_, color: INK, valign: "middle",
      fill: { color: i % 2 ? WHITE : PANEL } }, opts.colOpts ? opts.colOpts[j] || {} : {}, cell.options || {}) };
  }));
  slide.addTable([head, ...body], { x, y, w: colW.reduce((a, b) => a + b, 0), colW, rowH: opts.rowH,
    border: { type: "solid", pt: 0.5, color: BORDER }, margin: [3, 6, 3, 6], fontFace: "Calibri", autoPage: false,
    objectName: opts.name || "table" });
}
function iconRow(slide, iconData, head, body, x, y, w, opts = {}) {
  slide.addShape("ellipse", { x, y: y + 0.02, w: 0.5, h: 0.5, fill: { color: NAVY }, line: { color: NAVY }, objectName: "iconbg_" + head });
  slide.addImage({ data: iconData, x: x + 0.12, y: y + 0.14, w: 0.26, h: 0.26, objectName: "icon_" + head });
  const runs = Array.isArray(body) ? body : [{ text: body }];
  slide.addText([{ text: head, options: { bold: true, color: NAVY, breakLine: true, fontSize: opts.headSize || 15 } },
                 ...runs.map(r => ({ text: r.text, options: Object.assign({ color: INK, fontSize: opts.size || 14 }, r.options || {}) }))],
    { x: x + 0.65, y, w: w - 0.65, h: opts.h || 0.8, margin: 0, valign: "top", isTextBox: true, objectName: "iconrow_" + head });
}

async function icons() {
  const React = require("react");
  const RDS = require("react-dom/server");
  const sharp = require("sharp");
  const fa = require("react-icons/fa");
  const out = {};
  for (const n of ["FaLanguage", "FaCommentDots", "FaUserShield", "FaFileAlt", "FaLock", "FaLink", "FaServer", "FaFlask", "FaShieldAlt", "FaClipboardCheck", "FaProjectDiagram"]) {
    const svg = RDS.renderToStaticMarkup(React.createElement(fa[n], { color: "#FFFFFF", size: 256 }));
    const buf = await sharp(Buffer.from(svg)).png().toBuffer();
    out[n] = "image/png;base64," + buf.toString("base64");
  }
  return out;
}

async function main() {
  const ic = await icons();
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.theme = { headFontFace: "Calibri", bodyFontFace: "Calibri" };
  pres.title = "u-FIR — CittaAI proposal";
  pres.subject = "AI-Enabled Unified First Information Report (u-FIR) hackathon, AP Prohibition & Excise Department";
  pres.author = "CittaAI";
  pres.company = "CittaAI";

  pres.defineSlideMaster({ title: "COVER", background: { color: NAVY }, objects: [] });
  pres.defineSlideMaster({
    title: "CONTENT", background: { color: WHITE },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: X0, y: 0.7, w: XW, h: 0.95, fontSize: 26, bold: true,
          color: NAVY, valign: "top", align: "left", margin: 0, fontFace: "Calibri" }, text: "" } },
      { text: { text: "u-FIR · CittaAI · prototype on synthetic data — no real case records used",
          options: { x: X0, y: 7.08, w: 9, h: 0.28, fontSize: 10, color: MUTED, margin: 0 } } },
    ],
    slideNumber: { x: 12.33, y: 7.08, w: 0.5, h: 0.28, fontSize: 10, color: MUTED, align: "right", margin: 0 },
  });
  pres.defineSlideMaster({
    title: "APPENDIX", background: { color: WHITE },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: X0, y: 0.7, w: XW, h: 0.8, fontSize: 24, bold: true,
          color: NAVY, valign: "top", align: "left", margin: 0, fontFace: "Calibri" }, text: "" } },
      { text: { text: "u-FIR · CittaAI · appendix", options: { x: X0, y: 7.08, w: 9, h: 0.28, fontSize: 10, color: MUTED, margin: 0 } } },
    ],
    slideNumber: { x: 12.33, y: 7.08, w: 0.5, h: 0.28, fontSize: 10, color: MUTED, align: "right", margin: 0 },
  });

  const add = (section, master = "CONTENT") => pres.addSlide({ masterName: master, sectionTitle: section });

  // ======================= 1. Title =======================
  pres.addSection({ title: "Overview" });
  {
    const s = add("Overview", "COVER");
    s.addText("PROPOSAL  ·  AI-ENABLED UNIFIED FIRST INFORMATION REPORT (u-FIR)  ·  AP PROHIBITION & EXCISE DEPARTMENT",
      { x: X0, y: 0.55, w: XW, h: 0.35, fontSize: 12, color: NAVY_SOFT, bold: true, charSpacing: 1, margin: 0, isTextBox: true });
    s.addText("u-FIR: an AI layer that turns 5 years of Excise case files into searchable, connected, reviewable intelligence",
      { x: X0, y: 1.15, w: 11.2, h: 2.3, fontSize: 38, bold: true, color: WHITE, margin: 0, valign: "top", isTextBox: true,
        objectName: "cover_title" });
    s.addText([{ text: "u-FIR — ", options: { fontFace: "Calibri" } }, { text: "ఏకీకృత ప్రథమ సమాచార నివేదిక", options: { fontFace: TE } }],
      { x: X0, y: 3.55, w: 10, h: 0.5, fontSize: 20, color: HILITE, margin: 0, isTextBox: true, objectName: "cover_telugu" });
    s.addText([{ text: "CittaAI", options: { bold: true, fontSize: 26, color: WHITE, breakLine: true } },
               { text: "Working prototype on synthetic data · Telugu and English · built for on-premise use in the AP State Data Centre",
                 options: { fontSize: 15, color: NAVY_SOFT } }],
      { x: X0, y: 4.2, w: XW, h: 0.95, margin: 0, valign: "top", isTextBox: true, objectName: "cover_entity" });
    const labels = ["Live demo", "3-minute demo video", "Source code"];
    const vals = [PLACEHOLDERS.LIVE_DEMO_LINK, PLACEHOLDERS.VIDEO_LINK, PLACEHOLDERS.GITHUB_LINK];
    labels.forEach((l, i) => {
      const x = X0 + i * 4.18;
      s.addText(l, { x, y: 5.55, w: 3.9, h: 0.3, fontSize: 12, color: NAVY_SOFT, bold: true, margin: 0, isTextBox: true });
      placeholderBox(s, vals[i], x, 5.9, 3.9, 0.55, 15, true);
    });
    s.addText("Screeners: slide 2 maps each screening criterion to its evidence.", { x: X0, y: 6.75, w: XW, h: 0.3, fontSize: 12,
      color: NAVY_SOFT, margin: 0, isTextBox: true });
    s.addNotes("Fill the three links before submitting: the live demo (Streamlit Community Cloud, see DEPLOY.md), the unlisted video, and the repository.");
  }

  // ======================= 2. At a glance =======================
  {
    const s = add("Overview");
    title(s, "At a glance: every screening criterion is answered by something built, running and measured");
    const rows = [
      ["Innovation & AI Advancement (25%)", "Cross-script statistical entity resolution; graph analytics (leads vs links); a trained, explained risk model; retrieval over verified statutes; drafts with 0 unsupported lines", "5, 8–10"],
      ["Accuracy & Reliability (20%)", "Tuned on 2021–23, tested once on 2024–26: person F1 0.994 · resolution F1 0.991 · core sections P/R 1.00 · draft fact recall 95.4% — misses disclosed", "7–10, 15"],
      ["Usability & Accessibility (15%)", "Telugu and English on every screen; plain-language review cards; role-based views; officers keep writing exactly as they do today", "4, 13"],
      ["Scalability & Deployment (15%)", "One service layer behind a REST API and the dashboard; runs from a fresh clone; on-prem path; 3-district, 60-day pilot plan", "5, 16"],
      ["Impact Potential (15%)", "Drafts pre-fill 95.4% of knowable charge-sheet facts; 577,965 name pairs compared by machine → 114 review cards for officers", "10, 17"],
      ["Data Privacy & Security (10%)", "Role filter applied before retrieval: 0 leaked fields in 104 role-scoped answers; 20,847 AI outputs on a hash-chained audit log", "11, 14"],
    ];
    table(s, ["Screening criterion (weight)", "Our strongest evidence", "Slides"], rows, X0, Y0, [3.15, 7.98, 1.2],
      { fontSize: 15, rowH: [0.46, 0.78, 0.78, 0.78, 0.78, 0.78, 0.78], colOpts: [{ bold: true, color: NAVY }, {}, { align: "center", bold: true, color: AMBER }],
        name: "criteria_table" });
  }

  // ======================= 3. Problem =======================
  {
    const s = add("Overview");
    title(s, "The Department's problem: case knowledge is locked in free text and in individual memory");
    const quotes = ["“useful information … stays locked inside long descriptions”",
                    "“the same name is often spelled differently across records”",
                    "“without asking officers to change how they write them”"];
    const tags = ["The records today", "The matching problem", "The constraint"];
    quotes.forEach((q, i) => {
      const y = Y0 + i * 1.5;
      s.addShape("roundRect", { x: X0, y, w: 7.05, h: 1.3, rectRadius: 0.08, fill: { color: PANEL }, line: { color: PANEL }, objectName: "quote_bg" + i });
      s.addText(tags[i].toUpperCase(), { x: X0 + 0.3, y: y + 0.15, w: 6.5, h: 0.28, fontSize: 11, bold: true, color: AMBER, charSpacing: 1,
        margin: 0, isTextBox: true });
      s.addText(q, { x: X0 + 0.3, y: y + 0.45, w: 6.6, h: 0.7, fontSize: 21, italic: true, color: NAVY, margin: 0, valign: "top", isTextBox: true,
        objectName: "quote" + i });
    });
    caption(s, "Source: u-FIR challenge brief (AI Living Labs Foundation).", X0, 6.33, 7.05, 0.3, { size: 11 });
    s.addShape("roundRect", { x: 8.0, y: Y0, w: 4.83, h: 4.3, rectRadius: 0.08, fill: { color: NAVY }, line: { color: NAVY }, objectName: "answer_bg" });
    s.addText("OUR ANSWER", { x: 8.35, y: Y0 + 0.3, w: 4.2, h: 0.3, fontSize: 12, bold: true, color: HILITE, charSpacing: 2, margin: 0, isTextBox: true });
    s.addText("An AI layer over records as officers write them: evidence-linked facts, people connected across spellings, and suggestions officers confirm — in Telugu and English.",
      { x: 8.35, y: Y0 + 0.75, w: 4.2, h: 3.3, fontSize: 24, color: WHITE, margin: 0, valign: "top", isTextBox: true, objectName: "answer" });
  }

  // ======================= 4. What we built =======================
  {
    const s = add("Overview");
    title(s, "A working prototype covers all five capabilities and all five outcomes, on 300 synthetic cases");
    const st = [["300 · 1,017", "cases · documents, dated 2021–26"],
                ["3", "language modes: English, Telugu typed in English letters, Telugu script"],
                ["5 · 4 · 34", "planted networks · hotspots · repeat offenders to find"]];
    st.forEach(([n, l], i) => stat(s, n, l, X0, Y0 + i * 1.12, 6.3, { numSize: 30, labelSize: 15 }));
    const codes = ["C1", "C2", "C3", "C4", "C5", "O1", "O2", "O3", "O4", "O5"];
    s.addText("Built and running:", { x: X0, y: 5.2, w: 6.3, h: 0.3, fontSize: 13, bold: true, color: NAVY, margin: 0, isTextBox: true });
    codes.forEach((c, i) => chip(s, "✓ " + c, X0 + (i % 5) * 1.0, 5.55 + Math.floor(i / 5) * 0.4, { w: 0.88 }));
    caption(s, "Right: the Case page in Telugu — the Telugu FIR with every extracted fact highlighted where it was found.", X0, 6.42, 6.3, 0.5, { size: 12 });
    img(s, "hero_te", 7.15, Y0, { h: 5.15, alt: "u-FIR Case page in Telugu showing a Telugu FIR with extracted facts highlighted" });
  }

  // ======================= 5. Architecture =======================
  {
    const s = add("Overview");
    title(s, "One pipeline turns the files officers already write into scoped, evidence-linked, audited answers");
    img(s, "arch", X0, 1.68, { w: 8.8, border: false, alt: "u-FIR architecture: existing records, AI understanding, case intelligence, officers; foundations: officer-in-the-loop, audit log, role-based access, on-prem" });
    const notes = [["FaProjectDiagram", "Explainable AI today", "Statistical identity matching across scripts, graph network detection, spatial clustering, a trained risk model and statute retrieval; every output traceable", 0.05, 2.1],
                   ["FaServer", "Model-ready", "An on-prem open-weight model plugs into the same interface in the pilot", 2.3, 1.25],
                   ["FaLink", "One service layer", "API and dashboard give the same role-scoped answers", 3.7, 1.1]];
    notes.forEach(([i, h, b, dy, hh]) => iconRow(s, ic[i], h, b, 9.55, Y0 + dy, 3.28, { h: hh, size: 14 }));
  }

  // ======================= 6. Requirements coverage =======================
  {
    const s = add("Overview");
    title(s, "Every capability and outcome in the brief is built, measured and shown — nothing is a mock-up");
    const ok = { text: "✓", options: { align: "center", bold: true, color: AMBER, fontSize: 15 } };
    const rows = [
      ["C1 · O1  Messy files → structured, searchable data", ok, "Person F1 0.994; vehicles, sections, dates 1.000; 7.6% of facts to review", "7"],
      ["C2  Understand a case quickly", ok, "Summary + timeline in English and Telugu; every sentence cites its facts", "10"],
      ["C3  Suggest legal sections", ok, "0 of 4,393 outside the verified index; core sections P/R 1.00 / 1.00", "9"],
      ["C4 · O3  Repeat offenders and networks", ok, "Resolution F1 0.991; 5 of 5 networks; repeat offenders P 0.92 / R 1.00", "8"],
      ["C5 · O2  Diaries and charge sheets drafted", ok, "95.4% of knowable facts pre-filled; 0 of 7,650 lines unsupported", "10"],
      ["O4  Crime hotspots", ok, "4 of 4 planted hotspots found, 0 false clusters", "11"],
      ["O5  Chatbot answering by role", ok, "104 role-scoped answers, 0 leaked fields; every question audited", "11"],
      ["Existing records, unchanged", ok, "3 language modes read as written; language detection 0.998", "7"],
      ["Name variations", ok, "Pair recall: Telugu script 0.994, transliteration 0.983 (test slice)", "8"],
      ["Every AI decision logged", ok, "20,847 AI outputs on a hash-chained log; chain verified", "14"],
      ["Results via API or dashboard", ok, "FastAPI + Streamlit on one service layer; fresh-clone test passed", "16"],
      ["Risk prediction, > 90% pilot target", ok, "ROC-AUC 0.82; accuracy 0.77 = 'flag no one' — reported, not hidden", "12"],
    ];
    table(s, ["Requirement (brief)", "Built", "Measured result (2024–26 test cases unless noted)", "Slide"], rows, X0, Y0,
      [4.2, 0.75, 6.38, 1.0], { fontSize: 13, rowH: 0.385, colOpts: [{ bold: true, color: NAVY }, {}, {}, { align: "center" }], name: "coverage_table" });
    caption(s, "✓ = built and running in the prototype. Sources for every number: Appendix B.", X0, 6.78, XW, 0.28, { size: 11 });
  }

  // ======================= 7. C1/O1 extraction =======================
  pres.addSection({ title: "Capabilities" });
  {
    const s = add("Capabilities");
    chips(s, ["C1 · O1", "EXTRACTION"]);
    title(s, "Facts come out of Telugu, English and mixed files with their source text — person F1 0.994 on unseen cases");
    img(s, "evidence", X0, Y0, { w: 6.6, alt: "Telugu FIR with highlighted evidence spans and the extracted-facts table" });
    caption(s, "Telugu FIR: every highlight is an extracted fact, with field and confidence on hover.",
      X0, 5.15, 6.6, 0.5, { size: 12 });
    stat(s, "0.998", "language-mode detection · Telugu-script person F1 0.980", X0, 5.75, 6.6, { numSize: 22, numH: 0.38, labelH: 0.35, labelSize: 13 });
    stat(s, "0.994", "person F1 on the 2024–26 test cases", 7.45, Y0, 2.6, { numSize: 30, labelSize: 13, labelH: 0.5 });
    stat(s, "1.000", "vehicles · phones · sections · dates · quantities", 10.15, Y0, 2.68, { numSize: 30, labelSize: 13, labelH: 0.5 });
    stat(s, "7.6%", "of facts sent to review; auto-accepted precision 1.0", 7.45, 2.95, 5.4, { numSize: 30, labelSize: 13, labelH: 0.3 });
    s.addText("Stress test (hardening tuned on 2021–23 only)", { x: 7.45, y: 3.95, w: 5.4, h: 0.3, fontSize: 13,
      bold: true, color: NAVY, margin: 0, isTextBox: true });
    table(s, ["Text condition", "Person F1 before → after", "Auto-accept precision", "To review"], [
      ["Clean", "0.994 → 0.994", "1.0", "7.6%"],
      ["Lowercase", "0.211 → 0.994", "1.0", "41.7%"],
      ["No punctuation", "0.863 → 0.951", "0.998", "8.1%"],
      ["3% typos", "0.810 → 0.864", { text: "0.931", options: { bold: true, color: AMBER } }, "13.9%"],
    ], 7.45, 4.3, [1.45, 1.75, 1.2, 0.98], { fontSize: 12, rowH: 0.34, name: "robustness_table" });
    caption(s, "0.931 misses our 0.98 target — reported, not re-tuned.", 7.45, 6.12, 5.4, 0.3, { size: 12, color: AMBER });
  }

  // ======================= 8. C4/O3 networks =======================
  {
    const s = add("Capabilities");
    chips(s, ["C4 · O3", "REPEAT OFFENDERS · NETWORKS"]);
    title(s, "Five planted networks recovered across three districts — and no witness was ever merged into an accused");
    img(s, "network", X0, Y0, { w: 7.9, alt: "Coastal network across three districts: persons resolved across spellings, shared vehicles and phones, one uncorroborated lead" });
    s.addText([{ text: "Leads vs links: ", options: { bold: true, color: NAVY } },
               { text: "one uncorroborated statement is a lead — shown, never used to connect groups.", options: { color: INK } }],
      { x: X0, y: 5.95, w: 7.9, h: 0.65, fontSize: 14, margin: 0, valign: "top", isTextBox: true, objectName: "leads_links" });
    const st = [["0.991", "pairwise F1, 2024–26 test slice (P 0.993 · R 0.988)"],
                ["0.994", "recall on Telugu-script spellings · initials 0.984 · transliteration 0.983"],
                ["0.92 / 1.00", "repeat offenders: precision / recall"],
                ["5 of 5", "networks found · Jaccard 0.67–1.00 · 0 spurious"],
                ["0", "witness → accused merges (role-aware gate)"]];
    st.forEach(([n, l], i) => stat(s, n, l, 8.75, Y0 + i * 1.02, 4.08, { numSize: 24, numH: 0.4, labelSize: 13, labelH: 0.55 }));
  }

  // ======================= 9. C3 legal =======================
  {
    const s = add("Capabilities");
    chips(s, ["C3", "LEGAL SECTIONS"]);
    title(s, "Section suggestions come only from verified statute text — 0 of 4,393 fall outside the index");
    img(s, "legal", X0, Y0, { h: 5.12, alt: "Legal section cards with verified statute text, official source link and consistency checks" });
    stat(s, "0 of 4,393", "suggestions outside the 82-entry verified index", 7.35, Y0, 5.48, { numSize: 28, labelSize: 14, labelH: 0.5 });
    stat(s, "1.00 / 1.00", "core charging sections, precision / recall · 147 test cases", 7.35, 2.85, 5.48, { numSize: 28, labelSize: 14, labelH: 0.5 });
    stat(s, "51 of 51", "ganja cases in the right NDPS quantity band", 7.35, 3.98, 5.48, { numSize: 28, labelSize: 14, labelH: 0.3 });
    s.addShape("roundRect", { x: 7.35, y: 5.0, w: 5.48, h: 1.05, rectRadius: 0.06, fill: { color: TINT }, line: { color: TINT }, objectName: "consistency_bg" });
    s.addText([{ text: "Consistency check — a supervisor and prosecutor aid", options: { bold: true, color: NAVY, breakLine: true } },
               { text: "Flags cited sections the facts don't support, and supported ones not cited — for review, never as officer error.", options: { color: INK } }],
      { x: 7.55, y: 5.1, w: 5.1, h: 1.0, fontSize: 14, margin: 0, valign: "top", isTextBox: true, objectName: "consistency" });
    caption(s, "Offence→section map awaits legal-cell validation.", 7.35, 6.2, 5.48, 0.3, { size: 12 });
  }

  // ======================= 10. C2 + C5/O2 =======================
  {
    const s = add("Capabilities");
    chips(s, ["C2", "C5 · O2", "SUMMARY · DRAFTS"]);
    title(s, "A cited case summary in seconds, and a charge-sheet draft that leaves blanks instead of guessing");
    const a = img(s, "summary", X0, Y0, { w: 5.55, alt: "Case summary and timeline built from stored facts" });
    const b = img(s, "draft", 6.25, Y0, { h: a.h, alt: "Charge-sheet draft with sources, yellow blanks for the officer and an identity warning" });
    caption(s, "Every summary sentence lists its source facts.", X0, Y0 + a.h + 0.1, 5.55, 0.5, { size: 12 });
    caption(s, "Yellow = blank for the officer; A2 carries an identity warning.", 6.25, Y0 + a.h + 0.1, b.w + 0.2, 0.75, { size: 12 });
    const x = 9.95, w = 2.88;
    stat(s, "95.4%", "of knowable charge-sheet facts pre-filled (55 test cases)", x, Y0, w, { numSize: 30, labelSize: 13, labelH: 0.6 });
    stat(s, "0 of 7,650", "draft lines without a source", x, 2.95, w, { numSize: 26, labelSize: 13, labelH: 0.35 });
    stat(s, "8.8", "blanks per charge sheet on average", x, 3.85, w, { numSize: 26, labelSize: 13, labelH: 0.35 });
    s.addText([{ text: "[to be filled by officer]", options: { fontFace: "Calibri", breakLine: true } }, { text: "= ", options: { fontFace: "Calibri" } },
               { text: "[అధికారి నింపాలి]", options: { fontFace: TE } }],
      { x, y: 4.8, w, h: 0.75, fontSize: 13, color: NAVY, bold: true, fill: { color: HILITE }, margin: 6, valign: "middle", isTextBox: true, objectName: "blank_te" });
    caption(s, "Of all facts, including officer-only fields: 76.2%.", x, 5.7, w, 0.95, { size: 11 });
  }

  // ======================= 11. O5 + O4 =======================
  {
    const s = add("Capabilities");
    chips(s, ["O5", "O4", "ASK u-FIR · HOTSPOTS"]);
    title(s, "Same question, two roles: the SI gets only what Machilipatnam may see — 0 leaked fields in 104 answers");
    s.addText("Sub-Inspector, Machilipatnam station", { x: X0, y: Y0, w: 4.45, h: 0.28, fontSize: 13, bold: true, color: NAVY, margin: 0, isTextBox: true });
    s.addText("Commissioner (HQ), state", { x: 5.1, y: Y0, w: 4.45, h: 0.28, fontSize: 13, bold: true, color: NAVY, margin: 0, isTextBox: true });
    const a = img(s, "ask_si", X0, Y0 + 0.35, { w: 4.45, alt: "Ask u-FIR answer for the Sub-Inspector: one case plus request-access lines" });
    img(s, "ask_hq", 5.1, Y0 + 0.35, { w: 4.45, alt: "Ask u-FIR answer for HQ: all cases" });
    caption(s, "7 question types in English or Telugu (script or typed in English letters), scoped by the service layer, every question logged. Deterministic, explainable components today; on-prem open-weight LLM added in the pilot for free-form text and questions.",
      X0, Y0 + 0.35 + a.h + 0.15, 9.05, 1.05, { size: 14, color: INK });
    s.addText("O4 · Hotspots", { x: 9.85, y: Y0, w: 2.98, h: 0.28, fontSize: 13, bold: true, color: NAVY, margin: 0, isTextBox: true });
    const h = img(s, "hotspots", 9.85, Y0 + 0.35, { w: 2.98, alt: "Hotspot map with five detected clusters" });
    stat(s, "4 of 4", "planted hotspots found, 0 false clusters (≥\u00A05 cases within 1\u00A0km, fixed in advance)",
      9.85, Y0 + 0.35 + h.h + 0.15, 2.98, { numSize: 26, labelSize: 13, labelH: 1.3 });
  }

  // ======================= 12. Risk =======================
  {
    const s = add("Capabilities");
    chips(s, ["RISK", "PILOT TARGET > 90%"]);
    title(s, "Risk scores rank reoffenders better than a prior-cases rule (ROC-AUC 0.82 vs 0.69) — accuracy alone would mislead");
    const c = img(s, "risk", X0, Y0, { w: 7.7, alt: "Bar chart: model vs prior-cases rule vs no score on ROC-AUC, recall, recall at top 20%, F1, precision and accuracy" });
    s.addShape("roundRect", { x: X0, y: Y0 + c.h + 0.2, w: 7.7, h: 0.95, rectRadius: 0.06, fill: { color: NAVY }, line: { color: NAVY }, objectName: "guardrail_bg" });
    s.addText([{ text: "Guardrail: ", options: { bold: true, color: HILITE } },
               { text: "for prioritising review only — never arrest or bail on its own; every factor shown and contestable.", options: { color: WHITE } }],
      { x: X0 + 0.25, y: Y0 + c.h + 0.28, w: 7.25, h: 0.8, fontSize: 14, margin: 0, valign: "middle", isTextBox: true, objectName: "guardrail" });
    const pts = [["Minority class", "77% did not reoffend: flagging no one scores 0.77 accuracy too."],
                 ["Target", "> 90% pilot target adopted, reported with recall and 20%-budget recall."],
                 ["Bands are ranks", "High = top 10% per district: 64% of them reoffended (Low: 10%)."],
                 ["Never used", "Village, relation name, age, gender, caste, religion, community, phone."]];
    pts.forEach(([h, b], i) => s.addText([{ text: h, options: { bold: true, color: NAVY, breakLine: true } }, { text: b, options: { color: INK } }],
      { x: 8.55, y: Y0 + i * 1.12, w: 4.28, h: 1.0, fontSize: 15, margin: 0, valign: "top", isTextBox: true, objectName: "riskpt" + i }));
  }

  // ======================= 13. Usability =======================
  pres.addSection({ title: "Criteria" });
  {
    const s = add("Criteria");
    chips(s, ["USABILITY & ACCESSIBILITY"]);
    title(s, "Officers work in Telugu or English, in plain language, and never change how they write");
    const r = img(s, "review", X0, Y0, { w: 6.9, alt: "Identity review card in plain language with a Mixed — check each pair badge" });
    caption(s, "Plain-language review card; “Mixed — check each pair” when evidence conflicts.",
      X0, Y0 + r.h + 0.12, 6.9, 0.6, { size: 12 });
    iconRow(s, ic.FaLanguage, "Telugu ⇄ English everywhere", [{ text: "Screens, summaries, drafts, review cards: " },
      { text: "కేసు · సమీక్ష జాబితా · ఆడిట్ లాగ్", options: { fontFace: TE, color: NAVY } }], 7.75, Y0, 5.08, { h: 1.05 });
    iconRow(s, ic.FaCommentDots, "Plain language", "Reasons in words; no raw scores or codes", 7.75, Y0 + 1.25, 5.08, { h: 1.0 });
    iconRow(s, ic.FaUserShield, "Role-based views", "SI, CI, District, HQ see their own jurisdiction", 7.75, Y0 + 2.45, 5.08, { h: 1.0 });
    iconRow(s, ic.FaFileAlt, "Nothing new to fill in", "Typed, scanned, Telugu or mixed files read as written", 7.75, Y0 + 3.65, 5.08, { h: 1.0 });
  }

  // ======================= 14. Privacy & security =======================
  {
    const s = add("Criteria");
    chips(s, ["DATA PRIVACY & SECURITY"]);
    title(s, "Nothing outside an officer's jurisdiction is retrieved, and every AI output sits on a tamper-evident log");
    const a = img(s, "si_blocked", X0, Y0, { w: 6.3, alt: "Sub-Inspector opening a case from another district sees only a request-access message" });
    img(s, "audit", X0, Y0 + a.h + 0.2, { w: 6.3, alt: "Audit log: chain intact — 20,847 entries re-hashed and linked" });
    iconRow(s, ic.FaUserShield, "Filter before retrieval", "Leak tests over every service function: 0 out-of-jurisdiction fields", 7.2, Y0, 5.63, { h: 0.95 });
    iconRow(s, ic.FaLock, "Tamper-evident audit", "20,847 AI outputs + every officer decision; any change is detected (hash chain)", 7.2, Y0 + 1.05, 5.63, { h: 0.95 });
    iconRow(s, ic.FaServer, "On-prem", "AP State Data Centre; no case data leaves the Department", 7.2, Y0 + 2.1, 5.63, { h: 0.95 });
    iconRow(s, ic.FaShieldAlt, "Minimal personal data", "Synthetic data only in development; pilot logs mask names, phones, vehicles", 7.2, Y0 + 3.15, 5.63, { h: 0.95 });
  }

  // ======================= 15. How we measured =======================
  {
    const s = add("Criteria");
    chips(s, ["ACCURACY & RELIABILITY"]);
    title(s, "Numbers you can check: tuned on 2021–23, tested once on 2024–26, every miss reported");
    const steps = ["Synthetic data with an answer key", "Pipeline never reads the answer key", "Tune on 2021–23 cases (153)", "Run 2024–26 cases once (147)", "Report misses and corrections"];
    steps.forEach((t, i) => {
      const x = X0 + i * 2.49;
      s.addText(t, { x, y: Y0, w: 2.33, h: 0.95, shape: "roundRect", rectRadius: 0.06, fill: { color: i === 3 ? NAVY : PANEL },
        color: i === 3 ? WHITE : NAVY, bold: true, fontSize: 14, align: "center", valign: "middle", margin: 6, isTextBox: true, objectName: "step" + i });
      if (i < steps.length - 1) s.addText("›", { x: x + 2.33, y: Y0, w: 0.16, h: 0.95, fontSize: 20, color: AMBER, bold: true, align: "center", valign: "middle", margin: 0, isTextBox: true });
    });
    table(s, ["What we checked or disclosed", "Result"], [
      ["Stress test: lowercase, no punctuation, 3% typos", "Re-run on every extraction field; person F1 0.994 / 0.951 / 0.864 after hardening"],
      ["Disclosed after the test run: draft evaluation", "Rule for officer-only fields extended to s.193 BNSS (the new-code s.173 CrPC); as-run 86.7% kept on file"],
      ["Disclosed in a later task: decoy seizures", "Narrative decoy rule added; decoy item recall 0.333 → 1.000, before/after both reported"],
      ["Target missed, not re-tuned", "3% typos: auto-accept precision 0.931 against a 0.98 target"],
    ], X0, 2.95, [4.6, 7.73], { fontSize: 13, rowH: [0.4, 0.5, 0.5, 0.5, 0.5], colOpts: [{ bold: true, color: NAVY }, {}], name: "disclosure_table" });
    s.addShape("roundRect", { x: X0, y: 5.6, w: 9.3, h: 1.1, rectRadius: 0.06, fill: { color: TINT }, line: { color: TINT }, objectName: "caveat_bg" });
    s.addText([{ text: "Caveat: ", options: { bold: true, color: AMBER } },
               { text: "the same team built the synthetic data and the rules, so clean scores mainly show coverage of known writing styles; the stress tests probe messier text, and the pilot measures accuracy on real records.", options: { color: INK } }],
      { x: X0 + 0.2, y: 5.68, w: 8.9, h: 0.95, fontSize: 14, margin: 0, valign: "middle", isTextBox: true, objectName: "caveat" });
    stat(s, "178", "automated tests, all passing", 10.1, 5.55, 2.73, { numSize: 34, numH: 0.6, labelSize: 14, labelH: 0.5 });
  }

  // ======================= 16. Scalability & deployment =======================
  {
    const s = add("Criteria");
    chips(s, ["SCALABILITY & DEPLOYMENT"]);
    title(s, "From laptop prototype to statewide without changing the design — only capacity and integrations grow");
    const hdr = ["", "Prototype (now)", "Pilot: 3 districts · 5–10 users · 60 days", "Statewide"];
    table(s, hdr, [
      ["Runs on", "One machine; fresh-clone deploy tested", "Small server in the AP State Data Centre", "More extraction workers and model servers"],
      ["Data and store", "Synthetic data; SQLite", "3 districts' records in batch, new cases daily; PostgreSQL", "All districts; graph database; row-level security"],
      ["AI layer", "Deterministic, explainable components today", "On-prem open-weight LLM added for free-form text and questions, behind the same interface", "Same, scaled; officer decisions as training signal"],
      ["Integration", "REST API + dashboard", "API for Department systems", "CCTNS / ICJS adapters; drift and per-district fairness monitoring"],
    ], X0, Y0, [1.9, 2.95, 3.9, 3.58], { fontSize: 13, rowH: [0.42, 0.55, 0.62, 0.75, 0.62], colOpts: [{ bold: true, color: NAVY }, {}, {}, {}], name: "scale_table" });
    s.addText("60-day pilot plan", { x: X0, y: 4.95, w: 6, h: 0.3, fontSize: 14, bold: true, color: NAVY, margin: 0, isTextBox: true });
    const phases = [["Weeks 1–2", "Ingest the 3 districts' records · measure baselines", 2],
                    ["Weeks 3–6", "Daily use by 5–10 officers · their accept / edit / reject decisions calibrate thresholds", 4],
                    ["Weeks 7–8", "Evaluate against the agreed targets, including the >90% risk target; decide on rollout", 2]];
    let x = X0;
    phases.forEach(([wk, txt, n], i) => {
      const w = XW * n / 8 - 0.08;
      s.addText(wk, { x, y: 5.32, w, h: 0.38, fill: { color: i === 1 ? NAVY : PANEL }, color: i === 1 ? WHITE : NAVY, bold: true, fontSize: 13,
        align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: "phase" + i });
      s.addText(txt, { x, y: 5.78, w, h: 0.85, fontSize: 13, color: INK, margin: 0, valign: "top", isTextBox: true, objectName: "phase_txt" + i });
      x += w + 0.08;
    });
  }

  // ======================= 17. Impact =======================
  {
    const s = add("Criteria");
    chips(s, ["IMPACT"]);
    title(s, "u-FIR takes re-reading, retyping and cross-district matching off officers' desks — the pilot will time the saving");
    const cards = [["92.4%", "of facts auto-accepted at 1.0 precision (2,909 of 3,149) — no manual data entry"],
                   ["95.4%", "of knowable charge-sheet facts pre-filled in the draft"],
                   ["577,965 → 114", "name pairs compared by machine → review cards for officers"]];
    cards.forEach(([n, l], i) => {
      const y = Y0 + i * 1.65;
      s.addShape("roundRect", { x: X0, y, w: 5.6, h: 1.5, rectRadius: 0.06, fill: { color: PANEL }, line: { color: PANEL }, objectName: "impact_bg" + i });
      stat(s, n, l, X0 + 0.25, y + 0.1, 5.15, { numSize: 28, numH: 0.5, labelSize: 14, labelH: 0.8 });
    });
    s.addText("Pilot metrics — baselines first, no savings claimed in advance", { x: 6.45, y: Y0, w: 6.38, h: 0.3, fontSize: 14, bold: true,
      color: NAVY, margin: 0, isTextBox: true });
    table(s, ["Pilot metric", "Baseline (weeks 1–2)", "With u-FIR (weeks 3–8)"], [
      ["Time per case-diary entry", "Timed sample, current practice", "Same officers, same case types"],
      ["Time per charge sheet", "Timed sample, current practice", "Draft-to-filing time, blanks left"],
      ["Time to find an accused's prior cases", "Manual search across stations", "Search + Ask u-FIR"],
      ["Consistency of sections across stations", "Share of like cases charged alike", "Same measure on pilot cases"],
    ], 6.45, 2.1, [2.35, 2.0, 2.03], { fontSize: 13, rowH: [0.42, 0.7, 0.7, 0.7, 0.7], colOpts: [{ bold: true, color: NAVY }, {}, {}], name: "impact_table" });
    caption(s, "Accept / edit / reject rates come straight from the audit log.", 6.45, 5.5, 6.38, 0.6, { size: 13, color: INK });
  }

  // ======================= 18. Assumptions =======================
  pres.addSection({ title: "Delivery" });
  {
    const s = add("Delivery");
    title(s, "Six assumptions we made openly — each is a configuration change if the Department decides otherwise");
    table(s, ["#", "What we assumed", "What we confirm at pilot kickoff"], [
      ["1", "Risk = a person named in a new Excise case within 12 months", "Which risk definition and horizon the > 90% target applies to"],
      ["2", "Typed and scanned records in English, Telugu and transliterated text", "The real mix of formats and scripts; whether handwriting is included"],
      ["3", "Legal scope: AP Excise 1968, AP Prohibition 1995, NDPS 1985, BNS / BNSS / BSA 2023", "Further Acts and circulars; the IPC/CrPC → BNS/BNSS mapping source"],
      ["4", "Roles: Station SI, Circle Inspector, District Superintendent, HQ", "Exact roles and jurisdiction tree; who approves drafts and reads the audit trail"],
      ["5", "On-prem in the AP State Data Centre; synthetic data in development", "Hosting, GPU / CPU capacity and the approved model list"],
      ["6", "REST API now; CCTNS / e-Courts integration later", "Whether read access to CCTNS or e-Courts is in pilot scope"],
    ], X0, Y0, [0.5, 5.6, 6.23], { fontSize: 14, rowH: [0.44, 0.66, 0.66, 0.66, 0.66, 0.66, 0.66], colOpts: [{ align: "center", bold: true, color: AMBER }, {}, {}], name: "assumptions_table" });
    caption(s, "Also at kickoff: the three pilot districts, the 5–10 users and the baseline measures (slide 17).", X0, 6.4, XW, 0.3, { size: 13, color: INK });
  }

  // ======================= 19. Team =======================
  {
    const s = add("Delivery");
    title(s, "CittaAI built and tested this prototype end to end — the same team runs the pilot");
    s.addText("Team", { x: X0, y: Y0, w: 7.2, h: 0.3, fontSize: 14, bold: true, color: NAVY, margin: 0, isTextBox: true });
    PLACEHOLDERS.TEAM.forEach((t, i) => placeholderBox(s, t, X0, Y0 + 0.4 + i * 0.85, 7.2, 0.65, 15));
    s.addText("Entity", { x: 8.1, y: Y0, w: 4.73, h: 0.3, fontSize: 14, bold: true, color: NAVY, margin: 0, isTextBox: true });
    placeholderBox(s, PLACEHOLDERS.ENTITY, 8.1, Y0 + 0.4, 4.73, 1.35, 15);
    s.addText("Contact", { x: 8.1, y: 3.75, w: 4.73, h: 0.3, fontSize: 14, bold: true, color: NAVY, margin: 0, isTextBox: true });
    placeholderBox(s, PLACEHOLDERS.EMAIL, 8.1, 4.15, 4.73, 0.6, 15);
    placeholderBox(s, PLACEHOLDERS.PHONE, 8.1, 4.95, 4.73, 0.6, 15);
    caption(s, "Prototype, tests and reports: see the source-code link on slide 1.", X0, 5.6, 7.2, 0.4, { size: 13, color: INK });
  }

  // ======================= Appendix A: detailed architecture =======================
  pres.addSection({ title: "Appendix" });
  {
    const s = add("Appendix", "APPENDIX");
    title(s, "Appendix A — Detailed architecture: eight layers, three points where an officer decides");
    const box = (x, y, w, h, head, body, opt = {}) => {
      s.addShape("roundRect", { x, y, w, h, rectRadius: 0.06, fill: { color: opt.fill || PANEL }, line: { color: opt.line || BORDER, width: 1 }, objectName: "a_" + head });
      s.addText([{ text: head, options: { bold: true, color: opt.headColor || NAVY, fontSize: 13, breakLine: true } },
                 { text: body, options: { color: opt.color || INK, fontSize: 11 } }],
        { x: x + 0.1, y: y + 0.06, w: w - 0.2, h: h - 0.12, margin: 0, valign: "top", isTextBox: true, objectName: "at_" + head });
    };
    const arrow = (x1, y1, x2, y2) => s.addShape("line", { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1) || 0.001, h: Math.abs(y2 - y1) || 0.001,
      flipH: x2 < x1, flipV: y2 < y1, line: { color: MUTED, width: 1.25, endArrowType: "triangle" } });
    const Y1 = 1.6, H1 = 1.55, BW = 2.3, GAP = 0.2;
    const xs = [0, 1, 2, 3, 4].map(i => X0 + i * (BW + GAP));
    box(xs[0], Y1, BW, H1, "1 · Ingestion", "Files as written: typed, scanned (OCR), Telugu / English / mixed; script detection; transliteration + phonetic keys");
    box(xs[1], Y1, BW, H1, "2 · Extraction", "Persons, roles, places, vehicles, phones, seizures, sections, dates — each with source span + confidence. Explainable today; on-prem LLM via the same interface in the pilot");
    box(xs[2], Y1, BW, H1, "3 · Structured store", "Cases · documents · facts · evidence spans. SQLite now, PostgreSQL in the pilot");
    box(xs[3], Y1, BW, H1, "4 · Entity resolution", "Phonetic blocking · pairwise scoring · role-aware gate: a witness is never merged into an accused");
    box(xs[4], Y1, BW, H1, "5 · Knowledge graph", "Networks (links vs leads) · repeat offenders · stock-witness flag");
    for (let i = 0; i < 4; i++) arrow(xs[i] + BW, Y1 + H1 / 2, xs[i + 1], Y1 + H1 / 2);
    const OFF = { fill: TINT, line: AMBER, headColor: AMBER };
    box(xs[1], 3.55, BW, 0.95, "R1 · Fact review queue", "Only facts below confidence 0.8, by how often the record is used", OFF);
    box(xs[3], 3.55, BW, 0.95, "R2 · Identity review cards", "Only decisions that change status, a network or a recent case", OFF);
    arrow(xs[1] + BW / 2, Y1 + H1, xs[1] + BW / 2, 3.55);
    arrow(xs[3] + BW / 2, Y1 + H1, xs[3] + BW / 2, 3.55);
    // modules
    const MY = 4.85, MW = 7.3;
    s.addShape("roundRect", { x: X0, y: MY, w: MW, h: 1.35, rectRadius: 0.06, fill: { color: WHITE }, line: { color: NAVY, width: 1.25 }, objectName: "a_modules" });
    s.addText("6 · Officer-facing modules (each shows its evidence)", { x: X0 + 0.12, y: MY + 0.06, w: MW - 0.24, h: 0.3, fontSize: 13, bold: true, color: NAVY, margin: 0, isTextBox: true });
    const mods = ["C2 Summary & timeline", "C3 Legal (verified index)", "C5·O2 Drafts", "O4 Hotspots", "Risk, explained", "O5 Ask u-FIR"];
    mods.forEach((m, i) => s.addText(m, { x: X0 + 0.12 + (i % 3) * 2.37, y: MY + 0.42 + Math.floor(i / 3) * 0.45, w: 2.27, h: 0.38, shape: "roundRect", rectRadius: 0.05,
      fill: { color: PANEL }, color: INK, fontSize: 12, align: "center", valign: "middle", margin: 0, isTextBox: true, objectName: "mod" + i }));
    arrow(xs[2] + BW / 2, Y1 + H1, xs[2] + BW / 2, MY);
    s.addShape("line", { x: X0 + MW - 0.3, y: 4.66, w: xs[4] + 0.5 - (X0 + MW - 0.3), h: 0.001, line: { color: MUTED, width: 1.25 } });
    s.addShape("line", { x: xs[4] + 0.5, y: Y1 + H1, w: 0.001, h: 4.66 - (Y1 + H1), line: { color: MUTED, width: 1.25 } });
    arrow(X0 + MW - 0.3, 4.66, X0 + MW - 0.3, MY);
    box(8.05, MY, 2.25, 1.35, "R3 · Officer confirms", "Accept · edit · reject at the point of decision; the officer's version is kept", OFF);
    arrow(X0 + MW, MY + 0.68, 8.05, MY + 0.68);
    box(10.53, MY, 2.3, 0.58, "8 · Delivery", "REST API · dashboard (EN / TE)");
    box(10.53, MY + 0.66, 2.3, 0.76, "7 · Audit", "Hash-chained: every AI output and officer action");
    arrow(10.3, MY + 0.29, 10.53, MY + 0.29);
    arrow(10.3, MY + 1.04, 10.53, MY + 1.04);
    s.addText("Foundations: role-based scope (SI · CI · District · HQ) applied inside one service layer before any retrieval · on-prem, AP State Data Centre",
      { x: X0, y: 6.42, w: XW, h: 0.45, fill: { color: NAVY }, color: WHITE, fontSize: 13, bold: true, align: "center", valign: "middle", margin: 0,
        isTextBox: true, objectName: "foundations" });
  }

  // ======================= Appendix B: number sources =======================
  {
    const s = add("Appendix", "APPENDIX");
    title(s, "Appendix B — Where each number comes from (all files in the repository)");
    const L = [
      ["Cases · documents", "300 · 1,017", "extraction_eval.md"],
      ["Planted networks · hotspots · repeaters", "5 · 4 · 34", "PROGRESS.md (P3)"],
      ["Person F1 (test)", "0.994", "extraction_eval.md"],
      ["Vehicles, phones, sections, dates F1", "1.000", "extraction_eval.md"],
      ["Language-mode detection", "0.998", "extraction_eval.md"],
      ["Review load · auto-accept precision", "7.6% · 1.0", "extraction_eval.md"],
      ["Auto-accepted facts", "2,909 of 3,149", "extraction_eval.md"],
      ["Stress test person F1 (after)", "0.994 · 0.951 · 0.864", "extraction_eval.md"],
      ["3% typos auto-accept precision", "0.931", "extraction_eval.md"],
      ["Decoy item recall", "0.333 → 1.000", "extraction_eval.md (P5c)"],
      ["Resolution F1 (test slice)", "0.991", "resolution_eval.md"],
      ["Telugu-script · initials · translit. recall", "0.994 · 0.984 · 0.983", "resolution_eval.md"],
      ["Witness → accused merges", "0", "resolution_eval.md"],
      ["Repeat offenders P / R", "0.92 / 1.00", "resolution_eval.md"],
      ["Networks recovered", "5 of 5 · 0.67–1.00", "resolution_eval.md"],
    ];
    const R = [
      ["Candidate pairs → review cards", "577,965 → 114", "resolution_eval.md"],
      ["Suggestions outside verified index", "0 of 4,393 (82 entries)", "legal_eval.md"],
      ["Core sections P / R (test)", "1.00 / 1.00", "legal_eval.md"],
      ["NDPS quantity band", "51 of 51", "legal_eval.md"],
      ["Draft fact recall (test)", "95.4% · 76.2% of all", "draft_eval.md"],
      ["Draft recall as first run", "86.7%", "draft_eval_asrun.md"],
      ["Unsupported draft lines (test)", "0 of 7,650", "draft_eval.md"],
      ["Blanks per draft", "8.8 · 5.9 (diary)", "draft_eval.md"],
      ["Ask u-FIR answers · leaked fields", "104 · 0", "PROGRESS.md (P9c)"],
      ["Hotspots found · false clusters", "4 of 4 · 0", "hotspots_eval.md"],
      ["Risk ROC-AUC model · rule", "0.82 · 0.69", "risk_eval.md"],
      ["Accuracy model · flag no one", "0.77 · 0.77", "risk_eval.md"],
      ["Recall at 20% budget · bands", "0.45 · High 64%, Low 10%", "risk_eval.md"],
      ["Audit log entries · leak tests", "20,847 · 0 fields", "PROGRESS.md (P9a)"],
      ["Automated tests", "178", "PROGRESS.md (P10b)"],
    ];
    const cw = [2.75, 1.7, 1.55];
    table(s, ["Number", "Value", "Source (reports/)"], L, X0, 1.5, cw, { fontSize: 10.5, rowH: 0.31, colOpts: [{}, { bold: true, color: NAVY }, { color: MUTED }], name: "sources_left" });
    table(s, ["Number", "Value", "Source (reports/)"], R, X0 + 6.33, 1.5, cw, { fontSize: 10.5, rowH: 0.31, colOpts: [{}, { bold: true, color: NAVY }, { color: MUTED }], name: "sources_right" });
    caption(s, "Dev = cases dated 2021–23; test = cases dated 2024–26, run once. PROGRESS.md is in the repository root; all other files are in reports/.", X0, 6.62, XW, 0.3, { size: 10.5 });
  }

  await pres.writeFile({ fileName: OUT });
  try {   // optional: write the palette into the theme too (needs the pptx skill's helper; the deck itself uses explicit colours)
    const helper = process.env.PPTX_APPLY_THEME;
    if (helper && fs.existsSync(helper)) { await require(helper).applyTheme(OUT, THEME); }
  } catch (e) { console.warn("theme not applied:", e.message); }
  console.log("wrote", OUT);
}

main().catch(e => { console.error(e); process.exit(1); });
