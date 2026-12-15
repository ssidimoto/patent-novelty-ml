// Builds notes/deck/project_course.pptx: a detailed course on the §102/§103 project (branch p2p3-claude).
// Numbers for charts and tables come from deck_data.json (exported from reports/*.csv).
// Run: npm install pptxgenjs (in any folder), then
//   NODE_PATH=<that folder>/node_modules PPTX_SKILL=<pptx skill folder, for apply_theme.js> node notes/deck/build_deck.js
const path = require("path");
const pptxgen = require("pptxgenjs");
const D = require("./deck_data.json");
const SKILL = process.env.PPTX_SKILL;
const { applyTheme } = require(path.join(SKILL, "scripts/apply_theme.js"));

const THEME = {
  name: "Examiner Ink",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B2A2F", lt1: "FFFFFF", dk2: "1F4E5A", lt2: "EEF4F3",
    accent1: "0E7C7B", accent2: "E0A526", accent3: "B23A48", accent4: "2F7A4B",
    accent5: "5A6E75", accent6: "7A5AA0", hlink: "0E7C7B", folHlink: "5A6E75",
  },
};
const H = THEME.colors; // hex, for hex-only options (charts, grid lines)

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.title = "Predicting §102 vs §103 rejections: project course";
pres.subject = "Patent novelty ML project, branch p2p3-claude";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

const FOOT = "§102 vs §103 project course · branch p2p3-claude · state of 15 Dec 2026";

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.9, w: 8.4, h: 1.9, fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", fontFace: THEME.headFontFace }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.0, w: 8.4, h: 2.0, fontSize: 18, color: C.background2, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "SECTION",
  background: { color: C.text1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 2.0, y: 2.55, w: 10.3, h: 1.1, fontSize: 38, bold: true, color: C.background1, valign: "middle", align: "left", fontFace: THEME.headFontFace }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 2.0, y: 3.75, w: 10.3, h: 1.9, fontSize: 18, color: C.background2, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.7, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.3, w: 9.9, h: 1.0, fontSize: 28, bold: true, color: C.text1, valign: "middle", align: "left", fontFace: THEME.headFontFace }, text: "" } },
    { text: { text: FOOT, options: { x: 0.6, y: 7.02, w: 8.0, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
  ],
  slideNumber: { x: 12.23, y: 7.02, w: 0.5, h: 0.3, fontSize: 10, color: H.accent5, align: "right" },
});

// ---------- helpers ----------
const clone = (o) => JSON.parse(JSON.stringify(o));
// mini markup: **bold**, _{sub}, ^{sup}
function runs(s, base = {}) {
  const out = [];
  s.split(/(\*\*[^*]+\*\*)/g).forEach((p) => {
    if (!p) return;
    const b = clone(base); let t = p;
    if (p.length > 4 && p.startsWith("**") && p.endsWith("**")) { b.bold = true; t = p.slice(2, -2); }
    const re = /(_\{[^}]+\}|\^\{[^}]+\})/g;
    let last = 0, m;
    while ((m = re.exec(t))) {
      if (m.index > last) out.push({ text: t.slice(last, m.index), options: clone(b) });
      const k = m[0];
      out.push({ text: k.slice(2, -1), options: Object.assign(clone(b), k[0] === "_" ? { subscript: true } : { superscript: true }) });
      last = re.lastIndex;
    }
    if (last < t.length) out.push({ text: t.slice(last), options: clone(b) });
  });
  return out;
}
// paragraphs: items are strings or {t, lvl, b, color, size, bullet}
function paras(items, o = {}) {
  const all = [];
  items.forEach((it, i) => {
    if (typeof it === "string") it = { t: it };
    const base = { paraSpaceAfter: o.gap === undefined ? 6 : o.gap };
    const useBullet = !(it.bullet === false || (o.bullet === false && it.bullet !== true));
    if (useBullet) base.bullet = { indent: 15 };
    if (it.lvl) base.indentLevel = it.lvl;
    if (it.b) base.bold = true;
    if (it.color) base.color = it.color;
    if (it.size) base.fontSize = it.size;
    if (it.italic) base.italic = true;
    // paragraph-level options only on the first run, or pptxgenjs starts a new paragraph at every run
    const fmt = {};
    ["bold", "color", "fontSize", "italic"].forEach((k) => { if (base[k] !== undefined) fmt[k] = base[k]; });
    const r = runs(it.t, fmt);
    ["paraSpaceAfter", "bullet", "indentLevel"].forEach((k) => { if (base[k] !== undefined) r[0].options[k] = clone(base[k]); });
    r[r.length - 1].options.breakLine = i < items.length - 1;
    all.push(...r);
  });
  return all;
}
function text(slide, items, o) {
  const content = typeof items === "string" ? runs(items) : paras(items, o);
  slide.addText(content, Object.assign({ isTextBox: true, fontSize: 14, color: C.text1, valign: "top", margin: [2, 4, 2, 4] }, o, { bullet: undefined, gap: undefined }));
}
const TAGC = {
  "VALIDATION": [C.accent1, C.background1], "TRAIN": [C.accent5, C.background1], "TRAIN + VAL": [C.accent5, C.background1],
  "PROPOSED": [C.accent2, C.text1], "DECIDED": [C.text2, C.background1], "NO-GO": [C.accent3, C.background1],
  "SUPPORTED": [C.accent4, C.background1], "NOT SUPPORTED": [C.accent3, C.background1], "PARTLY": [C.accent2, C.text1],
  "AI-READ": [C.accent6, C.background1], "TOY EXAMPLE": [C.accent5, C.background1], "REAL CASE": [C.accent1, C.background1],
  "NOT RUN YET": [C.accent3, C.background1], "BUILT": [C.accent4, C.background1], "VARIANT": [C.accent2, C.text1],
};
function tag(slide, label, x, y, w, h) {
  const [bg, fg] = TAGC[label];
  slide.addText(label, { isTextBox: true, shape: pres.shapes.ROUNDED_RECTANGLE, rectRadius: 0.06, x, y, w: w || 0.32 + 0.105 * label.length, h: h || 0.34, fill: { color: bg }, color: fg, fontSize: 11, bold: true, align: "center", valign: "middle", margin: 0 });
}
function titleTags(slide, labels) {
  let y = labels.length > 2 ? 0.3 : 0.42;
  labels.forEach((l) => { const w = 0.32 + 0.105 * l.length; tag(slide, l, 12.73 - w, y, w, 0.3); y += 0.37; });
}
function card(slide, x, y, w, h, head, body, o = {}) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: o.fill || C.background2 }, line: { color: o.fill || C.background2, width: 0 } });
  let ty = y + 0.12;
  if (head) {
    slide.addText(runs(head, { bold: true }), { isTextBox: true, x: x + 0.15, y: ty, w: w - 0.3, h: o.headH || 0.42, fontSize: o.headSize || 16, color: o.headColor || C.accent1, fontFace: THEME.headFontFace, valign: "top", margin: 0 });
    ty += (o.headH || 0.42) + 0.04;
  }
  if (body) text(slide, body, { x: x + 0.15, y: ty, w: w - 0.3, h: y + h - ty - 0.1, fontSize: o.size || 14, margin: 0, gap: o.gap, bullet: o.bullet });
}
function circleNum(slide, n, x, y, d, o = {}) {
  slide.addText(String(n), { isTextBox: true, shape: pres.shapes.OVAL, x, y, w: d, h: d, fill: { color: o.fill || C.accent1 }, color: o.color || C.background1, fontSize: o.size || 16, bold: true, align: "center", valign: "middle", margin: 0, fontFace: THEME.headFontFace });
}
function stat(slide, x, y, w, big, label, o = {}) {
  slide.addText(big, { isTextBox: true, x, y, w, h: o.bigH || 0.85, fontSize: o.bigSize || 40, bold: true, color: o.color || C.accent1, fontFace: THEME.headFontFace, margin: 0, valign: "bottom" });
  text(slide, label, { x, y: y + (o.bigH || 0.85) + 0.04, w, h: o.labelH || 0.75, fontSize: o.labelSize || 13, color: C.accent5, margin: 0 });
}
function arrow(slide, x, y, w) {
  slide.addShape(pres.shapes.RIGHT_ARROW, { x, y, w: w || 0.32, h: 0.3, fill: { color: C.accent5 }, line: { color: C.accent5, width: 0 } });
}
// table: rows of cells (string or {t, ...opts}); header row styled
function table(slide, header, rows, o) {
  const fs = o.fontSize || 12;
  const hdr = header.map((h) => ({ text: runs(h, { bold: true }), options: { fill: { color: C.text1 }, color: C.background1, bold: true, fontSize: fs, valign: "middle" } }));
  const body = rows.map((r, ri) => r.map((c) => {
    const cell = typeof c === "object" ? c : { t: String(c) };
    const opts = { fontSize: fs, color: cell.color || C.text1, valign: "middle", fill: { color: cell.fill || (o.zebra && ri % 2 ? C.background2 : C.background1) } };
    if (cell.b) opts.bold = true;
    if (cell.align) opts.align = cell.align;
    return { text: runs(cell.t, cell.b ? { bold: true } : {}), options: opts };
  }));
  slide.addTable([hdr, ...body], { x: o.x, y: o.y, w: o.w, colW: o.colW, rowH: o.rowH, border: { type: "solid", pt: 0.5, color: "D3DDDB" }, margin: [3, 5, 3, 5], fontFace: THEME.bodyFontFace, autoPage: false });
}
const CH = { // shared chart styling (same look on every chart)
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt", titleFontFace: "+mn-lt",
  catAxisLabelColor: H.accent5, valAxisLabelColor: H.accent5, catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  dataLabelFontSize: 11, dataLabelColor: H.dk1, valGridLine: { color: "E1E8E6", size: 0.5 }, catGridLine: { style: "none" },
  showTitle: false, legendFontSize: 12, legendColor: H.dk1,
};
const chartOpts = (o) => Object.assign(clone(CH), o);

let SECTION = "";
function newSlide(title, tags) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: SECTION });
  s.addText(runs(title), { placeholder: "title" });
  if (tags) titleTags(s, tags);
  return s;
}
function section(n, title, body) {
  SECTION = `${n}. ${title}`;
  pres.addSection({ title: SECTION });
  const s = pres.addSlide({ masterName: "SECTION", sectionTitle: SECTION });
  circleNum(s, n, 0.85, 2.68, 0.85, { fill: C.accent2, color: C.text1, size: 28 });
  s.addText(title, { placeholder: "title" });
  s.addText(body, { placeholder: "body" });
  return s;
}
// round half to even on the stored decimals (matches the numbers quoted in the notes, e.g. 0.7445 -> 0.744)
function rnd(v, d) {
  const scale = Math.pow(10, d), n = Math.round(Math.abs(v) * scale * 10);
  let q = Math.floor(n / 10); const r = n % 10;
  if (r > 5 || (r === 5 && q % 2 === 1)) q += 1;
  return (v < 0 ? -1 : 1) * q / scale;
}
const f3 = (v) => (v === null || v === undefined ? "–" : rnd(v, 3).toFixed(3));
// differences: plain rounding of the stored value, sign kept from the unrounded value ("−0.000")
const sgn = (v, d = 3) => (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(d);
const ci = (lo, hi, d = 3) => `[${sgn(lo, d)}, ${sgn(hi, d)}]`;
const get = (arr, k, v) => arr.find((r) => r[k] === v);

// ======================================================================
// 0. Opening
// ======================================================================
SECTION = "0. Opening";
pres.addSection({ title: SECTION });
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: SECTION });
  s.addText("Predicting §102 vs §103 rejections from patent text", { placeholder: "title" });
  s.addText([
    { text: "A course on the whole project: question, data, measures, models, results", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 10 } },
    { text: "Branch p2p3-claude · state of 15 December 2026", options: { breakLine: true, fontSize: 15 } },
    { text: "All results are on training or validation data: the test set has not been run", options: { fontSize: 15 } },
  ], { placeholder: "body" });
  // stamp motif
  s.addShape(pres.shapes.OVAL, { x: 9.75, y: 1.75, w: 2.7, h: 2.7, fill: { color: C.text2 }, line: { color: C.accent2, width: 4 } });
  s.addText("§102", { isTextBox: true, x: 9.75, y: 2.6, w: 2.7, h: 1.0, fontSize: 40, bold: true, color: C.accent2, align: "center", valign: "middle", fontFace: THEME.headFontFace, margin: 0 });
  s.addShape(pres.shapes.OVAL, { x: 10.35, y: 4.0, w: 2.2, h: 2.2, fill: { color: C.text2 }, line: { color: C.background2, width: 3 } });
  s.addText("§103", { isTextBox: true, x: 10.35, y: 4.6, w: 2.2, h: 1.0, fontSize: 32, bold: true, color: C.background2, align: "center", valign: "middle", fontFace: THEME.headFontFace, margin: 0 });
  s.addNotes("Pre-read deck. Every number comes from reports/*.csv on branch p2p3-claude (exported to notes/deck/deck_data.json), DECISIONS.md and notes/overnight_status.md. Test set never opened.");
}
{
  const s = newSlide("The answer in one slide", ["VALIDATION"]);
  const L = D.ladder_core_lr;
  stat(s, 0.6, 1.45, 3.6, f3(get(L, "rung", "M0").auroc), "**M0**: claim-scope controls + art unit, subclass and half-year fixed effects");
  stat(s, 4.55, 1.45, 3.6, f3(get(L, "rung", "M5").auroc), "**M5**: + every novelty and similarity measure we built (R1–R5, N1, N4)");
  stat(s, 8.5, 1.45, 3.9, f3(get(L, "rung", "M7").auroc), "**M7**: + the examiner's and art unit's past rejection rates (N5)", { color: C.accent2 });
  s.addShape(pres.shapes.LINE, { x: 0.6, y: 3.3, w: 12.13, h: 0, line: { color: "D3DDDB", width: 1 } });
  text(s, [
    "**Target (conditional):** among claim 1s that get a prior-art rejection at the first office action, is it §102 (anticipation) or §103-only (obviousness)? AUROC 0.5 = chance, 1.0 = perfect.",
    "**Text novelty adds little:** +0.013 AUROC from M0 to M5. The gain is small everywhere and disappears under a random split.",
    "**Our new measures do not beat plain similarity:** element coverage N1 (gate G2) and examiner-relative novelty N4 (gate G3) are both proposed NO-GO.",
    "**The examiner's habits give the largest measured gain** (+0.057), strongest in H04W. Still, examiner and art-unit identity account for only 12–25% of the latent variance.",
    "Ladder numbers are on validation (2,533 applications, 687 examiners); the gates use training rows. The test set stays locked until the team pre-registers.",
  ], { x: 0.6, y: 3.45, w: 12.1, h: 3.4, fontSize: 15, gap: 9 });
  s.addNotes("Numbers: reports/ladder_val_core_lr.csv (M0 0.674, M5 0.687, M7 0.744) and reports/variance_shares_trainval.csv (residual share 0.755–0.885). 'Conditional' matters: noart claim 1s are dropped from the core contrast.");
}
{
  const s = newSlide("How this deck is organised");
  const secs = [
    ["The question", "§102 vs §103, research questions, hypotheses H1–H6"],
    ["Data and labels (P1)", "Sources, slice, claim-1 label, splits, leakage locks, audit, gate G1"],
    ["Classic measures (P2)", "Controls, Fleming, atypicality, Arts new words, examiner rates N5"],
    ["Text and retrieval (P3)", "Kuma pipeline, PaECTER, corpus, element coverage N1, examiner-relative N4"],
    ["How we evaluate", "Model ladder M0–M7, AUROC, examiner-clustered bootstrap"],
    ["Results", "Ladder, gates G2/G3, hypotheses, robustness, variance"],
    ["What it means", "Conclusions, limits, open decisions, file map, glossary"],
  ];
  secs.forEach(([t, d], i) => {
    const y = 1.5 + i * 0.74;
    circleNum(s, i + 1, 0.6, y, 0.52);
    s.addText(t, { isTextBox: true, x: 1.3, y: y - 0.04, w: 6.4, h: 0.34, fontSize: 17, bold: true, color: C.text1, fontFace: THEME.headFontFace, margin: 0 });
    s.addText(d, { isTextBox: true, x: 1.3, y: y + 0.3, w: 6.4, h: 0.3, fontSize: 13, color: C.accent5, margin: 0 });
  });
  card(s, 8.2, 1.45, 4.53, 5.3, "Status tags used on slides", null);
  const legend = [
    ["TRAIN", "computed on training rows (filed Jan 2011–Mar 2012)"],
    ["VALIDATION", "computed on validation rows (Apr–Jun 2012)"],
    ["PROPOSED", "a choice made overnight, to be confirmed by the team"],
    ["DECIDED", "agreed by the team"],
    ["NO-GO", "a gate failed: the plan's fallback applies"],
    ["VARIANT", "our version differs from the original paper"],
    ["AI-READ", "checked by Claude readers, not by a person"],
  ];
  legend.forEach(([l, d], i) => {
    const y = 2.05 + i * 0.66;
    tag(s, l, 8.4, y, 1.45);
    s.addText(d, { isTextBox: true, x: 9.98, y: y - 0.08, w: 2.6, h: 0.55, fontSize: 12, color: C.text1, valign: "middle", margin: 0 });
  });
}

// ======================================================================
// 1. The question
// ======================================================================
section(1, "The question", "What a §102 and a §103 rejection are, what we try to predict, and the six hypotheses behind the measures");
{
  const s = newSlide("Two legal grounds for rejecting a claim on prior art");
  card(s, 0.6, 1.5, 5.95, 3.55, "§102 · Anticipation (lack of novelty)", [
    "Every element of the claim is found in **one** earlier reference (MPEP 2131)",
    "The examiner asks: has this exact thing been done before?",
    "Novelty idea: local, configurational proximity to one document",
    "Our label: claim 1 is in a §102 rejection row → **y = 1**",
  ], { size: 15 });
  card(s, 6.78, 1.5, 5.95, 3.55, "§103 · Obviousness", [
    "Known elements **combined** in a predictable way (KSR v. Teleflex, 2007)",
    "Usually two or more references: 88.6% of our §103-only cases cite ≥ 2",
    "Novelty idea: familiarity of the combination",
    "Our label: claim 1 is in a §103 row and in no §102 row → **y = 0** (\"§103-only\")",
  ], { size: 15 });
  card(s, 0.6, 5.25, 12.13, 1.55, "Toy illustration", [
    "Claim: a cup comprising (a) a handle, (b) a lid and (c) a temperature sensor. One old patent shows a, b and c → **§102**. Patent 1 shows a + b, patent 2 shows c, and putting c on the cup is predictable → **§103**.",
  ], { bullet: false, size: 14, headColor: C.accent5 });
  tag(s, "TOY EXAMPLE", 11.1, 5.35, 1.5);
  s.addNotes("A §102/§103 rejection 'in the alternative' counts as §102 in our label. Peer-review analogy (PLAN §6): §102 ≈ 'this was done in paper X'; §103 ≈ 'a straightforward combination of A and B'.");
}
{
  const s = newSlide("Where our data sit in the life of an application");
  const xs = [0.95, 3.4, 5.85, 8.3, 10.75];
  s.addShape(pres.shapes.LINE, { x: 1.2, y: 2.25, w: 10.0, h: 0, line: { color: C.accent5, width: 2 } });
  const steps = [
    ["Filing date t_{i}", "Text measures may use only documents published before this date"],
    ["Publication (~18 months)", "We read this published text (HUPD), never the granted text"],
    ["First non-final rejection (CTNF)", "Median ~1.7 years after filing. **Our label is claim 1's fate here.** Examiner measures use only events before this date"],
    ["Later actions", "Final rejections, amendments: they judge amended claims, so we do not use them"],
    ["Grant or abandonment", "Outcome as of 2020: not our target"],
  ];
  steps.forEach(([h, d], i) => {
    circleNum(s, i + 1, xs[i] + 0.0, 2.0, 0.5, { fill: i === 2 ? C.accent2 : C.accent1, color: i === 2 ? C.text1 : C.background1 });
    s.addText(runs(h), { isTextBox: true, x: xs[i] - 0.6, y: 2.65, w: 2.25, h: 0.62, fontSize: 14, bold: true, color: C.text1, align: "center", valign: "top", margin: 0 });
    text(s, d, { x: xs[i] - 0.6, y: 3.3, w: 2.25, h: 1.6, fontSize: 12, color: C.accent5, align: "center", margin: 0 });
  });
  card(s, 0.6, 5.1, 12.13, 1.7, "What we predict, exactly", [
    "**Core target:** among claim 1s that receive a prior-art rejection at the first CTNF, predict §102 (1) vs §103-only (0). It is conditional: we do not predict whether claim 1 is rejected.",
    "**Secondary target (multi):** within §103-only, is every §103 ground based on ≥ 2 references? Little contrast (see the labels section).",
  ], { size: 14 });
}
{
  const s = newSlide("Research questions and the idea behind the measures");
  card(s, 0.6, 1.5, 5.95, 2.45, "RQ1 · Prediction", [
    "How well does information available **before the first office action** predict claim 1's rejection type?",
    "Measured as the AUROC gain over controls, over replicated literature measures and over a pure-text classifier",
  ], { size: 14 });
  card(s, 0.6, 4.1, 5.95, 2.7, "RQ2 · Expert novelty", [
    "Which idea of novelty tracks examiner judgments best: configurational, combinatorial or observer-relative?",
    "Does the answer differ between §102 and §103, and between fields?",
  ], { size: 14 });
  card(s, 6.78, 1.5, 5.95, 5.3, "Framing (Foster, Shi & Evans 2021)", [
    "Novelty = **surprise** relative to an observer's prior knowledge and search process. No single measure fits every context.",
    "Patent law gives each examiner two explicit models of novelty:",
    { t: "§102 → one reference covers the claim (configurational)", lvl: 1 },
    { t: "§103 → a familiar combination of references (combinatorial)", lvl: 1 },
    "**What would be new in our work:**",
    { t: "doctrine-mapped coverage of claim 1 by one vs two references (N1)", lvl: 1 },
    { t: "novelty relative to the examiner's own experience (N4)", lvl: 1 },
    { t: "search vs judgment: do we find the examiner's reference? (H5)", lvl: 1 },
    { t: "text vs examiner share of variance (H6)", lvl: 1 },
  ], { size: 14, gap: 5 });
}
{
  const s = newSlide("The hypotheses we test");
  table(s, ["#", "Hypothesis", "Supported if…"], [
    [{ t: "H1", b: true }, "§102 tracks single-reference coverage; §103 tracks two-reference coverage and combination familiarity", "A_{1} is the strongest predictor of §102 vs §103-only and beats generic max-similarity; within §103-only, A_{2} (jointly with A_{1}, net of a placebo) predicts multi-reference rejections"],
    [{ t: "H2", b: true }, "Replication of Tan (2023): unfamiliar inventions get **fewer** §102 rejections", "Negative unfamiliarity coefficient on \"has §102\" in a linear model with examiner fixed effects (Tan: −0.768)"],
    [{ t: "H4", b: true }, "Observer-relative familiarity adds power beyond global novelty", "Similarity to the examiner's own experience beats the same measure on a colleague's experience (placebo)"],
    [{ t: "H5", b: true }, "Examiner judgment is search-bounded", "Model error is much lower when our retrieval finds the reference the examiner cited"],
    [{ t: "H6", b: true }, "§103 has a larger examiner share than §102", "Examiner rates add more AUROC for §103 than for §102"],
  ], { x: 0.6, y: 1.5, w: 12.13, colW: [0.7, 5.0, 6.43], fontSize: 13, zebra: true });
  text(s, "H3 (field differences) and H7 (examiner time and experience) belong to the full plan and were not run. Gates: G1 = first-action-on-the-merits label, G2 = N1 validity, G3 = N4 placebo.", { x: 0.6, y: 6.2, w: 12.1, h: 0.6, fontSize: 13, color: C.accent5 });
}

// ======================================================================
// 2. Data and labels
// ======================================================================
section(2, "Data and labels (P1)", "Four sources, one slice of 26,810 applications, a claim-1 label read from office actions, and the locks that keep the test set clean");
{
  const s = newSlide("Four data sources, each with one job");
  const cards = [
    ["Office Action Research Dataset (Lu et al. 2017): labels", ["About 4.4M non-final (CTNF) and final (CTFR) rejections mailed 2008 to mid-2017", "Rejection rows with **claim_numbers**, art unit, references cited (form 892)", "No allowances: a missing row can mean allowed, not extracted or not yet acted on"]],
    ["PatEx (Public PAIR, BigQuery snapshot, Oct 2017): checks", ["Filing data, continuity parents, foreign priority", "transactions table for gate G1 (ends in early March 2016)", "Portal download needed an account we could not create, so BigQuery was used"]],
    ["HUPD (Suzgun et al. 2023): text and corpus", ["4.5M applications filed 2004–2018, **publication** text (abstract, claims), IPC codes, examiner name", "CPC is empty for 88% of 2011–12 filings, so we use IPC", "Trap: use decision_as_of_2020, not decision"]],
    ["Arts, Hou & Gomez (2021) raw text: R3", ["Title + abstract + claims of 6,252,916 granted US patents, 1969 to May 2018 (40.5 GB)", "Used to date when each word first appeared", "Their precomputed measures are **not** used (granted text, future data)"]],
  ];
  cards.forEach(([h, b], i) => {
    const x = 0.6 + (i % 2) * 6.18, y = 1.5 + Math.floor(i / 2) * 2.7;
    card(s, x, y, 5.95, 2.55, h, b, { size: 13, headSize: 15, headH: 0.5, gap: 4 });
  });
}
{
  const s = newSlide("Why applications filed in 2011 and 2012");
  // mini timeline 2004..2018
  const X0 = 0.9, X1 = 7.55, yr = (v) => X0 + (v - 2004) * (X1 - X0) / 14;
  for (let y = 2004; y <= 2018; y += 2) {
    s.addText(String(y), { isTextBox: true, x: yr(y) - 0.3, y: 5.95, w: 0.6, h: 0.3, fontSize: 11, color: C.accent5, align: "center", margin: 0 });
    s.addShape(pres.shapes.LINE, { x: yr(y), y: 1.6, w: 0, h: 4.3, line: { color: "E1E8E6", width: 0.75 } });
  }
  const bars = [
    ["HUPD applications", 2004, 2018.9, C.accent5],
    ["Lu office actions", 2008, 2017.5, C.accent5],
    ["PatEx transactions", 2004, 2016.2, C.accent5],
    ["Our filings", 2011, 2013, C.accent1],
    ["Their first actions (most)", 2012, 2015.5, C.accent2],
  ];
  bars.forEach(([l, a, b, col], i) => {
    const y = 1.75 + i * 0.62;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: yr(a), y, w: yr(b) - yr(a), h: 0.42, rectRadius: 0.05, fill: { color: col }, line: { color: col, width: 0 } });
    s.addText(l, { isTextBox: true, x: yr(a) + 0.08, y, w: Math.max(yr(b) - yr(a) - 0.1, 2.6), h: 0.42, fontSize: 12, bold: true, color: col === C.accent2 ? C.text1 : C.background1, valign: "middle", margin: 0 });
  });
  const marks = [["KSR", 2007.3], ["AIA", 2013.2], ["Alice", 2014.45]];
  marks.forEach(([l, v], i) => {
    s.addShape(pres.shapes.LINE, { x: yr(v), y: 4.9, w: 0, h: 0.95, line: { color: C.accent3, width: 2, dashType: "dash" } });
    s.addText(l, { isTextBox: true, x: yr(v) - 0.3, y: i === 1 ? 5.1 : 5.45, w: 0.6, h: 0.3, fontSize: 12, bold: true, color: C.accent3, align: "center", margin: 0, fill: { color: C.background1 } });
  });
  text(s, [
    "**One legal regime:** 99.98% of 2011–12 filings are pre-AIA, and KSR (2007) fixed the §103 standard before the window",
    "**Inside the office-action window:** first actions fall mostly in 2012–15, well before Lu's data end (mid-2017)",
    "**Avoided years:** 2010 (Lu's extraction covers only 64%) and 2014+ (prosecution histories cut off)",
    "**Alice (June 2014)** falls in the window: software fields G06F and G06Q are avoided because §101 rejections replace prior-art ones",
  ], { x: 8.25, y: 1.5, w: 4.48, h: 5.3, fontSize: 14, gap: 10 });
}
{
  const s = newSlide("Choosing the two fields: A61B and H04W", ["PROPOSED"]);
  const rows = D.phase0.map((r) => {
    const sel = r.ipc_main === "A61B" || r.ipc_main === "H04W";
    const c = (t, o = {}) => Object.assign({ t: String(t), fill: sel ? C.background2 : undefined, b: sel, align: "center" }, o);
    return [c(r.ipc_main, { align: "left" }), c(r.with_ctnf_2011.toLocaleString("en-US")), c(r.with_ctnf_2012.toLocaleString("en-US")), c(r.pct_102_among_art.toFixed(1)),
      c(r.pct_101_oa.toFixed(1), { color: r.pct_101_oa >= 10 ? C.accent3 : undefined }), c(r.pct_101_claim1.toFixed(1), { color: r.pct_101_claim1 >= 10 ? C.accent3 : undefined }), c(r.pct_us_cites.toFixed(1))];
  });
  table(s, ["IPC subclass", "Apps with a CTNF, 2011", "…, 2012", "§102 among art rejections (%)", "§101 at office-action level (%)", "§101 on claim 1 (%)", "US-document citations (%)"], rows,
    { x: 0.6, y: 1.5, w: 12.13, colW: [1.5, 1.6, 1.3, 2.0, 2.0, 1.73, 2.0], fontSize: 12, rowH: 0.34 });
  text(s, [
    "**Rule:** ≥ 4–5k applications a year with a CTNF; §102 and §103-only each ≥ 15%; §101 < 10%; ≥ 75% US citations; contrasting inventive processes (mechanical recombination in medical devices vs protocol claims in wireless)",
    "A61B and H04W fail the §101 rule at office-action level but pass on claim 1: Lu codes statutory double patenting as action type 101, which inflates the first figure. H01L and A61K pass everything and remain the full-plan extension",
    "Shares use filings before July 2012 only, so the choice never looked at test-window labels",
  ], { x: 0.6, y: 4.75, w: 12.13, h: 2.1, fontSize: 13, gap: 6 });
}
{
  const s = newSlide("From 4.5 million applications to a slice of 26,810");
  const P = D.pop_yield;
  const tiles = [
    [P[0].n, "HUPD applications, all years"],
    [P[1].n, "filed 1 Jan 2011 – 31 Dec 2012"],
    [P[3].n, "main IPC is A61B or H04W"],
    [P[4].n, "originals: no continuation flag"],
    [P[5].n, "pre-AIA"],
    [P[7].n, "PatEx: no CON / CIP / DIV parent"],
    [26810, "slice after dropping family conflicts (−119)"],
  ];
  tiles.forEach(([n, l], i) => {
    const x = 0.6 + i * 1.77;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: 1.5, h: 2.0, rectRadius: 0.08, fill: { color: i === 6 ? C.accent1 : C.background2 }, line: { color: C.background2, width: 0 } });
    s.addText(Number(n).toLocaleString("en-US"), { isTextBox: true, x: x + 0.05, y: 1.75, w: 1.4, h: 0.5, fontSize: 17, bold: true, color: i === 6 ? C.background1 : C.accent1, align: "center", margin: 0, fontFace: THEME.headFontFace });
    s.addText(l, { isTextBox: true, x: x + 0.08, y: 2.3, w: 1.34, h: 1.2, fontSize: 12, color: i === 6 ? C.background1 : C.text1, align: "center", valign: "top", margin: 0 });
    if (i < 6) arrow(s, x + 1.52, 2.45, 0.22);
  });
  card(s, 0.6, 4.0, 5.95, 2.8, "Why originals only", [
    "About 25% of 2011–12 filings are continuations: near-duplicate text, double-patenting rejections, and an examination that started earlier",
    "PatEx caught 5 continuations-in-part that HUPD's flag missed",
    "National-stage PCT entries are kept, with a flag (31.4% of the slice)",
  ], { size: 13 });
  card(s, 6.78, 4.0, 5.95, 2.8, "Small things that matter", [
    "9 applications are absent from PatEx: kept, with their PatEx fields missing (not 0)",
    "Examiner key = normalised HUPD examiner name, so P2 can follow the same examiner outside the slice (1,702 examiners in train + val)",
    "119 applications dropped because their family spans two splits (next slides)",
  ], { size: 13 });
  s.addNotes("reports/population_yield.csv and reports/family_stats.csv. Population rule in DECISIONS.md, 2026-12-08.");
}
{
  const s = newSlide("The core label: claim 1 at the first non-final rejection");
  const steps = [
    ["Find the first action", "Take the application's earliest non-final rejection (CTNF) by mail date in Lu et al."],
    ["Read the rejection rows", "Each row has a ground (§102, §103, §112, §101, double patenting…) and the claim numbers it covers, e.g. \"1-5, 9\""],
    ["Classify claim 1", "**102** if claim 1 is in any §102 row (§102/§103 in the alternative counts as 102) · **103only** if in a §103 row but no §102 row · **noart** otherwise"],
  ];
  steps.forEach(([h, d], i) => {
    const y = 1.55 + i * 1.3;
    circleNum(s, i + 1, 0.6, y, 0.6);
    s.addText(h, { isTextBox: true, x: 1.4, y: y - 0.05, w: 5.4, h: 0.38, fontSize: 17, bold: true, color: C.text1, fontFace: THEME.headFontFace, margin: 0 });
    text(s, d, { x: 1.4, y: y + 0.35, w: 5.4, h: 0.85, fontSize: 13, margin: 0 });
  });
  text(s, "The core contrast keeps 102 vs 103only; noart claim 1s (rejected only under §112/§101, objected to, or withdrawn by a restriction) are dropped and their share is reported. For H2 they count as zeros when claim 1 was examined.", { x: 0.6, y: 5.5, w: 6.2, h: 1.3, fontSize: 13, color: C.accent5 });
  card(s, 7.1, 1.5, 5.63, 5.3, "Why claim 1 at the first action", [
    "The first action is the examiner's first judgment on (nearly) the text we observe; later actions judge **amended** claims",
    "An application-level \"any §102\" mostly counts claims, not novelty",
    "Claim 1 aligns the label with the text our features are computed on",
    "§103-only is split into single- vs multi-reference with Lu's office-action fields cite103_eq1 / cite103_max. They are per action, not per claim, so the split is approximate",
  ], { size: 14, gap: 8 });
}
{
  const s = newSlide("Exclusions: from 26,810 applications to 14,229 labelled contrasts");
  const L = D.label_yield;
  const nm = (v) => (v === null || v === undefined || Number.isNaN(v) ? "–" : Number(v).toLocaleString("en-US"));
  const pick = [0, 1, 2, 3, 5, 6, 7, 11];
  const names = ["Slice applications", "with a CTNF in Lu et al.", "not two CTNFs on the earliest date", "no final rejection before the first CTNF",
    "claim 1 not cancelled in the publication", "claim 1 not cancelled at the first CTNF", "claim 1 text found by the parser", "core contrast: §102 or §103-only"];
  const rows = pick.map((k, i) => [{ t: names[i], b: i === 7 }, { t: nm(L[k].n), align: "right", b: i === 7 }, { t: nm(L[k].n_train), align: "right", b: i === 7 }, { t: nm(L[k].n_val), align: "right", b: i === 7 }, { t: i === 7 ? "not counted" : nm(L[k].n_test), align: "right", b: i === 7 }]);
  table(s, ["Step", "All", "Train", "Validation", "Test"], rows, { x: 0.6, y: 1.5, w: 7.6, colW: [3.6, 1.0, 1.0, 1.0, 1.0], fontSize: 12, rowH: 0.4, zebra: true });
  card(s, 8.5, 1.5, 4.23, 5.3, "Three new exclusions", [
    "**Cancelled in the publication:** 6.1% of published claim sets start \"1-15. (canceled) 16. …\". The office action's \"claim 1\" is then not the text we read",
    "**Cancelled at the first CTNF:** about 220 more; 92 of them also carry an art rejection on claim 1, a contradictory extraction",
    "**Parser failure:** claim 1 text not found",
    "Test counts of the contrast are not computed, so no test label is seen",
  ], { size: 13, gap: 7 });
  s.addNotes("reports/label_yield.csv. The 21,970 labelled applications include noart claim 1s; the core contrast keeps 102 and 103only (train 11,696, val 2,533).");
}
{
  const s = newSlide("What the labels look like", ["TRAIN + VAL"]);
  const p = D.phase0;
  const a = get(p, "ipc_main", "A61B"), w = get(p, "ipc_main", "H04W");
  s.addChart(pres.charts.BAR, [
    { name: "§102", labels: ["A61B", "H04W"], values: [a.pct_102_among_art, w.pct_102_among_art] },
    { name: "§103-only", labels: ["A61B", "H04W"], values: [a.pct_103only_among_art, w.pct_103only_among_art] },
  ], chartOpts({ x: 0.6, y: 1.5, w: 5.6, h: 4.0, barDir: "bar", barGrouping: "percentStacked", chartColors: ["7FC4C0", H.accent2], showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "0.0\"%\"", showLegend: true, legendPos: "b", valAxisHidden: true, valGridLine: { style: "none" }, catAxisLabelFontSize: 14 }));
  text(s, "Claim-1 art rejections at the first CTNF, filings before July 2012 (phase-0 table)", { x: 0.6, y: 5.55, w: 5.6, h: 0.5, fontSize: 12, color: C.accent5 });
  stat(s, 6.6, 1.45, 2.8, "0.548", "share of §102 in validation (A61B 0.64, H04W 0.48): the classes are balanced", { bigSize: 36, labelH: 1.0 });
  stat(s, 9.75, 1.45, 3.0, "88.6%", "of §103-only claim 1s are multi-reference; 3.9% single; 7.5% unclear", { bigSize: 36, labelH: 1.0, color: C.accent2 });
  card(s, 6.6, 3.65, 6.13, 3.15, "Consequence for H1's multi-reference test", [
    "Single-reference §103 is rare, so the multi target has almost no contrast: validation n = 1,075 with a base rate of 0.952 (52 single-reference cases)",
    "Its AUROC intervals span about 0.50–0.70: we report it, but it cannot settle anything",
    "Strict rule (PROPOSED): 1 if every §103 ground cites ≥ 2 references, 0 if the largest cites 1, missing if mixed",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("Splits, families and the locked test set", ["DECIDED", "PROPOSED"]);
  const seg = [["Train", "Jan 2011 – Mar 2012", "15,962", C.accent1, 5.6], ["Validation", "Apr – Jun 2012", "3,296", C.accent2, 1.3], ["Test (locked)", "Jul – Dec 2012", "7,552", C.accent3, 2.6]];
  let x = 0.6;
  const scale = 12.13 / 9.5;
  seg.forEach(([n, d, c, col, wv]) => {
    const w = wv * scale;
    s.addShape(pres.shapes.RECTANGLE, { x, y: 1.6, w, h: 0.95, fill: { color: col }, line: { color: C.background1, width: 2 } });
    s.addText([{ text: n + "  ", options: { bold: true, fontSize: 16 } }, { text: c + " apps", options: { fontSize: 14 } }], { isTextBox: true, x: x + 0.1, y: 1.62, w: w - 0.2, h: 0.5, color: col === C.accent2 ? C.text1 : C.background1, margin: 0, valign: "middle" });
    s.addText(d, { isTextBox: true, x: x + 0.1, y: 2.08, w: w - 0.2, h: 0.4, fontSize: 12, color: col === C.accent2 ? C.text1 : C.background1, margin: 0 });
    x += w;
  });
  text(s, "Split by filing date: the model always predicts later applications from earlier ones, as in real use.", { x: 0.6, y: 2.65, w: 12.1, h: 0.4, fontSize: 13, color: C.accent5 });
  card(s, 0.6, 3.2, 5.95, 3.6, "Families (PROPOSED): near-duplicates stay on one side", [
    "Family = union of PatEx continuity parents (incl. provisionals), foreign priority, identical abstracts and abstract TF-IDF cosine ≥ 0.9",
    "567 multi-member families (1,631 applications); the largest has 25",
    "A family spanning splits goes to its earliest member's split; later members are dropped (119)",
    "Model tuning uses 5-fold CV grouped by family",
  ], { size: 13, gap: 6 });
  card(s, 6.78, 3.2, 5.95, 3.6, "The test lock", [
    "Test-split rows of labels, office-action rows, citations and examiner history live in data/locked/, never read before the run",
    "The test run happens **once**, after a dated pre-registration commit; it refuses to run twice",
    "Validation is never used for tuning: C, thresholds and gates are chosen on training rows",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("Leakage: five rules every feature obeys");
  const rules = [
    ["As-of dates", "Text measures use only documents published before the filing date t_{i}. Examiner measures use only events before the first CTNF"],
    ["Provenance columns", "Each examiner or Arts feature ships a *_max_input_date column; tests check it is earlier than the cutoff for every row"],
    ["Outcomes are never features", "Examiner citations and references in the office action only evaluate retrieval (H5) and define the corpus neighbourhood"],
    ["Publication text only", "Granted text encodes the outcome, so Arts' precomputed values and forward measures are excluded"],
    ["Missingness test", "No feature may be missing at different rates in the two classes (> 5 points). It caught a real leak in G1: fixed effects alone gave AUROC 0.885, 0.643 after the fix"],
  ];
  rules.forEach(([h, d], i) => {
    const col = i < 3 ? 0 : 1, row = i < 3 ? i : i - 3;
    const x = 0.6 + col * 6.18, y = 1.5 + row * 1.78;
    circleNum(s, i + 1, x, y + 0.05, 0.5);
    s.addText(h, { isTextBox: true, x: x + 0.7, y: y, w: 5.2, h: 0.38, fontSize: 16, bold: true, color: C.text1, fontFace: THEME.headFontFace, margin: 0 });
    text(s, d, { x: x + 0.7, y: y + 0.42, w: 5.25, h: 1.25, fontSize: 13, margin: 0 });
  });
  card(s, 6.78, 5.06, 5.95, 1.74, "Enforced by tests", ["tests/test_leakage_real.py runs on both feature files: 10 pass; 1 known failure on the unused faom_art target (open item)"], { size: 13, bullet: false });
}
{
  const s = newSlide("Audit of 50 first actions: the labels match the letters", ["TRAIN", "AI-READ"]);
  stat(s, 0.6, 1.5, 3.7, "50 / 50", "labels agree with the office-action letter (κ = 1.00)");
  stat(s, 4.6, 1.5, 3.7, "47 / 49", "agree with what happened to the claim-1 text (95.9%, κ = 0.93)");
  stat(s, 8.6, 1.5, 4.1, "14 / 15", "multi-reference flag agrees (one letter mixes a journal article and a US publication)", { color: C.accent2 });
  card(s, 0.6, 3.5, 5.95, 3.3, "How it was done", [
    "25 A61B + 25 H04W training first actions, letters downloaded from the USPTO Open Data Portal",
    "Read by five Claude sub-agents that were not given our labels",
    "Each reader recorded the grounds applied to claim 1 and the number of §103 references",
  ], { size: 13, gap: 6 });
  card(s, 6.78, 3.5, 5.95, 3.3, "What it means", [
    "The 2 misses are noart rows whose claim-1 text was rejected under another claim number: the core contrast already drops noart",
    "This is not a human gold standard: a person should check a sample before the report (open item)",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("Gate G1: first action on the merits — checks passed, scope NO-GO", ["DECIDED", "NO-GO"]);
  text(s, "**Idea:** rebuild the first action on the merits from PatEx transactions, so that first-action allowances become a third class (none / §103-only / §102) and the target is no longer conditional.", { x: 0.6, y: 1.5, w: 12.1, h: 0.75, fontSize: 15 });
  stat(s, 0.6, 2.35, 2.8, "99.8%", "of train + val applications: first action found", { bigSize: 34 });
  stat(s, 3.65, 2.35, 2.8, "93.5%", "of those are CTNFs; 5.8% allowances, 0.4% Quayle", { bigSize: 34 });
  stat(s, 6.7, 2.35, 2.8, "94.8%", "usable 3-class labels: §102 48.4%, §103-only 36.5%, none 9.9%", { bigSize: 34 });
  stat(s, 9.75, 2.35, 2.98, "0.885→0.643", "AUROC of fixed effects alone, before and after fixing a leak", { bigSize: 30, color: C.accent3 });
  card(s, 0.6, 4.4, 12.13, 2.4, "Decision (8 Dec, scope choice)", [
    "Keep §102 vs §103-only as the only first-action target; faom_art (prior-art rejection vs none) stays exploratory and is not in the test run",
    "The leak: allowances have no CTNF in Lu, so Lu's art unit and half-year were missing exactly for the y = 0 rows. Fix: application-level art unit and the first-action date",
    "Also dropped for faom_art: applications with a restriction before the first action (A61B 30%, H04W 6% of labels), whose selection depended on the outcome",
  ], { size: 13, gap: 6 });
}

// ======================================================================
// 3. Classic measures
// ======================================================================
section(3, "Classic measures (P2)", "Controls and fixed effects, three families from the novelty literature, and the examiner benchmark N5");
{
  const s = newSlide("Measure families at a glance");
  table(s, ["Code", "Family", "Idea in one line", "Rung", "Built by"], [
    [{ t: "R0", b: true }, "Controls + fixed effects", "Claim scope and context: claim-1 length, claim counts, entity, priority, art unit, half-year", "M0", "P1"],
    [{ t: "R1", b: true }, "Fleming familiarity", "How often the application's codes, and their exact combination, were used before", "M1", "P2"],
    [{ t: "R2", b: true }, "Atypicality, peculiarity", "How unusual the application's code pairs are in the prior co-occurrence network", "M2", "P2"],
    [{ t: "R3", b: true }, "Arts new words", "Words, bigrams and word pairs absent from every earlier patent", "M2", "P2"],
    [{ t: "R5", b: true }, "Generic similarity", "Cosine of claim 1 to the closest earlier documents (AISeer style)", "M3", "P3"],
    [{ t: "N1", b: true }, "Element coverage", "How well one (A_{1}) or two (A_{2}) earlier documents cover each element of claim 1", "M4", "P3"],
    [{ t: "N4", b: true }, "Examiner-relative", "Similarity to what this examiner has already seen, vs a colleague", "M5", "P3"],
    [{ t: "R6", b: true }, "Black-box text model", "TF-IDF or PaECTER embedding + logistic regression on claim 1", "M6", "P1 / P3"],
    [{ t: "N5", b: true }, "Examiner benchmark", "Past §102 / §103 rates of the examiner and the art unit", "M7", "P2"],
  ], { x: 0.6, y: 1.5, w: 12.13, colW: [0.75, 2.4, 6.98, 0.8, 1.2], fontSize: 13, zebra: true, rowH: 0.45 });
  text(s, "Not built (should/could in the plan): R4 Kelly backward similarity, N2 element atypicality, N3 language-model surprisal.", { x: 0.6, y: 6.45, w: 12.1, h: 0.4, fontSize: 13, color: C.accent5 });
}
{
  const s = newSlide("R0: the controls and fixed effects behind every model", ["VALIDATION"]);
  card(s, 0.6, 1.5, 5.95, 5.3, "Controls (claim scope and context)", [
    "Words in claim 1 (longer claims are narrower)",
    "Number of claims; number of independent claims",
    "Number of IPC codes",
    "Small or micro entity",
    "Foreign priority (36.8% of the slice)",
    "National stage of a PCT application (31.4%)",
    "Missing values: median imputation + a missing indicator",
  ], { size: 14, gap: 6 });
  card(s, 6.78, 1.5, 5.95, 3.1, "Fixed effects (PROPOSED)", [
    "Subclass + art unit of the first CTNF + half-year of the first CTNF, **additive**",
    "Levels with < 5 training rows share one \"infrequent\" column",
    "The plan's art unit × half-year interaction had 915 levels for 11.8k training rows: kept as a robustness variant",
  ], { size: 13, gap: 6 });
  stat(s, 6.95, 4.75, 2.6, "0.674", "M0 with fixed effects", { bigSize: 34, labelH: 0.5 });
  stat(s, 9.9, 4.75, 2.8, "0.604", "same controls without fixed effects", { bigSize: 34, labelH: 0.5, color: C.accent5 });
  text(s, "Where and when an application is examined already carries much of the signal.", { x: 6.95, y: 6.25, w: 5.7, h: 0.5, fontSize: 13, color: C.accent5 });
}
{
  const s = newSlide("R1 Fleming (2001): how familiar are the codes?", ["PROPOSED", "VARIANT"]);
  card(s, 0.6, 1.5, 6.1, 2.75, "Definition (τ = 5 years)", [
    "**Use of code j before t_{i}:**  I_{ij} = Σ_{k} e^{−Δt/τ} over earlier documents k that use j, with Δt = t_{i} − t_{k} in years",
    "**Component familiarity:**  F_{i} = √( mean over the application's codes of I_{ij} )",
    "**Combination familiarity R_{i}:** the same sum over earlier documents with the **identical** code set",
    "**Cumulative combination usage:** the same count without decay",
  ], { size: 14, gap: 7, bullet: false });
  card(s, 0.6, 4.4, 6.1, 2.4, "Worked example (unit test)", [
    "Focal filed 1 Jan 2011 with codes {A, B}. Earlier: {A} filed 2010, {A, B} filed 2006, {B} filed 2001",
    "I_{A} = e^{−1/5} + e^{−1} = 1.187 ;  I_{B} = e^{−1} + e^{−2} = 0.503",
    "F = √((1.187 + 0.503)/2) = **0.919** ;  R = e^{−1} = **0.368** (only the 2006 document has {A, B})",
  ], { size: 13, gap: 6, bullet: false, headColor: C.accent5 });
  card(s, 6.95, 1.5, 5.78, 5.3, "Our choices and caveats", [
    "**IPC codes** for focal and prior documents (CPC is empty before 2012 in HUPD): one scheme, as published",
    "Prior set = HUPD applications published before t_{i}: 2.2M documents from 2006–2012, ages from filing dates",
    "Two levels: main group and subgroup. The unpadded IPC strings had to be parsed (A61B1734 = 17/34 or 1/734?)",
    "**Windowed variant:** pre-2004 grants are missing, so familiarity grows mechanically with t_{i}",
    "Tan's **unfamiliarity** = −F, used for H2",
  ], { size: 13, gap: 7 });
}
{
  const s = newSlide("R2 Foster et al.: how unusual are the code pairs?", ["PROPOSED"]);
  card(s, 0.6, 1.5, 6.1, 3.0, "Definitions", [
    "Network: main groups co-occurring in documents published before 2011 (1,569,920 documents, 6,661 groups, 205,747 linked pairs)",
    "**Atypicality** = −(10th percentile of the z-scores of the application's code pairs), with expected weight E[w_{kl}] = s_{k}s_{l}/m",
    "**Peculiarity** = n / Σ_{k} d_{k}/p_{k} (degree over prevalence, Fleming & Sorenson 2004)",
  ], { size: 13, gap: 7 });
  stat(s, 0.75, 4.75, 3.0, "72.9%", "of the slice has < 2 main groups, so both measures are missing", { color: C.accent3, bigSize: 38, labelH: 1.0 });
  text(s, "One fixed network, older than every filing date: as-of by construction. Cost: 2011–12 art is ignored.", { x: 3.95, y: 4.95, w: 2.75, h: 1.8, fontSize: 13, color: C.accent5 });
  card(s, 6.95, 1.5, 5.78, 5.3, "Why the z-score is an open choice", [
    "Foster et al. print σ without a square root. With that σ, z ≈ w/E − 1: never-seen pairs sit near −1 whatever their expected count",
    "14.2% of applications with ≥ 2 groups have such a pair; typical pairs give large negative values (slice range −2,893 to 1)",
    "The √E version ranks applications differently (Spearman 0.73)",
    "**Open for the team:** which σ goes in the report",
    "The ladder handles the 73% missingness with median imputation + an indicator",
  ], { size: 13, gap: 7 });
}
{
  const s = newSlide("R3 Arts et al.: words never seen in an earlier patent", ["TRAIN", "VARIANT"]);
  card(s, 0.6, 1.5, 6.1, 2.6, "Three counts per application", [
    "**new_word:** keywords absent from every US patent issued before t_{i}",
    "**new_bigram:** adjacent keyword pairs never seen before",
    "**new_word_comb:** unordered keyword pairs never seen in one patent",
    "Text: title + abstract + claims of the **published** application",
  ], { size: 13, gap: 6 });
  card(s, 0.6, 4.25, 6.1, 2.55, "Faithful where it can be", [
    "Preprocessing copied from Arts' code (tokens, 32k stopwords, Snowball stems): our keyword sets equal theirs for 2,100 / 2,100 sampled patents",
    "**Changed:** their \"seen in ≥ 2 patents\" filter used 1969–2018, including the focal's own later grant, an outcome leak, so it is dropped",
  ], { size: 13, gap: 6 });
  s.addChart(pres.charts.BAR, [{ name: "share of zeros (train)", labels: ["new_word", "new_bigram", "new_word_comb"], values: [77, 21, 14] }],
    chartOpts({ x: 6.95, y: 1.45, w: 5.78, h: 2.6, barDir: "bar", chartColors: [H.accent1], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\"%\"", showLegend: false, valAxisHidden: true, valGridLine: { style: "none" }, valAxisMaxVal: 100, showTitle: true, title: "Share of training applications with a zero count", titleFontSize: 13, titleColor: H.dk1 }));
  text(s, [
    "Means on train: new_word 0.43, new_bigram 4.1, new_word_comb 116 (max 88,534). Heavy tails: log1p is proposed but **not applied**",
    "Top new words are 2011–12 LTE-Advanced terms (rsrp, epdcch, henb, hetnet, eicic): the intended signal",
    "**Variant, not replication:** grants only; pre-grant publications not yet added (open item)",
  ], { x: 6.95, y: 4.2, w: 5.78, h: 2.6, fontSize: 13, gap: 6 });
}
{
  const s = newSlide("N5: the examiner's and art unit's past habits", ["PROPOSED"]);
  card(s, 0.6, 1.5, 6.1, 3.0, "Definition", [
    "For an application whose first CTNF is mailed at date t:",
    "**exam_loo_102** = share of the examiner's earlier first CTNFs (mailed strictly before t, the focal left out) with a §102 rejection; **exam_loo_103** the same for §103",
    "**au_loo_102 / 103:** the same over the art unit",
    "Missing when there are fewer than 5 earlier first CTNFs (1–2.6% of rows)",
  ], { size: 13, gap: 6, bullet: false });
  card(s, 0.6, 4.65, 6.1, 2.15, "Toy example", [
    "Before t, the examiner wrote 40 first CTNFs, 28 with a §102 rejection → exam_loo_102 = 28 / 40 = **0.70**. A new examiner with 3 earlier actions → missing",
  ], { size: 13, bullet: false, headColor: C.accent5 });
  tag(s, "TOY EXAMPLE", 5.05, 4.75, 1.5);
  card(s, 6.95, 1.5, 5.78, 5.3, "Built from a dated examiner history", [
    "550,771 CTNFs mailed 2008–2015 on HUPD applications (filed 2004–2018) handled by the slice's examiners",
    "Test-split slice rows (9,166) are written to data/locked/ and excluded from every feature",
    "16,861 of 16,906 non-test slice first CTNFs found in the history",
    "**Not a text feature:** it measures who examines, and serves as the M7 ceiling and for H6",
    "Assignment is not random (examiners specialise), so N5 is predictive, not causal",
  ], { size: 13, gap: 7 });
}

// ======================================================================
// 4. Text and retrieval
// ======================================================================
section(4, "Text and retrieval (P3)", "A 974k-document corpus embedded with PaECTER on the Kuma GPU cluster, date-safe retrieval, and the new measures N1 and N4");
{
  const s = newSlide("The text pipeline ran on the Kuma GPU cluster");
  const boxes = [
    ["HUPD archives", "2004–2015, 51 GB on scratch"],
    ["Corpus", "973,902 documents: 745,475 prior art, 403,665 examiner docket"],
    ["PaECTER embeddings", "documents, claim 1s, claim elements, 4.24M passages"],
    ["Exact retrieval", "date mask first, then top 50 per application"],
    ["Features", "R5, N1 + placebo, N4 + placebo → features_text.parquet"],
  ];
  boxes.forEach(([h, d], i) => {
    const x = 0.6 + i * 2.48;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.6, w: 2.1, h: 2.1, rectRadius: 0.08, fill: { color: i === 4 ? C.accent1 : C.background2 }, line: { color: C.background2, width: 0 } });
    s.addText(h, { isTextBox: true, x: x + 0.1, y: 1.72, w: 1.9, h: 0.6, fontSize: 15, bold: true, color: i === 4 ? C.background1 : C.accent1, align: "center", valign: "middle", margin: 0, fontFace: THEME.headFontFace });
    s.addText(d, { isTextBox: true, x: x + 0.12, y: 2.35, w: 1.86, h: 1.25, fontSize: 12, color: i === 4 ? C.background1 : C.text1, align: "center", valign: "top", margin: 0 });
    if (i < 4) arrow(s, x + 2.13, 2.5, 0.3);
  });
  card(s, 0.6, 4.05, 5.95, 2.75, "Compute", [
    "SCITAS Kuma, course account; H100 slices with 24 GB (the full-H100 partition is refused for this account)",
    "About 1.5 GPU-hours in total: 4 document shards × ~14 min, 4 passage shards × ~15 min, retrieval 18.6 min, N1 84 s",
    "Work kept in a private scratch folder; locked test data never copied",
  ], { size: 13, gap: 6 });
  card(s, 6.78, 4.05, 5.95, 2.75, "Watch out", [
    "Scratch is not backed up and can be purged: the corpus and embeddings exist only there",
    "The teammate's P3 code on main/p3 was not used: everything here is the p2p3-claude implementation",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("PaECTER: turning patent text into vectors", ["PROPOSED"]);
  card(s, 0.6, 1.5, 6.1, 2.8, "What it is", [
    "A BERT-style encoder trained on **EPO examiner citations** (Ghosh et al. 2024): documents an examiner cites together end up close",
    "Each text → 1,024 numbers, scaled to length 1; similarity = cosine = dot product",
    "Model mpi-inno-comp/paecter, Apache-2.0, run in half precision",
  ], { size: 13, gap: 6 });
  table(s, ["What is embedded", "Text", "Max tokens"], [
    ["Corpus documents", "title. abstract + claim 1", "512"],
    ["Focal application", "claim 1", "512"],
    ["Claim elements (N1)", "one element", "128"],
    ["Passages (N1)", "abstract, each live claim (≤ 30)", "256"],
  ], { x: 0.6, y: 4.45, w: 6.1, colW: [2.1, 2.9, 1.1], fontSize: 12, zebra: true });
  stat(s, 7.0, 1.45, 2.7, "0.969", "median best cosine (maxsim) to any earlier document", { bigSize: 36, labelH: 0.8 });
  stat(s, 10.0, 1.45, 2.73, "0.959–0.978", "10th to 90th percentile of maxsim", { bigSize: 28, labelH: 0.8, color: C.accent2 });
  card(s, 6.95, 3.4, 5.78, 3.4, "Why that matters", [
    "Cosines are compressed: every claim looks 0.96–0.98 similar to its nearest neighbour",
    "Differences between applications live in the third decimal, so every measure is standardised before modelling",
    "A different encoder might separate cases better: the plan allows a model swap only as a robustness check",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("The prior-art corpus and date-safe retrieval", ["PROPOSED"]);
  card(s, 0.6, 1.5, 6.1, 2.75, "Corpus K(t_{i})", [
    "HUPD applications filed 2004–2012 whose main IPC is in the **neighbourhood**: the 15 subclasses that receive 90% of training examiner citations (745,475 documents)",
    "For application i: only documents **published strictly before** its filing date (about 580k for a 2012 filing)",
    "Excluded: i itself, slice members of its family, its continuity parents",
  ], { size: 13, gap: 6 });
  card(s, 0.6, 4.4, 6.1, 2.4, "Retrieval", [
    "Exact matrix product on the GPU; the date mask is applied **before** taking the top 50, so 50 eligible candidates are always kept",
    "Replaces the plan's FAISS top-200 then filter",
  ], { size: 13, gap: 6 });
  card(s, 6.95, 1.5, 5.78, 2.75, "R5 features (AISeer style)", [
    "**maxsim:** cosine of claim 1 to the closest earlier document",
    "**top10_mean:** mean of the 10 best cosines",
    "**density:** log(1 + number of earlier documents with cosine ≥ 0.96); 0.96 = grid value nearest the training median of top10_mean",
  ], { size: 13, gap: 6 });
  stat(s, 7.1, 4.4, 2.6, "47–52%", "of the examiner's first-action references are in the corpus at all", { bigSize: 34, labelH: 1.2, color: C.accent3 });
  text(s, "That is the ceiling on what our text search could find (threat 14): no non-patent literature, no foreign art, no grants before 2004.", { x: 9.95, y: 4.55, w: 2.78, h: 2.2, fontSize: 13, color: C.accent5 });
}
{
  const s = newSlide("N1 step 1: split claim 1 into elements", ["REAL CASE", "VALIDATION"]);
  const els = [
    "An ad hoc wireless network, comprising   (preamble)",
    "a plurality of peers configured to form an ad hoc network, where a peer comprises an antenna, an analog front end, a processor, beacon frame storage…",
    "wherein the plurality of peers are configured to transmit and receive beacon frames, where the beacon frames identify an ad hoc wireless network",
    "wherein one or more of the plurality of peers is configured to be fixed in a host mode",
    "wherein one or more of the plurality of peers is configured to be fixed in a client mode",
    "wherein the one or more peers in host mode are configured to transmit beacon frames, where the beacon frames identify an ad hoc wireless network",
    "wherein a peer not connected to an ad hoc wireless network does not transmit beacon frames when in client mode",
  ];
  text(s, "Application 13460573 (H04W, validation): claim 1 got a §102 rejection. Our splitter gives 7 elements:", { x: 0.6, y: 1.45, w: 7.6, h: 0.45, fontSize: 13, color: C.accent5 });
  els.forEach((e, i) => {
    const y = 1.95 + i * 0.68;
    circleNum(s, i, 0.6, y + 0.07, 0.4, { size: 12, fill: i === 0 ? C.accent5 : C.accent1 });
    text(s, e, { x: 1.12, y, w: 7.1, h: 0.62, fontSize: 12, margin: 0, valign: "middle" });
  });
  card(s, 8.55, 1.5, 4.18, 5.3, "Splitting rules (PROPOSED)", [
    "Preamble: up to the transition word (\"comprising\", \"consisting of\"…)",
    "Body: split at \";\" and before \"wherein / whereby / such that\"",
    "Parts > 40 words split again at \", a / an / at least one…\"",
    "Fragments < 4 words merged into a neighbour",
    "At most 12 elements; median 5 over the slice",
    "Tested in tests/test_text_n1.py",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("N1 step 2: does one document, or a pair, cover every element?", ["PROPOSED"]);
  card(s, 0.6, 1.5, 7.3, 3.55, "Definitions", [
    "**Element score:** s(e, d) = best cosine between element e and any passage of document d (abstract + up to 30 claims)",
    "**A_{1}** = max over the 50 candidates d of softmin_{e} s(e, d) → single-reference coverage, the **§102 proxy**",
    "**A_{2}** = max over the 1,225 pairs (d, d′) of softmin_{e} max(s(e, d), s(e, d′)) → two-reference coverage, the **§103 proxy**",
    "softmin = mean of the two weakest elements: a document only covers a claim if it covers even the hardest elements",
    "**D_{emb}, D_{ipc}:** embedding and IPC distance between the best pair (\"distant recombination\")",
  ], { size: 13, gap: 6, bullet: false });
  card(s, 0.6, 5.2, 7.3, 1.6, "Guards against artefacts", [
    "A_{2} ≥ A_{1} by construction → enter them jointly. A maximum over 1,225 pairs is inflated → placebo A_{2}^{π}: same claim scored against the candidates of 5 random same-subclass, same-year applications",
  ], { size: 13, bullet: false });
  text(s, "Application 13460573", { x: 8.2, y: 1.5, w: 4.5, h: 0.4, fontSize: 15, bold: true, color: C.text1 });
  tag(s, "REAL CASE", 11.2, 1.53, 1.3);
  const ex = [["A_{1}", "0.950"], ["A_{2}", "0.960"], ["A_{2} placebo", "0.943"], ["maxsim", "0.969"], ["D_{ipc} of best pair", "1.00"]];
  ex.forEach(([k, v], i) => {
    const y = 2.05 + i * 0.62;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 8.2, y, w: 4.53, h: 0.52, rectRadius: 0.06, fill: { color: C.background2 }, line: { color: C.background2, width: 0 } });
    s.addText(runs(k), { isTextBox: true, x: 8.35, y, w: 2.6, h: 0.52, fontSize: 14, color: C.text1, valign: "middle", margin: 0 });
    s.addText(v, { isTextBox: true, x: 11.0, y, w: 1.55, h: 0.52, fontSize: 18, bold: true, color: C.accent1, align: "right", valign: "middle", margin: 0, fontFace: THEME.headFontFace });
  });
  text(s, "Slice medians: A_{1} 0.950, A_{2} 0.956, placebo 0.925. The pair beats the placebo, yet the examiner used §102 with one reference.", { x: 8.2, y: 5.2, w: 4.53, h: 1.6, fontSize: 13, color: C.accent5 });
}
{
  const s = newSlide("N4: novelty relative to the examiner's own experience", ["PROPOSED"]);
  card(s, 0.6, 1.5, 6.1, 3.2, "Experience set E_{x}(t) of examiner x", [
    "Applications on x's docket with a CTNF mailed before t (text from HUPD)",
    "References x cited on form 892 before t that are corpus documents",
    "Median size 214 documents",
    "**exam_maxsim** = best cosine between claim 1 and E_{x}(t)",
  ], { size: 13, gap: 6 });
  card(s, 0.6, 4.85, 6.1, 1.95, "Placebo (gate G3)", [
    "Same measure against up to 3 colleagues of the same art unit, each set cut to the size of x's set, then averaged. Controls for \"bigger set → higher max\" and \"harsh examiners cite more\"",
  ], { size: 13, bullet: false });
  card(s, 6.95, 1.5, 5.78, 3.2, "Why it could matter", [
    "Foster et al. §5.2: novelty is surprise **for an observer**; examiners judge \"conditioned on implicit mental models\"",
    "Boudreau et al. 2016: evaluators closer to a proposal score it differently",
    "Not run on examiners before, to our knowledge",
  ], { size: 13, gap: 6 });
  text(s, "Application 13460573: own 0.951, colleagues 0.956 (set of 248 documents). Dated as of the first CTNF; provenance checked.", { x: 6.95, y: 4.95, w: 5.78, h: 1.0, fontSize: 13, color: C.accent5 });
  tag(s, "REAL CASE", 6.95, 6.1, 1.3);
}
{
  const s = newSlide("R6: black-box text classifiers as a yardstick", ["VALIDATION"]);
  const L = D.ladder_core_lr, r6b = D.r6b[0];
  s.addChart(pres.charts.BAR, [{ name: "AUROC", labels: ["R6-a TF-IDF", "R6-b PaECTER", "M0 controls + FE", "M6 = M0 + R6-a"], values: [get(L, "rung", "R6-a").auroc, r6b.auroc_val, get(L, "rung", "M0").auroc, get(L, "rung", "M6").auroc].map((v) => rnd(v, 3)) }],
    chartOpts({ x: 0.6, y: 1.5, w: 6.4, h: 4.6, barDir: "col", chartColors: [H.accent5, H.accent5, H.accent1, H.accent1], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", showLegend: false, valAxisMinVal: 0.5, valAxisMaxVal: 0.75, valAxisMajorUnit: 0.05, valAxisLabelFormatCode: "0.00" }));
  text(s, "Validation AUROC, axis from 0.5 (chance)", { x: 0.6, y: 6.15, w: 6.4, h: 0.4, fontSize: 12, color: C.accent5 });
  card(s, 7.3, 1.5, 5.43, 5.3, "What they are", [
    "**R6-a:** TF-IDF of claim 1 (1–2-grams) + logistic regression; vocabulary fit on train only. 0.633 [0.610, 0.658]",
    "**R6-b:** frozen PaECTER claim-1 vector + logistic regression (C = 10 by grouped CV). 0.671 [0.650, 0.693]",
    "**M6:** R0 controls + fixed effects + the out-of-fold R6-a score. M6 vs M0 = +0.006 (ns): text adds little on top of context",
    "For scale: AISeer reports 0.59–0.64 for §102 only, on a different task (numbers not yet verified)",
  ], { size: 13, gap: 7 });
}

// ======================================================================
// 5. Evaluation
// ======================================================================
section(5, "How we evaluate", "A ladder of nested models, paired AUROC differences, and intervals that respect examiner clustering");
{
  const s = newSlide("The model ladder: add one family at a time");
  const steps = [["M0", "R0 + FE"], ["M1", "+ R1 Fleming"], ["M2", "+ R2 + R3"], ["M3", "+ R5 similarity"], ["M4", "+ N1 coverage"], ["M5", "+ N4 examiner-relative"], ["M7", "M5 + N5 rates"]];
  steps.forEach(([m, d], i) => {
    const x = 0.6 + i * 1.2, y = 4.3 - i * 0.42;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 1.12, h: 6.0 - y, rectRadius: 0.05, fill: { color: i === 6 ? C.accent2 : C.accent1 }, line: { color: C.background1, width: 0 } });
    s.addText(m, { isTextBox: true, x, y: y + 0.08, w: 1.12, h: 0.42, fontSize: 18, bold: true, color: i === 6 ? C.text1 : C.background1, align: "center", margin: 0, fontFace: THEME.headFontFace });
    s.addText(d, { isTextBox: true, x: x + 0.05, y: y + 0.5, w: 1.02, h: 0.85, fontSize: 12, color: i === 6 ? C.text1 : C.background1, align: "center", valign: "top", margin: 0 });
  });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 6.1, w: 3.5, h: 0.7, rectRadius: 0.05, fill: { color: C.accent5 }, line: { color: C.accent5, width: 0 } });
  s.addText("M6 = R0 + FE + text score;  M6+M5 stacks both", { isTextBox: true, x: 0.7, y: 6.1, w: 3.3, h: 0.7, fontSize: 12, color: C.background1, valign: "middle", margin: 0 });
  card(s, 9.2, 1.5, 3.53, 5.3, "4 primary comparisons (to pre-register)", [
    "**M2 vs M0:** do the classic families predict?",
    "**M4 vs M3:** does element coverage beat generic similarity? (H1)",
    "**M5 vs M4:** does examiner-relative novelty add? (H4)",
    "**M6+M5 vs M6:** do the measures add to a black-box text model?",
    "Also reported: M3 vs M2 and M7 vs M5",
  ], { size: 13, gap: 7 });
}
{
  const s = newSlide("How a ΔAUROC and its interval are computed");
  card(s, 0.6, 1.5, 3.9, 5.3, "AUROC", [
    "Probability that a random §102 claim gets a higher score than a random §103-only claim",
    "0.5 = coin flip, 1.0 = perfect; it ignores the base rate",
    "Also reported: AUPRC, log-loss, Brier, reliability plots. Never accuracy",
  ], { size: 13, gap: 7 });
  card(s, 4.72, 1.5, 3.9, 5.3, "Models", [
    "Logistic regression on standardised features + fixed effects; C chosen by 5-fold CV on train, grouped by family",
    "LightGBM on the same features as a non-linear check",
    "Trained on train (11,696 contrasts), evaluated on validation (2,533); validation is never used for tuning",
  ], { size: 13, gap: 7 });
  card(s, 8.84, 1.5, 3.89, 5.3, "Intervals", [
    "Δ = AUROC(bigger model) − AUROC(smaller model) on the same validation rows",
    "95% CI from 2,000 bootstrap resamples **of examiners** (687 in validation): one examiner's cases move together",
    "Pre-stated bar: Δ ≥ +0.02, stable across subclasses and months, counts as meaningful",
  ], { size: 13, gap: 7 });
}

// ======================================================================
// 6. Results
// ======================================================================
section(6, "Results", "The ladder, the gates, each hypothesis, robustness and the variance split. All on training or validation data");
{
  const s = newSlide("Ladder: small steps from text, one big step from the examiner", ["VALIDATION"]);
  const order = ["R6-a", "M0", "M1", "M2", "M3", "M4", "M5", "M6", "M6+M5", "M7"];
  const L = D.ladder_core_lr;
  const vals = order.map((r) => rnd(get(L, "rung", r).auroc, 3));
  const cols = order.map((r) => (r === "M7" ? H.accent2 : r.startsWith("R6") || r === "M6" || r === "M6+M5" ? H.accent5 : H.accent1));
  s.addChart(pres.charts.BAR, [{ name: "AUROC", labels: order, values: vals }],
    chartOpts({ x: 0.6, y: 1.5, w: 8.2, h: 5.0, barDir: "col", chartColors: cols, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", showLegend: false, valAxisMinVal: 0.6, valAxisMaxVal: 0.78, valAxisMajorUnit: 0.02, valAxisLabelFormatCode: "0.00" }));
  text(s, "Logistic regression, core target. Axis starts at 0.60. Teal = measure ladder, grey = text-model rungs, amber = + examiner rates.", { x: 0.6, y: 6.5, w: 8.2, h: 0.4, fontSize: 12, color: C.accent5 });
  card(s, 9.05, 1.5, 3.68, 5.3, "Reading it", [
    "n = 2,533, base rate 0.548",
    "Each interval is about ±0.025 wide, so neighbouring rungs overlap",
    "M0 → M5: +0.013 for all the novelty and similarity measures together",
    "M5 → M7: +0.057 for the examiner and art-unit rates",
    "The full model, M7, still reaches only 0.744",
  ], { size: 13, gap: 7 });
}
{
  const s = newSlide("The comparisons, with examiner-clustered 95% intervals", ["VALIDATION"]);
  const Cm = D.cmp_core_lr;
  const q = { "M2 vs M0": "Classic measures R1–R3", "M3 vs M2": "Generic similarity R5", "M4 vs M3": "Element coverage N1 (H1)", "M5 vs M4": "Examiner-relative N4 (H4)", "M6+M5 vs M6": "Measures on top of a text model", "M7 vs M5": "Examiner and art-unit rates N5", "M6 vs R6-a": "Controls + FE on top of TF-IDF" };
  const verdict = { "M2 vs M0": ["no gain", C.accent5], "M3 vs M2": ["small gain", C.accent4], "M4 vs M3": ["borderline", "9A6B00"], "M5 vs M4": ["no gain", C.accent5], "M6+M5 vs M6": ["small gain", C.accent4], "M7 vs M5": ["large gain", C.accent4], "M6 vs R6-a": ["large gain", C.accent4] };
  const rows = Object.keys(q).map((k) => {
    const r = get(Cm, "comparison", k);
    return [{ t: k, b: true }, q[k], { t: r.primary ? "yes" : "no", align: "center" }, { t: sgn(r.delta), align: "right", b: true }, { t: ci(r.ci_low, r.ci_high), align: "center" }, { t: r.p_value.toFixed(3), align: "right" }, { t: verdict[k][0], b: true, color: verdict[k][1] }];
  });
  table(s, ["Comparison", "What it adds", "Primary", "ΔAUROC", "95% CI", "p", "Reading"], rows, { x: 0.6, y: 1.5, w: 12.13, colW: [1.75, 3.6, 0.95, 1.15, 2.0, 0.85, 1.83], fontSize: 13, rowH: 0.5, zebra: true });
  text(s, [
    "None of the four primary comparisons reaches the pre-stated +0.02 bar. M4 vs M3 sits at p = 0.051: bootstrap noise around 0.05 (0.042 in the robustness rerun)",
    "The largest gains come from things that are not text novelty: context (fixed effects) and the examiner's history",
  ], { x: 0.6, y: 5.65, w: 12.13, h: 1.2, fontSize: 14, gap: 6 });
}
{
  const s = newSlide("Same picture with LightGBM; the multi target is too thin", ["VALIDATION"]);
  const G = D.ladder_core_lgbm, M = D.ladder_multi_lr;
  const rr = ["M0", "M1", "M2", "M3", "M4", "M5", "M7"];
  s.addChart(pres.charts.BAR, [{ name: "LightGBM", labels: rr, values: rr.map((r) => rnd(get(G, "rung", r).auroc, 3)) }],
    chartOpts({ x: 0.6, y: 1.85, w: 5.95, h: 3.7, barDir: "col", chartColors: rr.map((r) => (r === "M7" ? H.accent2 : H.accent1)), showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", showLegend: false, valAxisMinVal: 0.5, valAxisMaxVal: 0.8, valAxisMajorUnit: 0.05, valAxisLabelFormatCode: "0.00" }));
  s.addChart(pres.charts.BAR, [{ name: "Multi target (LR)", labels: rr, values: rr.map((r) => rnd(get(M, "rung", r).auroc, 3)) }],
    chartOpts({ x: 6.78, y: 1.85, w: 5.95, h: 3.7, barDir: "col", chartColors: rr.map((r) => (r === "M7" ? H.accent2 : H.accent5)), showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", showLegend: false, valAxisMinVal: 0.5, valAxisMaxVal: 0.8, valAxisMajorUnit: 0.05, valAxisLabelFormatCode: "0.00" }));
  s.addText("Core target, LightGBM (n = 2,533)", { isTextBox: true, x: 0.6, y: 1.45, w: 5.95, h: 0.38, fontSize: 15, bold: true, color: C.text1, margin: 0 });
  s.addText("Multi-reference target, LR (n = 1,075)", { isTextBox: true, x: 6.78, y: 1.45, w: 5.95, h: 0.38, fontSize: 15, bold: true, color: C.text1, margin: 0 });
  text(s, "Non-linearities change nothing: M0 0.664 → M5 0.682 → M7 0.746.", { x: 0.6, y: 5.65, w: 5.95, h: 1.1, fontSize: 13 });
  text(s, "Base rate 0.952: only 52 single-reference cases, so M0's interval is [0.500, 0.695]. No measure difference is detectable; only M7 vs M5 (+0.080) is.", { x: 6.78, y: 5.65, w: 5.95, h: 1.1, fontSize: 13 });
}
{
  const s = newSlide("Gate G2: coverage does not rank the examiner's reference higher", ["TRAIN", "NO-GO", "PROPOSED"]);
  const g = D.g2;
  s.addChart(pres.charts.BAR, [
    { name: "element coverage (A1-style)", labels: ["All forced references (n = 3,389)", "Already in our top 50 (n = 1,051)", "Outside our top 50 (n = 2,338)"], values: g.map((r) => r.top20_share_cov * 100) },
    { name: "whole-document cosine", labels: ["All forced references (n = 3,389)", "Already in our top 50 (n = 1,051)", "Outside our top 50 (n = 2,338)"], values: g.map((r) => r.top20_share_cos * 100) },
  ], chartOpts({ x: 0.6, y: 1.5, w: 6.9, h: 4.6, barDir: "col", barGrouping: "clustered", chartColors: [H.accent1, H.accent5], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\"%\"", showLegend: true, legendPos: "b", valAxisMinVal: 0, valAxisMaxVal: 70, valAxisLabelFormatCode: "0\"%\"", catAxisLabelFontSize: 11 }));
  text(s, "Share of applications whose examiner reference ranks in the top 20% of candidates", { x: 0.6, y: 6.15, w: 6.9, h: 0.6, fontSize: 12, color: C.accent5 });
  card(s, 7.75, 1.5, 4.98, 5.3, "The test and its trap", [
    "3,389 training applications with a claim-1 §102 reference in our corpus. The reference is **forced** into the 50 candidates and ranked two ways",
    "On all references, coverage looks better (23% vs 17%). But that is mechanical: a reference outside our top 50 ranks last by cosine by construction",
    "**Fair subset** (reference already in the top 50): coverage ranks it worse, 46% vs 54%; mean percentile gap −0.056 [−0.078, −0.035]",
    "Plan fallback: whole-claim maxsim; N1 stays in the files",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("Gate G3 and H4: the examiner's own experience is no better than a colleague's", ["TRAIN", "NO-GO", "PROPOSED"]);
  const g = D.g3[0];
  stat(s, 0.6, 1.5, 2.9, f3(g.auroc_base), "out-of-fold AUROC, R0 + fixed effects (train, n = 11,642)", { bigSize: 34, labelH: 0.9, color: C.accent5 });
  stat(s, 3.7, 1.5, 2.9, f3(g.auroc_own), "+ own-examiner similarity", { bigSize: 34, labelH: 0.9 });
  stat(s, 6.8, 1.5, 2.9, f3(g.auroc_placebo), "+ colleague placebo instead", { bigSize: 34, labelH: 0.9, color: C.accent2 });
  stat(s, 9.9, 1.5, 2.83, sgn(g.delta_own_vs_placebo, 4), `own − placebo, CI ${ci(g.ci_low, g.ci_high, 4)}`, { bigSize: 34, labelH: 0.9, color: C.accent3 });
  const h4 = D.h4_train.filter((r) => r.subclass === "pooled");
  table(s, ["Term (H4 logit, train, per SD)", "Coefficient", "p", "95% CI"], h4.map((r) => [r.term, { t: sgn(r.coef), align: "right", b: true }, { t: r.p < 0.001 ? "< 0.001" : r.p.toFixed(3), align: "right" }, { t: ci(r.ci_low, r.ci_high), align: "center" }]),
    { x: 0.6, y: 3.65, w: 6.9, colW: [2.9, 1.3, 1.0, 1.7], fontSize: 13, zebra: true });
  card(s, 7.75, 3.65, 4.98, 3.15, "Reading", [
    "Own-examiner similarity even has the wrong sign once the colleague version and generic maxsim are in the model",
    "Validation: R0 + own vs R0 + placebo = −0.004 [−0.007, −0.001]",
    "**H4 not supported:** observer-relative novelty is not detectable with these proxies",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("H1: A_{1} predicts §102, but no better than plain similarity", ["TRAIN", "PARTLY"]);
  const h = D.h1_core_train.filter((r) => r.subclass === "pooled");
  const nm = { A1: "A1 (one-document coverage)", A2: "A2 (two-document coverage)", maxsim: "maxsim (generic)", D_emb: "D_emb (pair distance)", D_ipc: "D_ipc (pair IPC distance)", fleming_comb_fam_mg: "Fleming combination familiarity" };
  s.addChart(pres.charts.BAR, [{ name: "coef per SD", labels: h.map((r) => nm[r.term] || r.term), values: h.map((r) => rnd(r.coef, 3)) }],
    chartOpts({ x: 0.6, y: 1.5, w: 6.9, h: 4.5, barDir: "bar", chartColors: h.map((r) => (r.coef >= 0 ? H.accent1 : H.accent3)), showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.000;-0.000", showLegend: false, valAxisMinVal: -0.1, valAxisMaxVal: 0.2, valAxisLabelFormatCode: "0.0", catAxisLabelFontSize: 12, catAxisLabelPos: "low" }));
  text(s, "Logit of §102 (1) vs §103-only (0), all terms jointly + R0 + fixed effects, examiner-clustered SEs, n = 11,696. Significant: A1 (p 0.048), maxsim (p < 0.001), D_emb (p 0.011), Fleming (p 0.005)", { x: 0.6, y: 6.05, w: 6.9, h: 0.8, fontSize: 12, color: C.accent5 });
  card(s, 7.75, 1.5, 4.98, 5.3, "Reading", [
    "**Sign as predicted:** better single-document coverage → more §102",
    "But generic maxsim is as strong, and on validation A1 does not beat it: R0 + A1 vs R0 + maxsim = +0.001 [−0.005, +0.007]",
    "Adding A1 + A2 to maxsim: +0.004 [−0.000, +0.008]",
    "Validation coefficient of A1: +0.26 (p 0.075)",
    "Closer pairs (low D_emb) go with §102",
    "**Partly supported:** right direction, no edge over gist similarity",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("H1 multi: two-document coverage and multi-reference §103", ["TRAIN", "NOT SUPPORTED"]);
  const h = D.h1_multi_train;
  const rowsFor = (sub) => h.filter((r) => r.subclass === sub && ["A2", "A1", "A2_net"].includes(r.term)).map((r) => [sub, r.term.replace("A2_net", "A2 − placebo"), { t: sgn(r.coef, 2), align: "right", b: true }, { t: r.p < 0.001 ? "< 0.001" : r.p.toFixed(3), align: "right" }, { t: ci(r.ci_low, r.ci_high, 2), align: "center" }]);
  table(s, ["Sample", "Term", "Coef / SD", "p", "95% CI"], [...rowsFor("pooled"), ...rowsFor("H04W"), ...rowsFor("A61B")], { x: 0.6, y: 1.5, w: 6.9, colW: [1.2, 1.6, 1.2, 1.1, 1.8], fontSize: 13, zebra: true, rowH: 0.42 });
  card(s, 7.75, 1.5, 4.98, 5.3, "Reading", [
    "Target: multi- (1) vs single-reference (0) §103, within §103-only claim 1s (train n = 4,603)",
    "A2 and A1 are nearly the same number, so large opposite signs mean the **gap A2 − A1** matters: when a pair covers much better than one document, the examiner combines references",
    "But the placebo-corrected version is not significant: a random pair gains about as much",
    "With 95% multi-reference cases the contrast is thin; validation cannot confirm",
  ], { size: 13, gap: 7 });
}
{
  const s = newSlide("H2: replicating Tan (2023) on unfamiliar inventions", ["TRAIN + VAL", "PARTLY", "VARIANT"]);
  const h = D.h2;
  const pick = (sp, oc, mo) => h.find((r) => r.split === sp && r.outcome === oc && r.model === mo);
  const rr = [
    ["Train", "LPM + examiner FE", pick("train", "y102", "lpm_examFE")],
    ["Train", "LPM + examiner FE + subclass, half-year", pick("train", "y102", "lpm_examFE_sub_hy")],
    ["Validation", "LPM + examiner FE", pick("val", "y102", "lpm_examFE")],
    ["Train", "logit, no FE", pick("train", "y102", "logit")],
    ["Train", "logit + subclass, half-year", pick("train", "y102", "logit_sub_hy")],
  ];
  table(s, ["Split", "Model of \"claim 1 has §102\"", "Unfamiliarity effect", "p", "n"], rr.map(([sp, m, r]) => [sp, m, { t: r.coef_pp !== null ? `${sgn(r.coef_pp, 2)} pp per SD` : `${sgn(r.coef, 3)} (log-odds)`, align: "right", b: true }, { t: r.p < 0.001 ? "< 0.001" : r.p.toFixed(3), align: "right" }, { t: r.n.toLocaleString("en-US"), align: "right" }]),
    { x: 0.6, y: 1.5, w: 7.4, colW: [1.2, 3.2, 1.6, 0.7, 0.7], fontSize: 13, zebra: true, rowH: 0.48 });
  card(s, 8.25, 1.5, 4.48, 5.3, "Reading", [
    "Tan, with examiner fixed effects: −0.768. **Our sign agrees** in every specification",
    "With examiner FE (Tan's design) it is not significant: −1.0 pp (p 0.09) on train, −2.3 pp (p 0.11) on validation",
    "Without FE the logit is strongly negative, but it shrinks to near zero once subclass and half-year enter: familiarity grows with calendar time in our windowed variant",
    "\"Has any §103\" mostly mirrors §102 (89% of rows have exactly one), so it is not independent evidence",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("H5: is the examiner's judgment bounded by search?", ["TRAIN + VAL", "NOT SUPPORTED"]);
  const R = D.recall.filter((r) => r.split === "train");
  const r102 = get(R, "action_type", 102), r103 = get(R, "action_type", 103);
  const labs = ["in the prior-art corpus", "found in top 50 | in corpus", "found in top 50", "found in top 10"];
  s.addChart(pres.charts.BAR, [
    { name: "§102 references", labels: labs, values: [r102.in_prior_art, r102.recall_at_50_given_prior_art, r102.recall_at_50, r102.recall_at_10].map((v) => v * 100) },
    { name: "§103 references", labels: labs, values: [r103.in_prior_art, r103.recall_at_50_given_prior_art, r103.recall_at_50, r103.recall_at_10].map((v) => v * 100) },
  ], chartOpts({ x: 0.6, y: 1.5, w: 6.9, h: 4.6, barDir: "col", barGrouping: "clustered", chartColors: [H.accent1, H.accent2], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\"%\"", showLegend: true, legendPos: "b", valAxisMinVal: 0, valAxisMaxVal: 60, valAxisLabelFormatCode: "0\"%\"", catAxisLabelFontSize: 11 }));
  text(s, `Examiner first-CTNF references, training split (${r102.refs.toLocaleString("en-US")} §102, ${r103.refs.toLocaleString("en-US")} §103)`, { x: 0.6, y: 6.15, w: 6.9, h: 0.5, fontSize: 12, color: C.accent5 });
  const e = D.h5_err;
  card(s, 7.75, 1.5, 4.98, 5.3, "Reading", [
    "Our search recovers few of the examiner's references: 13% of §102 and 8% of §103 within the top 50",
    `Model quality does not depend on it: validation AUROC ${f3(get(e, "examiner_ref_retrieved", true).auroc)} when found (n = 595) vs ${f3(get(e, "examiner_ref_retrieved", false).auroc)} when not (n = 1,938)`,
    "So the model does not work by finding the real prior art",
    "Example 13460573: the examiner's reference is our 14th candidate (cosine 0.962); our top 1 scores 0.969",
    "Ten hand-readable cases: reports/h5_cases.csv",
  ], { size: 13, gap: 6 });
}
{
  const s = newSlide("H6 and variance: who examines matters, most of all in H04W", ["TRAIN + VAL", "PARTLY"]);
  const V = D.variance.filter((r) => r.outcome !== "y103only");
  const labs = V.map((r) => `${r.subset} · ${r.outcome === "y102" ? "§102" : "§103"}`);
  s.addChart(pres.charts.BAR, [
    { name: "examiner", labels: labs, values: V.map((r) => r.share_examiner * 100) },
    { name: "art unit", labels: labs, values: V.map((r) => r.share_art_unit * 100) },
    { name: "residual", labels: labs, values: V.map((r) => r.share_residual * 100) },
  ], chartOpts({ x: 0.6, y: 1.5, w: 6.9, h: 4.6, barDir: "bar", barGrouping: "percentStacked", chartColors: [H.accent2, "7FC4C0", "D3DDDB"], showValue: true, dataLabelPosition: "ctr", dataLabelFormatCode: "[<1]\"\";0\"%\"", showLegend: true, legendPos: "b", valAxisHidden: true, valGridLine: { style: "none" }, catAxisLabelFontSize: 12 }));
  text(s, "Latent-scale variance shares, mixed logit with examiner and art-unit intercepts, examiners with ≥ 20 applications", { x: 0.6, y: 6.15, w: 6.9, h: 0.6, fontSize: 12, color: C.accent5 });
  const h6 = D.h6;
  card(s, 7.75, 1.5, 4.98, 5.3, "Reading", [
    "Examiner share: about 21–24% in H04W, 6–8% in A61B. The M7 gain follows it: +0.090 in H04W, +0.025 in A61B",
    `**H6:** adding N5 to R0 gains ${sgn(h6[0].delta)} ${ci(h6[0].ci_low, h6[0].ci_high)} for "has §102" and ${sgn(h6[1].delta)} ${ci(h6[1].ci_low, h6[1].ci_high)} for "has §103"`,
    "Direction as predicted (§103 more examiner-driven), but the intervals overlap",
    "76–88% of the variance is neither examiner nor art unit",
  ], { size: 13, gap: 7 });
}
{
  const s = newSlide("Robustness: what survives other design choices?", ["VALIDATION"]);
  const cmp = ["M2 vs M0", "M3 vs M2", "M4 vs M3", "M5 vs M4", "M6+M5 vs M6", "M7 vs M5"];
  const variants = ["temporal split (reference)", "no fixed effects (claim scope only in M0)", "art unit x half-year interaction fixed effects", "drop flagged office actions", "application-level labels", "A61B only", "H04W only", "random family-grouped split"];
  const short = { "temporal split (reference)": "Reference: temporal split", "no fixed effects (claim scope only in M0)": "No fixed effects", "art unit x half-year interaction fixed effects": "Art unit × half-year FE", "drop flagged office actions": "Drop flagged office actions", "application-level labels": "Application-level labels", "A61B only": "A61B only", "H04W only": "H04W only", "random family-grouped split": "Random family-grouped split" };
  const rows = variants.map((v) => [{ t: short[v], b: v.startsWith("temporal") }, ...cmp.map((c) => {
    const r = D.robust.find((x) => x.variant === v && x.comparison === c);
    const sig = r.ci_low > 0 || r.ci_high < 0;
    if (v.startsWith("temporal") && c === "M4 vs M3") return { t: sgn(r.delta) + "*", align: "center", b: true, color: "9A6B00" };
    return { t: sgn(r.delta), align: "center", b: sig, color: sig ? (r.delta > 0 ? C.accent4 : C.accent3) : C.accent5, fill: sig && r.delta > 0 ? "E3F0E8" : undefined };
  })]);
  table(s, ["Variant", "M2 vs M0", "M3 vs M2", "M4 vs M3", "M5 vs M4", "M6+M5 vs M6", "M7 vs M5"], rows, { x: 0.6, y: 1.5, w: 12.13, colW: [3.13, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5], fontSize: 13, rowH: 0.42 });
  text(s, [
    "Bold green = 95% CI excludes 0; grey = not significant; * = borderline (p 0.04–0.05 across reruns). Only the examiner rates (M7) survive everywhere",
    "Classic measures add +0.029 only when fixed effects are removed: they carry what the fixed effects already contain",
    "Text gains vanish under a random split, where M0 already reaches 0.687. Hypothesis (not tested): the text signal overlaps with time and art unit",
  ], { x: 0.6, y: 5.45, w: 12.13, h: 1.4, fontSize: 13, gap: 5 });
}
{
  const s = newSlide("Scoreboard: hypotheses and gates");
  const R = (t, tg, why) => [{ t, b: true }, { t: tg, b: true, color: tg.startsWith("NOT") || tg.startsWith("NO-GO") ? C.accent3 : tg.startsWith("PARTLY") ? "9A6B00" : C.accent4 }, why];
  table(s, ["Item", "Proposed reading", "Evidence"], [
    R("H1 core", "PARTLY", "A1 → §102 with the predicted sign (train p 0.048), but no edge over generic maxsim on validation, and N1 fails G2"),
    R("H1 multi", "NOT SUPPORTED", "A2 vs A1 gap predicts multi-reference §103 on train, but not net of the placebo; little contrast"),
    R("H2 Tan", "PARTLY", "Same sign as Tan in every model; not significant with examiner fixed effects"),
    R("H4", "NOT SUPPORTED", "Own-examiner similarity no better than a colleague's (G3)"),
    R("H5", "NOT SUPPORTED", "Error is the same whether or not we find the examiner's reference; recall itself is low"),
    R("H6", "PARTLY", "N5 adds more for §103 (+0.070) than §102 (+0.051), intervals overlap"),
    R("G1", "NO-GO (decided)", "Checks passed; scope kept to §102 vs §103-only"),
    R("G2", "NO-GO (proposed)", "On the fair subset, coverage ranks the reference worse than cosine"),
    R("G3", "NO-GO (proposed)", "Own vs placebo Δ −0.001 on train"),
  ], { x: 0.6, y: 1.5, w: 12.13, colW: [1.6, 2.4, 8.13], fontSize: 13, zebra: true, rowH: 0.52 });
}

// ======================================================================
// 7. What it means
// ======================================================================
section(7, "What it means and what is left", "Conclusions, what they say about expert novelty judgments, the limits, and the decisions waiting for the team");
{
  const s = newSlide("Conclusions", ["VALIDATION"]);
  const items = [
    ["Context first", "Where and when a claim is examined (art unit, subclass, half-year) already gives most of the predictable signal: 0.674 from controls and fixed effects."],
    ["Text novelty adds a little", "All novelty and similarity measures together add about +0.01. The gain is fragile: it disappears under a random split."],
    ["Our coverage measure does not beat plain similarity", "A1 has the expected sign but does not beat maxsim, and N1 fails its validity gate G2. That may reflect our measure (splitter, encoder, corpus): the doctrine claim is untested, not refuted."],
    ["Observer-relative novelty is not detected", "Similarity to the examiner's own experience is no better than to a colleague's (G3, H4)."],
    ["The examiner's habits matter most of what we measured", "+0.057 from past rejection rates, up to +0.090 in H04W. Still, examiner and art-unit identity account for only 12–25% of the latent variance."],
  ];
  items.forEach(([h, d], i) => {
    const y = 1.5 + i * 1.06;
    circleNum(s, i + 1, 0.6, y + 0.05, 0.55);
    s.addText(h, { isTextBox: true, x: 1.35, y, w: 11.3, h: 0.38, fontSize: 17, bold: true, color: C.text1, fontFace: THEME.headFontFace, margin: 0 });
    text(s, d, { x: 1.35, y: y + 0.38, w: 11.35, h: 0.62, fontSize: 14, margin: 0 });
  });
}
{
  const s = newSlide("What this says about how experts judge novelty");
  table(s, ["Candidate answer (PLAN §6)", "What we found", "Status"], [
    ["(a) Two models of novelty inside one expert: configurational for §102, combinatorial for §103", "Coverage follows the doctrine in sign but adds nothing over plain similarity, and N1 failed its validity gate", { t: "untested", b: true, color: C.accent5 }],
    ["(b) Novelty is relative to the observer", "Not detectable with our examiner-experience proxies", { t: "not found", b: true, color: C.accent3 }],
    ["(c) Judgment is bounded by search", "Model error is the same with or without the examiner's reference found (595 found cases); our search finds few of them", { t: "not supported", b: true, color: C.accent3 }],
    ["(d) Novelty is in the eye of the beholder", "The examiner explains 6–24% of latent variance and gives the largest measured gain", { t: "supported", b: true, color: C.accent4 }],
    ["(e) Hindsight in §103 (Tan)", "Teach-away is not observed in Lu's data; only the §102 part of Tan is replicated in sign", { t: "partial", b: true, color: "9A6B00" }],
  ], { x: 0.6, y: 1.5, w: 12.13, colW: [4.6, 5.73, 1.8], fontSize: 13, zebra: true, rowH: 0.7 });
  text(s, "Bridge to peer review: \"this was done in paper X\" (§102) vs \"an obvious combination of A and B\" (§103). Our results suggest reviewers' judgments may also depend more on who reviews than on measurable text novelty, but we did not test peer-review data.", { x: 0.6, y: 5.75, w: 12.13, h: 1.05, fontSize: 13, color: C.accent5 });
}
{
  const s = newSlide("Limits to keep in mind");
  card(s, 0.6, 1.5, 3.9, 5.3, "Evidence", [
    "Validation only: the test set has never been run",
    "The audit was read by AI; no human check yet",
    "Most decisions are PROPOSED, not agreed",
    "The multi target has almost no contrast",
  ], { size: 13, gap: 8 });
  card(s, 4.72, 1.5, 3.9, 5.3, "Measures", [
    "R1–R3 are variants: windowed Fleming on IPC, R2 missing for 73%, R3 on grants only with raw counts",
    "The corpus holds only 47–52% of the examiner's references",
    "PaECTER cosines are compressed (0.96–0.98)",
    "Results may depend on the encoder",
  ], { size: 13, gap: 8 });
  card(s, 8.84, 1.5, 3.89, 5.3, "Design", [
    "Conditional target: only claim 1s with a prior-art rejection",
    "Two fields, two filing years, pre-AIA law",
    "Examiners are not assigned at random, so examiner results are predictive, not causal",
    "Published applications only",
  ], { size: 13, gap: 8 });
}
{
  const s = newSlide("Open decisions for the team", ["PROPOSED"]);
  table(s, ["#", "Decision", "Where"], [
    ["1", "Confirm or reject the 42 PROPOSED rows of 15 Dec, including G2 and G3 = NO-GO", "DECISIONS.md"],
    ["2", "faom_art leakage test fails (N4/N5 dated by the first CTNF). Unused target: drop N4/N5 there, or build FAOM-dated versions", "tests/test_leakage_real.py"],
    ["3", "R3: apply log1p to the counts? Add pre-grant application text from the cluster corpus?", "notes/p2_r3_decisions_draft.md"],
    ["4", "R2 atypicality: which σ formula goes in the report", "DECISIONS.md (R2 rows)"],
    ["5", "A person checks a sample of the AI-read audit", "reports/audit.csv"],
    ["6", "Write and commit PREREGISTRATION.md, then run the test set once", "scripts/run_test.py"],
    ["7", "Back up what is needed from Kuma scratch (corpus, embeddings) or accept rebuilding it", "cluster scratch"],
  ], { x: 0.6, y: 1.5, w: 12.13, colW: [0.5, 8.33, 3.3], fontSize: 13, zebra: true, rowH: 0.62 });
}
{
  const s = newSlide("Where everything lives");
  table(s, ["What", "File"], [
    ["Plan, hypotheses, threats", "PLAN.md · TEAM_WORKPLAN.md · reports/sections/data_threats.md"],
    ["Every decision, with numbers", "DECISIONS.md"],
    ["Overnight summary and robustness", "notes/overnight_status.md"],
    ["Labels and slice", "data/processed/labels.parquet · slice.parquet"],
    ["Classic features (R1–R3, N5)", "data/processed/features_classic.parquet · scripts/p2_*.py · src/classic/ · src/examiner/"],
    ["Text features (R5, N1, N4)", "data/processed/features_text.parquet · scripts/p3_*.py · src/text/"],
    ["Ladder and comparisons", "reports/ladder_val_*.csv · comparisons_val_*.csv · figures/"],
    ["Gates and hypotheses", "reports/g2_gate*.csv · g3_gate_train.csv · hypotheses_*.csv · h2_tan_val.csv · h5_cases.csv"],
    ["Robustness and variance", "reports/robustness_*_val.csv · variance_shares_trainval.csv"],
    ["Locked test data (never read)", "data/locked/"],
  ], { x: 0.6, y: 1.5, w: 12.13, colW: [3.4, 8.73], fontSize: 13, zebra: true, rowH: 0.5 });
}
{
  const s = newSlide("Glossary");
  const G1 = [
    ["CTNF / CTFR", "Non-final / final rejection letter"],
    ["FAOM", "First action on the merits: first rejection or allowance"],
    ["Quayle action", "Claims allowable, only formal issues left"],
    ["Art unit", "Team of examiners for one technology"],
    ["IPC subclass / main group", "Classification code levels, e.g. A61B / A61B 17"],
    ["Pre-AIA", "Law before the 2013 America Invents Act"],
    ["KSR", "2007 Supreme Court case on obviousness"],
    ["Continuation / CIP / DIV", "Later filings that reuse a parent's text"],
  ];
  const G2 = [
    ["AUROC", "Chance a random §102 case outranks a §103-only case"],
    ["Fixed effects (FE)", "One dummy per art unit, subclass, half-year"],
    ["Leave-one-out rate", "Rate over earlier cases, the focal case left out"],
    ["Clustered bootstrap", "Resample examiners, not cases, to get intervals"],
    ["PaECTER", "Patent text encoder trained on examiner citations"],
    ["maxsim", "Best cosine of claim 1 to any earlier document"],
    ["A_{1} / A_{2}", "Coverage of claim elements by one / two documents"],
    ["Placebo", "The same measure on a random or colleague set"],
  ];
  table(s, ["Term", "Meaning"], G1.map(([a, b]) => [{ t: a, b: true }, b]), { x: 0.6, y: 1.5, w: 5.95, colW: [2.1, 3.85], fontSize: 12, zebra: true, rowH: 0.56 });
  table(s, ["Term", "Meaning"], G2.map(([a, b]) => [{ t: a, b: true }, b]), { x: 6.78, y: 1.5, w: 5.95, colW: [2.0, 3.95], fontSize: 12, zebra: true, rowH: 0.56 });
}


// pptxgenjs writes one <a:pPr> per text run; a paragraph may hold only one, and readers disagree on which
// one wins (LibreOffice takes the last, dropping bullets). Keep the first <a:pPr> of every paragraph.
async function keepFirstParagraphProps(file) {
  const fs = require("fs");
  const JSZip = require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs")] }));
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const ppr = /<a:pPr\b[^>]*\/>|<a:pPr\b[^>]*>[\s\S]*?<\/a:pPr>/g;
  let fixed = 0;
  for (const name of Object.keys(zip.files).filter((n) => /^ppt\/slides\/slide\d+\.xml$/.test(n))) {
    const xml = await zip.file(name).async("string");
    const out = xml.replace(/<a:p>([\s\S]*?)<\/a:p>/g, (m, inner) => {
      let seen = false;
      const cleaned = inner.replace(ppr, (pp) => { if (!seen) { seen = true; return pp; } fixed++; return ""; });
      return "<a:p>" + cleaned + "</a:p>";
    });
    zip.file(name, out);
  }
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  console.log("removed", fixed, "extra paragraph-property blocks");
}

(async () => {
  const out = path.join(__dirname, "project_course.pptx");
  await pres.writeFile({ fileName: out });
  await keepFirstParagraphProps(out);
  await applyTheme(out, THEME);
  console.log("wrote", out);
})();
