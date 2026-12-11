// Parts of the case page that draw the same way for a register case (Case.tsx) and for a case registered through u-FIR
// (RegisteredCase.tsx): the text with its facts marked, the facts table, the summary with its timeline, the statute dialog, the tabs.
import type { ReactNode } from "react";
import { date } from "../i18n";
import { useApp } from "../state";
import { Dialog } from "../ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type Span = { fact_id: string; field: string; start: number; end: number };
export type FactRow = { fact_id: string; field: string; value: any; confidence: number | null; rule: string | null };
export type Statute = { citation: string; title?: string; statute_passage?: string; source_url?: string; fetched?: string; sha256_text?: string };

/** A document's text with each fact's span marked; hovering a mark lights the fact's row and the other way round. */
export function DocMarks({ text, spans, file, hot, setHot }: { text: string; spans: Span[]; file: string; hot: string | null; setHot: (f: string | null) => void }) {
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

/** The facts table: Field, Value, Source, Confidence. The caller says how each cell reads. */
export function FactsTable<F extends FactRow>({ facts, hot, setHot, field, value, source, conf }: {
  facts: F[]; hot: string | null; setHot: (f: string | null) => void; field: (f: F) => ReactNode; value: (f: F) => ReactNode; source: (f: F) => ReactNode; conf: (f: F) => ReactNode;
}) {
  const { t } = useApp();
  return (
    <div className="tablewrap inner" tabIndex={0}>
      <table className="t">
        <thead><tr><th>{t("f_field")}</th><th>{t("f_value")}</th><th>{t("f_source")}</th><th className="num">{t("f_conf")}</th></tr></thead>
        <tbody>
          {facts.map((f) => (
            <tr key={f.fact_id} className={hot === f.fact_id ? "hot" : ""} onMouseEnter={() => setHot(f.fact_id)} onMouseLeave={() => setHot(null)} tabIndex={0} onFocus={() => setHot(f.fact_id)} onBlur={() => setHot(null)}>
              <td>{field(f)}</td><td style={{ overflowWrap: "anywhere" }}>{value(f)}</td><td>{source(f)}</td><td className="num">{conf(f)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function SummaryTab({ c }: { c: { summary: { text: string; fact_ids: string[] }[]; timeline: { date: string; text: string }[] } }) {
  const { t, lang } = useApp();
  return (
    <div className="stack">
      <div className="card pad">
        {c.summary.map((s, i) => <div key={i} className="sentence">{s.text} <span className="tag">{t(s.fact_ids.length === 1 ? "n_facts_one" : "n_facts", { n: s.fact_ids.length })}</span></div>)}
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

/** The verified passage of one section, with its source, fetch date and hash. */
export function StatuteDialog({ statute, onClose }: { statute: Statute; onClose: () => void }) {
  const { t } = useApp();
  return (
    <Dialog title={`${statute.citation} — ${statute.title || ""}`} onClose={onClose}>
      <div className="doc" style={{ fontFamily: "inherit" }}>{statute.statute_passage || ""}</div>
      <p className="note" style={{ overflowWrap: "anywhere" }}>{t("statute_src", { u: statute.source_url || "—", d: statute.fetched || "—", h: (statute.sha256_text || "").slice(0, 12) })}</p>
    </Dialog>
  );
}

export function TabBar<K extends string>({ tabs, labels, tab, onTab }: { tabs: readonly K[]; labels: Record<K, string>; tab: K; onTab: (k: K) => void }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((k) => (
        <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => onTab(k)}>{labels[k]}</button>
      ))}
    </div>
  );
}
