// A case registered through u-FIR, opened like any register case: the same top card, tabs and components (CaseParts.tsx), plus a
// Life cycle tab. Everything is read from /intake/cases/{id}/page (the New FIR store); nothing here asks the selected store's
// /cases, /documents or /legal endpoints. Viewing writes nothing; marking a stage done writes one entry in the New FIR log.
import { useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
import { postJson } from "../api";
import { date, num } from "../i18n";
import { useApp } from "../state";
import { RestrictedBox, useRead } from "../ui";
import { DocMarks, FactsTable, StatuteDialog, SummaryTab, TabBar, type Span, type Statute } from "./CaseParts";
import { Frame, Loading, useListState } from "./ListKit";
import { Badge, errText, labelFact, showFact, when } from "./NewFir";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Stage = { stage: string; done: boolean; next: boolean; by_title?: string; at?: string };
type PFact = { fact_id: string; field: string; value: Record<string, any>; normalized: Record<string, any>; confidence: number | null; rule: string | null; source: "read" | "corrected" | "added" | "accepted"; as_read: { value: Record<string, any>; normalized: Record<string, any> } | null };
type Entry = { reading: string; section: string; act: string; title?: string; statute_passage?: string; source_url?: string; fetched?: string; sha256_text?: string };
type Decision = { source: string; candidate_id: string; decision: string; score: number | null; by: string; by_title?: string; at?: string; link_case_id?: string; link_prov_no?: string;
  shown: { name?: string; as_written?: string; strength?: string; reasons?: string[]; cases?: number; stations?: string[]; prov_no?: string | null } | null };
type PPerson = { fact_id: string; name: string; role: string; roles?: string[]; accused_index: number | null; relation_name: string | null; relation_type: string | null; age: string | number | null; village: string | null; source: string; decisions: Decision[]; others_shown: number | null };
type Page = {
  case: { case_id: string; prov_no: string; station: string; district: string; io_title: string; transfer: boolean; stages: Stage[] };
  card: { cr_no_written: string | null; fir_date: string | null; place: string | null; accused: number; seizures: string[]; sections: string[]; last_stage: string | null; next_stage: string | null };
  has_text: boolean; document: { text: string; spans: Span[]; kind: string; ocr: boolean; language: string } | null; facts: PFact[]; removed: number;
  summary: { text: string; fact_ids: string[] }[]; timeline: { date: string; text: string }[];
  legal: { cited: number; sections: { fact_id: string; citation: string; act: string | null; source: string; entries: Entry[]; in_index: boolean }[] }; persons: PPerson[];
};
const TABS = ["facts", "summary", "sections", "persons", "forms", "lifecycle"] as const;
type Tab = (typeof TABS)[number];
const TAB_ALIAS: Record<string, Tab> = { evidence: "facts", facts: "facts", summary: "summary", legal: "sections", sections: "sections", persons: "persons", draft: "forms", forms: "forms", lifecycle: "lifecycle" };

function FactsTab({ p }: { p: Page }) {
  const { t, lang } = useApp();
  const [hot, setHot] = useState<string | null>(null);
  const source = (f: PFact) => {
    if (f.source === "corrected") return <span className="src-officer"><span className="stored" title={t("rcd_as_read", { v: f.as_read ? showFact(t, lang, f.field, f.as_read.value, f.as_read.normalized) : "" })}>{t("rcd_src_corrected")}</span></span>;
    if (f.source === "added") return <span className="src-officer">{t("rcd_src_added")}</span>;
    if (f.source === "accepted") return <span className="src-officer">{t("rcd_src_accepted")}</span>;
    return <span className="stored" title={t("rcd_rule", { r: f.rule || "" })}>{t("rcd_src_read")}</span>;
  };
  const table = (
    <>
      <div className="h3">{t("rcd_facts_n", { n: p.facts.length })}</div>
      {p.document && <p className="note" style={{ marginBottom: 8 }}>{t("rcd_hover")}</p>}
      <FactsTable facts={p.facts} hot={hot} setHot={setHot} field={(f) => labelFact(t, f.field, f.value)} value={(f) => showFact(t, lang, f.field, f.value, f.normalized, f.source === "read" || f.source === "accepted")}
        source={source} conf={(f) => (f.source === "read" && f.confidence !== null ? f.confidence.toFixed(2) : "—")} />
      {p.removed > 0 && <p className="note" id="rcd-removed" style={{ marginTop: 8 }}>{t(p.removed === 1 ? "rcd_removed_one" : "rcd_removed", { n: num(p.removed) })}</p>}
    </>
  );
  if (!p.document) return (<div id="rcd-facts"><div className="infonote" id="rcd-no-text">{t("rcd_no_text")}</div>{table}</div>);
  return (
    <div id="rcd-facts">
      {p.document.ocr && <div className="alert" id="nf-ocr-label" style={{ marginBottom: 12 }}>{t("nf_ocr_label")}</div>}
      <div className="cols">
        <div>
          <div className="h3">{t("rcd_text_head")}</div>
          <DocMarks text={p.document.text} spans={p.document.spans} file={t("rcd_text_file")} hot={hot} setHot={setHot} />
        </div>
        <div>{table}</div>
      </div>
    </div>
  );
}

function SectionsTab({ p }: { p: Page }) {
  const { t } = useApp();
  const [statute, setStatute] = useState<Statute | null>(null);
  return (
    <div id="rcd-sections" className="stack">
      <div className="h3" style={{ marginBottom: 0 }}>{t("rcd_sec_head")}</div>
      {p.legal.sections.length === 0 && <p className="note">{t("rcd_sec_none")}</p>}
      {p.legal.sections.map((s) => (
        <div key={s.fact_id} className="card pad sugg" data-in-index={s.in_index ? "1" : "0"}>
          <span className="cite">{s.citation}</span>
          <span className="tags">{s.act && <span className="tag">{s.act}</span>}{s.source !== "read" && s.source !== "accepted" && <span className="tag officer">{t(s.source === "added" ? "rcd_src_added" : "rcd_src_corrected")}</span>}</span>
          {!s.in_index ? <div className="note rcd-not-in-index">{t("rcd_not_in_index")}</div> : (
            <>
              {s.entries.length > 1 && <div className="note">{t("rcd_two_readings")}</div>}
              {s.entries.map((e) => (
                <div key={e.section} className="rcd-entry">
                  <div><b>{t("rcd_sec", { s: e.section })}</b> — {e.title}</div>
                  <button type="button" className="btn" onClick={() => setStatute({ citation: `${e.act}, s.${e.section}`, title: e.title, statute_passage: e.statute_passage, source_url: e.source_url, fetched: e.fetched, sha256_text: e.sha256_text })}>{t("statute_btn")}</button>
                </div>
              ))}
            </>
          )}
        </div>
      ))}
      <p className="note">{t("rcd_sec_note")}</p>
      {statute && <StatuteDialog statute={statute} onClose={() => setStatute(null)} />}
    </div>
  );
}

function PersonsTab({ p, here }: { p: Page; here: string }) {
  const { t, lang } = useApp();
  if (!p.persons.length) return <p className="note">{t("no_persons")}</p>;
  const role = (r: string) => (t("nf_role_" + r) !== "nf_role_" + r ? t("nf_role_" + r) : r);
  return (
    <div className="stack" id="rcd-persons">
      <div className="infonote" id="nf-names-note">{t("nf_names_note")}</div>
      {p.persons.map((x) => (
        <div key={x.fact_id} className="card pad stack" data-role={x.role}>
          <div>
            <div className="h3" style={{ marginBottom: 2 }}>{x.role === "accused" && x.accused_index ? `A-${x.accused_index} · ` : ""}{x.name}</div>
            <span className="tag">{(x.roles && x.roles.length ? x.roles : [x.role]).map(role).join(", ")}</span>{" "}
            <span className="note">{[x.relation_name && `${x.relation_type && x.relation_type !== "unknown" ? x.relation_type : t("nf_rel")} ${x.relation_name}`, x.age && `${x.age} ${t("nf_years")}`, x.village].filter(Boolean).join(" · ")}</span>
            {x.source === "added" && <span className="tag officer" style={{ marginLeft: 8 }}>{t("rcd_src_added")}</span>}{x.source === "corrected" && <span className="tag officer" style={{ marginLeft: 8 }}>{t("rcd_src_corrected")}</span>}
          </div>
          {x.role === "accused" && (
            <div className="rcd-decisions">
              <div className="note" style={{ marginBottom: 4 }}>{t("rcd_dec_head")}</div>
              {x.decisions.length === 0 && <div className="note">{t("rcd_dec_none")}</div>}
              {x.decisions.map((d, i) => (
                <div key={i} className="nf-cand" data-decision={d.decision}>
                  <div>
                    {d.shown ? (
                      <>
                        <b>{d.shown.name}</b>{d.shown.as_written && d.shown.as_written !== d.shown.name ? <span className="note"> · {t("nf_written", { w: d.shown.as_written })}</span> : null}
                        <div>
                          {d.shown.strength && <span className={"stchip " + (d.shown.strength === "strong" ? "shown" : d.shown.strength === "likely" ? "plain_count" : "")}><span className="ic" aria-hidden="true">{d.shown.strength === "strong" ? "●" : d.shown.strength === "likely" ? "◐" : "○"}</span>{t("nf_str_" + d.shown.strength)}</span>}{" "}
                          <span className="tag">{t(d.source === "intake" ? "rcd_from_intake" : "nf_src_synth")}</span>
                        </div>
                        <div className="note">{(d.shown.reasons || []).map((r) => (r.startsWith("name:") ? t("nf_r_name", { n: r.slice(5) }) : t("nf_r_" + r))).join(" · ")}</div>
                        <div className="note">{d.source === "intake" ? (d.link_case_id ? <Link className="caselink" to={"/registered/" + encodeURIComponent(d.link_case_id)} state={{ from: here }}>{d.link_prov_no}</Link> : d.shown.prov_no || "")
                          : t(d.shown.cases === 1 ? "rcd_cases_one" : "rcd_cases", { n: num(d.shown.cases || 0) })}</div>
                      </>
                    ) : (
                      <>
                        <span className="tag">{t(d.source === "intake" ? "rcd_from_intake" : "nf_src_synth")}</span>
                        <div className="note">{t("rcd_dec_stored", { s: d.score === null || d.score === undefined ? "—" : Number(d.score).toFixed(2) })}</div>
                      </>
                    )}
                  </div>
                  <div className={"rcd-decided" + (d.decision === "same_person" ? " same" : "")}>
                    <b>{t("nf_d_" + d.decision)}</b>
                    <div className="note">{[d.by_title || d.by, when(lang, d.at)].filter(Boolean).join(" · ")}</div>
                  </div>
                </div>
              ))}
              {x.others_shown ? <div className="note rcd-others">{t("rcd_others", { n: num(x.others_shown) })}</div> : null}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function LifeCycle({ p, caseId, onChange }: { p: Page; caseId: string; onChange: () => void }) {
  const { t, lang, session } = useApp();
  const loc = useLocation();
  const [busy, setBusy] = useState(false);
  const [seq, setSeq] = useState<number | null>((loc.state as { seq?: number } | null)?.seq ?? null);
  const [err, setErr] = useState("");
  const mark = async (stage: string) => {
    setBusy(true); setErr("");
    try { const r = await postJson<{ audit_seq?: number }>(`/intake/cases/${encodeURIComponent(caseId)}/stage`, session, { stage }); setSeq(r.audit_seq || null); onChange(); }
    catch (e) { setErr(errText(e, t("load_failed"))); }
    setBusy(false);
  };
  return (
    <div id="rcd-lifecycle">
      {err && <div className="alert" role="alert">{err}</div>}
      <div className="infonote" id="rc-stage-note">{t("nf_stage_note")}</div>
      <ol className="timeline" id="rc-timeline">
        {p.case.stages.map((s) => (
          <li key={s.stage} className={s.done ? "done" : s.next ? "next" : ""} data-stage={s.stage}>
            <span className="dot" aria-hidden="true">{s.done ? "✓" : s.next ? "▶" : "○"}</span>
            <div>
              <b>{t("nf_st_" + s.stage)}</b>{" "}
              {s.done ? <span className="note">{t("rc_done_by", { by: s.by_title || "", at: when(lang, s.at) })}</span> : s.next ? <span className="tag prim">{t("rc_next")}</span> : <span className="note">{t("rc_pending")}</span>}
              {s.next && <div style={{ marginTop: 8 }}><button type="button" className="btn primary" id="rc-mark" disabled={busy} onClick={() => mark(s.stage)}>{t("rc_mark", { s: t("nf_st_" + s.stage) })}</button></div>}
            </div>
          </li>
        ))}
      </ol>
      {seq && <p className="note" id="rc-logged">{t("nf_logged", { n: num(seq) })}</p>}
      <p className="note">{t("rc_nothing_auto")}</p>
    </div>
  );
}

export default function RegisteredCase() {
  const { t, lang } = useApp();
  const { caseId = "" } = useParams();
  const loc = useLocation();
  const [sp, setSp] = useSearchParams();
  const title = t("nav_registered");
  const L = useListState(title);
  const [tick, setTick] = useState(0);
  const tab: Tab = TAB_ALIAS[sp.get("tab") || ""] || "facts";
  const d = useRead<Page>(`/intake/cases/${encodeURIComponent(caseId)}/page`, { lang, v: tick });
  const [last, setLast] = useState<Page | null>(null);            // keep the page on screen while it is read again after a stage is marked
  if (d.data && d.data !== last) setLast(d.data);
  const p = d.data || (last && last.case.case_id === caseId ? last : null);
  const st = (loc.state as { from?: string } | null) || {};
  const here = loc.pathname + loc.search;
  const c = p?.case;
  const labels: Record<Tab, string> = { facts: t("tab_facts"), summary: t("sec_summary"), sections: `${t("sec_legal")} (${p ? p.legal.cited : 0})`, persons: t("sec_persons"), forms: t("sec_forms"), lifecycle: t("rcd_tab_life") };
  return (
    <Frame group="grp_case" title={c ? `${c.prov_no} — ${c.station}, ${c.district}` : title} sentence={t("s_registered_case")} line="" features={["new_fir"]} scope={L.scope} onScope={() => undefined} noScope noAsOf needsLists={false}
      howTo={[t("nf_how_1"), t("nf_how_3"), t("rcd_kept_long"), t("nf_stage_note")]}>
      <div style={{ marginBottom: 12 }}><Badge /> <span className="tag" style={{ marginLeft: 8 }}>{t("nf_src_intake")}</span> <Link to={st.from || "/registered"} className="backlink" style={{ marginLeft: 12 }}>‹ {st.from ? t("back") : t("nav_registered")}</Link></div>
      {d.restricted ? <RestrictedBox r={d.restricted} /> : d.notFound ? <div className="alert" role="alert">{t("not_found")}</div> : !p || !c ? <Loading r={d} /> : (
        <>
          <section className="card sumcard" id="rc-sum" aria-label={t("sec_summary")}>
            <div className="f"><div className="k">{t("rg_no")}</div><div className="v">{c.prov_no}</div><div className="note">{t("rg_prov")}{p.card.cr_no_written ? ` · ${t("rcd_cr_written", { n: p.card.cr_no_written })}` : ""}</div></div>
            <div className="f"><div className="k">{t("sc_station")}</div><div className="v">{c.station}, {c.district}</div>{c.transfer && <div className="note">{t("nf_transfer")}</div>}</div>
            <div className="f"><div className="k">{t("rcd_fir_date")}</div><div className="v">{p.card.fir_date ? date(lang, p.card.fir_date) : "—"}</div></div>
            <div className="f"><div className="k">{t("nf_place_offence")}</div><div className="v">{p.card.place || "—"}</div></div>
            <div className="f"><div className="k">{t("c_accused")}</div><div className="v" id="sc-accused">{num(p.card.accused)}</div></div>
            <div className="f"><div className="k">{t("sc_seizure")}</div><div className="v" id="sc-seizure">{p.card.seizures.length ? p.card.seizures.map((s, i) => <div key={i}>{s}</div>) : t("sc_none")}</div></div>
            <div className="f"><div className="k">{t("nf_io")}</div><div className="v">{c.io_title}</div></div>
            <div className="f"><div className="k">{t("rcd_stage")}</div><div className="v" id="sc-stage">{p.card.last_stage ? t("nf_st_" + p.card.last_stage) : "—"}</div><div className="note">{p.card.next_stage ? t("rcd_next", { s: t("nf_st_" + p.card.next_stage) }) : t("rcd_no_next")}</div></div>
            <div className="f wide"><div className="k">{t("rcd_sec_card")}</div><div className="v charged" id="sc-charged">{p.card.sections.length ? p.card.sections.join("; ") : t("sc_none")}</div></div>
          </section>
          <TabBar tabs={TABS} labels={labels} tab={tab} onTab={(k) => { const n = new URLSearchParams(sp); n.set("tab", k); setSp(n, { replace: true, state: loc.state }); }} />
          <div role="tabpanel">
            {tab === "facts" && <FactsTab p={p} />}
            {tab === "summary" && <div id="rcd-summary"><SummaryTab c={p} /></div>}
            {tab === "sections" && <SectionsTab p={p} />}
            {tab === "persons" && <PersonsTab p={p} here={here} />}
            {tab === "forms" && <div className="infonote pilot" id="rcd-forms">{t("rcd_forms_note")}</div>}
            {tab === "lifecycle" && <LifeCycle p={p} caseId={caseId} onChange={() => setTick(tick + 1)} />}
          </div>
        </>
      )}
    </Frame>
  );
}
