import { useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
import { Icon } from "../Icon";
import { date, num } from "../i18n";
import { PageHead } from "../Shell";
import { useApp } from "../state";
import { Dialog, OffenceChip, RestrictedBox, pct, useRead } from "../ui";
import CaseForms from "./CaseForms";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Fact = { fact_id: string; doc_id: string; field: string; value: any; confidence: number; rule: string | null };
type Span = { fact_id: string; field: string; start: number; end: number };
type Person = { person_id: string; name: string; roles: string[]; other_cases_in_scope: string[]; linked_elsewhere: any[] };
type CaseData = {
  case_id: string; meta: { station: string; district: string; cr_no: string; fir_date: string; documents: { doc_id: string; file: string }[] };
  summary: { text: string; fact_ids: string[] }[]; timeline: { date: string; text: string }[]; info: { facts_total: number }; persons: Person[]; legal: { suggestions: number };
};
type Suggestion = { suggestion_id: string; tier: string; role: string; citation: string; title?: string; reason_en?: string; reason_te?: string; statute_passage?: string; source_url?: string; fetched?: string; sha256_text?: string };
type Legal = { suggestions: Suggestion[]; flags: any[]; charged?: { offence_type: string; charged: string; level?: string; practice_2025?: { pattern: string; share_2025: number }[] } };
type Charging = { scores?: { shown?: boolean; shown_station?: boolean }; top?: [string, number][]; top_station?: [string, number][]; charged?: string; share_charged?: number };

const TABS = ["facts", "summary", "sections", "persons", "forms"] as const;
type Tab = (typeof TABS)[number];
// the v1 and v2 names for the same tabs (?tab=legal, ?tab=evidence, ?tab=draft)
const TAB_ALIAS: Record<string, Tab> = { evidence: "facts", facts: "facts", summary: "summary", legal: "sections", sections: "sections", persons: "persons", draft: "forms", forms: "forms" };
const SKIP = new Set(["lat", "lon", "role", "event_type", "placeholder_id", "pseudonymised_id", "class", "family", "status", "rules", "quantity", "item"]);

/** A date in a fact's value ("2026-09-01" or "01-09-2026" as the register writes it) shown as "1 Sep 2026"; anything else unchanged. */
function asDate(lang: "en" | "te", x: string): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(x)) return date(lang, x);
  const m = /^(\d{2})-(\d{2})-(\d{4})$/.exec(x);
  return m ? date(lang, `${m[3]}-${m[2]}-${m[1]}`) : x;
}

function useFactValue() {
  const { t, lang } = useApp();
  // As v2's _fact_value: the stored values of a fact, joined, without the internal keys.
  return (f: Fact): string => {
    const v = f.value && typeof f.value === "object" && !Array.isArray(f.value) ? f.value : { value: f.value };
    const keep: string[] = [];
    for (const [k, x] of Object.entries(v)) {
      if (SKIP.has(k) || x === null || x === undefined || x === "" || (Array.isArray(x) && !x.length) || (typeof x === "object" && !Array.isArray(x) && !Object.keys(x as object).length)) continue;
      keep.push(typeof x === "boolean" ? t(x ? "yes" : "ckl_no") : typeof x === "object" ? JSON.stringify(x) : asDate(lang, String(x)));
    }
    return keep.join(" · ").slice(0, 220);
  };
}

function DocView({ docId, file, hot, setHot }: { docId: string; file: string; hot: string | null; setHot: (f: string | null) => void }) {
  const { t } = useApp();
  const doc = useRead<{ text: string; spans: Span[] }>("/documents/" + docId);
  if (doc.restricted) return <RestrictedBox r={doc.restricted} />;
  if (!doc.data) return <p className="note">{doc.failed ? t("load_failed") : t("loading")}</p>;
  const { text, spans } = doc.data;
  const out: (string | JSX.Element)[] = [];
  let pos = 0;
  for (const sp of [...(spans || [])].sort((a, b) => a.start - b.start)) {
    if (sp.start < pos) continue;
    out.push(text.slice(pos, sp.start));
    out.push(<mark key={sp.fact_id + sp.start} className={hot === sp.fact_id ? "hot" : ""} onMouseEnter={() => setHot(sp.fact_id)} onMouseLeave={() => setHot(null)}>{text.slice(sp.start, sp.end)}</mark>);
    pos = sp.end;
  }
  out.push(text.slice(pos));
  return (<><div className="note">{file}</div><div className="doc">{out}</div></>);
}

function FactsTab({ c, facts }: { c: CaseData; facts: Fact[] }) {
  const { t } = useApp();
  const [hot, setHot] = useState<string | null>(null);
  const value = useFactValue();
  const fld = (f: string) => (t("fld_" + f) !== "fld_" + f ? t("fld_" + f) : f.replace(/_/g, " "));
  // "Station and district column", with the stored rule name ("register column: station_district") on hover
  const src = (r: string | null) => {
    if (!r || !r.startsWith("register:")) return <>{r || "—"}</>;
    const k = "col_" + r.slice(9);
    const raw = t("src_register_col", { c: r.slice(9) });
    return <span title={raw}>{t(k) !== k ? t(k) : raw}</span>;
  };
  return (
    <div className="cols">
      <div>
        <div className="h3">{t("doc_head")}</div>
        {c.meta.documents.map((d) => <DocView key={d.doc_id} docId={d.doc_id} file={d.file} hot={hot} setHot={setHot} />)}
      </div>
      <div>
        <div className="h3">{t("facts_n", { n: facts.length })}</div>
        <p className="note" style={{ marginBottom: 8 }}>{t("hover_fact")}</p>
        <div className="tablewrap inner" tabIndex={0}>
          <table className="t">
            <thead><tr><th>{t("f_field")}</th><th>{t("f_value")}</th><th>{t("f_source")}</th><th className="num">{t("f_conf")}</th></tr></thead>
            <tbody>
              {facts.map((f) => (
                <tr key={f.fact_id} className={hot === f.fact_id ? "hot" : ""} onMouseEnter={() => setHot(f.fact_id)} onMouseLeave={() => setHot(null)} tabIndex={0} onFocus={() => setHot(f.fact_id)} onBlur={() => setHot(null)}>
                  <td>{fld(f.field)}</td><td style={{ overflowWrap: "anywhere" }}>{value(f)}</td><td>{src(f.rule)}</td><td className="num">{f.confidence.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function SummaryTab({ c }: { c: CaseData }) {
  const { t, lang } = useApp();
  return (
    <div className="stack">
      <div className="card pad">
        {c.summary.map((s, i) => <div key={i} className="sentence">{s.text} <span className="tag">{t("n_facts", { n: s.fact_ids.length })}</span></div>)}
      </div>
      {c.timeline.length > 0 && (
        <>
          <div className="h3">{t("timeline")}</div>
          <div className="tablewrap" tabIndex={0}>
            <table className="t">
              <thead><tr><th>{t("c_date")}</th><th>{t("a_event")}</th></tr></thead>
              <tbody>{c.timeline.map((x, i) => <tr key={i}><td style={{ whiteSpace: "nowrap" }}>{date(lang, x.date)}</td><td>{x.text}</td></tr>)}</tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

const TIER: Record<string, [string, string]> = { core: ["lbl_main", "prim"], conditional: ["lbl_conditional", "cond"], procedural: ["lbl_procedure", "proc"] };
const ROLE: Record<string, string> = { penalty: "lbl_penalty", prohibition: "lbl_prohibition", confiscation: "lbl_confiscation", procedural: "lbl_procedure", general: "lbl_general" };

function SectionsTab({ caseId, legal }: { caseId: string; legal: Legal }) {
  const { t, lang, status } = useApp();
  const [all, setAll] = useState(false);
  const [statute, setStatute] = useState<Suggestion | null>(null);
  const chargingOn = !!status && status.ok && status.features_on.includes("charging");
  const cp = useRead<Charging>(chargingOn ? `/cases/${caseId}/charging` : null).data;
  const shown = legal.suggestions;
  const charging = shown.filter((s) => s.tier === "core" && (s.role === "prohibition" || s.role === "penalty"));
  const ch = legal.charged;
  const line = (xs: [string, number][]) => xs.filter(([, s]) => s >= 0.005).map(([k, s]) => `${k} — ${pct(s)}`).join("; ");
  return (
    <>
      <div className="alert" style={{ marginBottom: 16 }}>{t("officer_decides")}</div>
      <div className="cols legal">
        <div className="stack">
          <div className="h3" style={{ marginBottom: 0 }}>{t("sugg_head")}</div>
          <label className="switch"><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> {t("show_all")}</label>
          <div className="note">{t("sugg_counts", { c: charging.length, o: shown.length - charging.length })}</div>
          {(all ? shown : charging).map((s) => {
            const tier = TIER[s.tier] || [s.tier, ""];
            const role = ROLE[s.role] || s.role;
            return (
              <div key={s.suggestion_id} className="card pad sugg">
                <span className="cite">{s.citation}</span>
                <span className="tags"><span className={"tag " + tier[1]}>{t(tier[0])}</span>{t(role) !== t(tier[0]) && <span className="tag">{t(role)}</span>}</span>
                <div>{s.title || ""}</div>
                <div className="why"><b>{t("why")}:</b> {lang === "te" && s.reason_te ? s.reason_te : s.reason_en}</div>
                <button type="button" className="btn" onClick={() => setStatute(s)}>{t("statute_btn")} <Icon name="book" size={18} /></button>
              </div>
            );
          })}
        </div>
        <div className="stack">
          <div className="h3" style={{ marginBottom: 0 }}>{t("charged_head")}</div>
          {ch && ch.charged !== undefined && (
            <div className="card pad charged-box">
              <div className="big">{ch.charged}</div>
              <OffenceChip o={ch.offence_type} />
              {ch.practice_2025 && ch.practice_2025.length > 0 && (
                <p className="note" style={{ marginTop: 10 }}>
                  {t(ch.level === "section" ? "practice_case_section" : "practice_case")} {ch.practice_2025.map((p) => `${p.pattern} — ${pct(p.share_2025)}`).join("; ")}
                </p>
              )}
            </div>
          )}
          {cp && cp.scores?.shown && cp.top && cp.top.length > 0 && (
            <div className="card pad">
              <div className="h3">{t("cp_head")}</div>
              <div>{t("cp_across")}: {line(cp.top)}</div>
              {cp.scores.shown_station && cp.top_station && cp.top_station.length > 0 && <div>{t("cp_station")}: {line(cp.top_station)}</div>}
              <p className="note" style={{ marginTop: 8 }}>{t("cp_this", { c: cp.charged || "", p: num(100 * (cp.share_charged || 0)) })} {t("cp_note2")}</p>
            </div>
          )}
          {(legal.flags || []).map((f, i) => <div key={i} className="flag">{lang === "te" && f.message_te ? f.message_te : f.message || f.type || ""}</div>)}
        </div>
      </div>
      {statute && (
        <Dialog title={`${statute.citation} — ${statute.title || ""}`} onClose={() => setStatute(null)}>
          <div className="doc" style={{ fontFamily: "inherit" }}>{statute.statute_passage || ""}</div>
          <p className="note" style={{ overflowWrap: "anywhere" }}>{t("statute_src", { u: statute.source_url || "—", d: statute.fetched || "—", h: (statute.sha256_text || "").slice(0, 12) })}</p>
        </Dialog>
      )}
    </>
  );
}

function PersonsTab({ c, from }: { c: CaseData; from: string }) {
  const { t } = useApp();
  if (!c.persons.length) return <p className="note">{t("no_persons")}</p>;
  const role = (r: string) => (t("r_" + r) !== "r_" + r ? t("r_" + r) : r);
  return (
    <div className="stack">
      {c.persons.map((p) => (
        <div key={p.person_id} className="card pad stack">
          <div>
            <div className="h3" style={{ marginBottom: 2 }}>{p.name}</div>
            <span className="tag">{p.roles.map(role).join(", ")}</span> <span className="note">{t("pseudo_id")}: {p.person_id}</span>
          </div>
          {p.other_cases_in_scope.length > 0 ? (
            <div>
              <div className="note" style={{ marginBottom: 6 }}>{t("other_cases")}</div>
              <div className="caselinks">{p.other_cases_in_scope.map((oc) => <Link key={oc} className="btn" to={"/cases/" + encodeURIComponent(oc)} state={{ from }}>{oc}</Link>)}</div>
            </div>
          ) : <div className="note">{t("no_other")}</div>}
          {(p.linked_elsewhere || []).map((stub, i) => <RestrictedBox key={i} r={stub} />)}
        </div>
      ))}
    </div>
  );
}

export default function Case() {
  const { caseId = "" } = useParams();
  const { t, lang } = useApp();
  const loc = useLocation();
  const [sp, setSp] = useSearchParams();
  const tab: Tab = TAB_ALIAS[sp.get("tab") || ""] || "facts";
  const st = (loc.state as { from?: string; fromLabel?: string } | null) || {};
  const from = st.from || "/cases";
  const here = loc.pathname + loc.search;

  const c = useRead<CaseData>("/cases/" + encodeURIComponent(caseId), { lang });
  const ok = !!c.data;                                      // nothing else is asked for until the case itself is in scope
  const facts = useRead<{ facts: Fact[] }>(ok ? `/cases/${encodeURIComponent(caseId)}/facts` : null);
  const legal = useRead<Legal>(ok ? `/cases/${encodeURIComponent(caseId)}/legal` : null);

  const back = <Link className="backlink" to={from}>‹ {st.fromLabel ? t("back_to_page", { x: st.fromLabel }) : from.startsWith("/cases") && !from.startsWith("/cases/") ? t("back_cases") : t("back")}</Link>;
  const crumbs = [t("nav_home"), t("nav_cases")];
  const links = [null, "/cases"];
  if (c.restricted) {
    return (<div className="fade">{back}<PageHead crumbs={[...crumbs, t("case")]} crumbLinks={links} title={caseId} sentence="" /><RestrictedBox r={c.restricted} /></div>);
  }
  if (c.notFound || c.failed) {
    return (<div className="fade">{back}<PageHead crumbs={[...crumbs, t("case")]} crumbLinks={links} title={caseId} sentence="" /><div className="alert" role="alert">{t(c.notFound ? "not_found" : "load_failed")}</div></div>);
  }
  if (!c.data) return <p className="note">{t("loading")}</p>;

  const m = c.data.meta;
  const fs = facts.data?.facts || [];
  const accused = fs.filter((f) => f.field === "person" && f.value?.role === "accused").length;
  const seizures = fs.filter((f) => f.field === "seizure").map((f) => `${f.value?.register_item || f.value?.item || ""}: ${f.value?.quantity_as_written || ""}`.replace(/^: /, ""));
  const vehicles = fs.find((f) => f.field === "vehicle_count")?.value?.n;
  const offence = legal.data?.charged?.offence_type || fs.find((f) => f.field === "offence_type")?.value?.nature;
  const labels: Record<Tab, string> = { facts: t("tab_facts"), summary: t("sec_summary"), sections: `${t("sec_legal")} (${c.data.legal.suggestions})`, persons: t("sec_persons"), forms: t("sec_forms") };
  return (
    <div className="fade">
      {back}
      <PageHead crumbs={[...crumbs, `${t("c_crno")} ${m.cr_no}`]} crumbLinks={links} title={`${t("c_crno")} ${m.cr_no} — ${m.station}, ${m.district}`} sentence={t("case_sentence")} />
      <section className="card sumcard" aria-label={t("sec_summary")}>
        <div className="f"><div className="k">{t("c_crno")}</div><div className="v">{m.cr_no}</div><div className="note">{caseId}</div></div>
        <div className="f"><div className="k">{t("sc_station")}</div><div className="v">{m.station}, {m.district}</div></div>
        <div className="f"><div className="k">{t("c_date")}</div><div className="v">{date(lang, m.fir_date)}</div></div>
        <div className="f"><div className="k">{t("c_offence")}</div><div className="v"><OffenceChip o={offence} /></div></div>
        <div className="f"><div className="k">{t("c_accused")}</div><div className="v" id="sc-accused">{facts.data ? num(accused) : "…"}</div></div>
        <div className="f"><div className="k">{t("sc_seizure")}</div><div className="v" id="sc-seizure">{facts.data ? (seizures.length ? seizures.map((s, i) => <div key={i}>{s}</div>) : t("sc_none")) : "…"}{vehicles ? <div>{t("sc_vehicles", { n: num(vehicles) })}</div> : null}</div></div>
        <div className="f wide"><div className="k">{t("charged_head")}</div><div className="v charged" id="sc-charged">{legal.data ? legal.data.charged?.charged || t("sc_none") : "…"}</div></div>
      </section>
      <div className="tabs" role="tablist">
        {TABS.map((k) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => { const n = new URLSearchParams(sp); n.set("tab", k); setSp(n, { replace: true, state: loc.state }); }}>{labels[k]}</button>
        ))}
      </div>
      <div role="tabpanel">
        {tab === "facts" && (facts.data ? <FactsTab c={c.data} facts={fs} /> : <p className="note">{t("loading")}</p>)}
        {tab === "summary" && <SummaryTab c={c.data} />}
        {tab === "sections" && (legal.data ? <SectionsTab caseId={caseId} legal={legal.data} /> : <p className="note">{t("loading")}</p>)}
        {tab === "persons" && <PersonsTab c={c.data} from={here} />}
        {tab === "forms" && <CaseForms caseId={caseId} />}
      </div>
    </div>
  );
}
