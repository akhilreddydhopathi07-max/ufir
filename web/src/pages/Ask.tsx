// Ask u-FIR: questions about the register, answered by the existing service (POST /ask), which logs each question once.
// No language model is used. The conversation lives in this tab's memory only: it survives opening a case and coming back,
// not a reload. A question in the address (?ask=…) is asked once and then removed from the address, so a reload or the
// back button never asks (and logs) it again.
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, get, type Restricted } from "../api";
import { num } from "../i18n";
import { PageHead } from "../Shell";
import { useApp } from "../state";
import { OffenceChip, RestrictedBox, pyRound } from "../ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type Answer = { question: string; intent: string | null; recognised: boolean; slots: any; lines: string[]; items: any[]; sources?: { cases?: string[] };
  restricted?: Restricted[]; title?: string; audit_seq?: number };
export type Turn = { q: string; a: Answer | null; failed?: boolean };

export const convo: { user: string; turns: Turn[] } = { user: "", turns: [] };   // this tab's conversation, kept while you move between pages (shared with the Ask u-FIR widget)
const asked = new Set<string>();                                             // ?ask= questions already asked, by history entry

export async function ask(session: any, q: string, lang: string): Promise<Answer> {
  const r = await fetch("/ask", { method: "POST", headers: { "Content-Type": "application/json", "X-Role": session.role, "X-User": session.user_id,
    ...(session.jurisdiction ? { "X-Jurisdiction": session.jurisdiction } : {}) }, body: JSON.stringify({ question: q, lang }) });
  if (!r.ok) throw new ApiError(r.status, null);
  return r.json();
}

const OFF = new Set(["Illicitly Distilled - Liquor", "Fermented Jaggery Wash", "Duty Paid - Liquor", "Duty Paid - Beer", "Public Consumption", "Non-Duty Paid - Liquor",
  "Non-Duty Paid - Beer", "Dry Ganja", "Narcotics Drugs & Psychotropic Substances"]);

export function AnswerBody({ a, onOpen }: { a: Answer; onOpen: (id: string) => void }) {
  const { t } = useApp();
  const items = a.items || [];
  const lines = a.lines || [];
  let body: ReactNode;
  if (!a.recognised) {
    body = <><div className="infonote" id="ask-unknown">{t("ask_unknown")}</div>{lines.map((l, i) => <p key={i} className="note">{l}</p>)}</>;
  } else if (items.length && typeof items[0] === "object" && "cases" in items[0] && "key" in items[0]) {          // counts
    body = (
      <>
        <div className="tablewrap inner small" tabIndex={0}><table className="t ask-counts">
          <thead><tr><th>{a.slots?.group_by === "offence" ? t("c_offence") : ""}</th><th className="num">{t("c_cases")}</th><th className="num">{t("c_litres")}</th><th className="num">{t("c_kg")}</th></tr></thead>
          <tbody>{items.map((x, i) => (
            <tr key={i}><td>{OFF.has(x.key) ? <OffenceChip o={x.key} /> : x.key}</td><td className="num">{num(x.cases)}</td>
              <td className="num">{pyRound(x.litres || 0, 1)}</td><td className="num">{pyRound(x.kgs || 0, 1)}</td></tr>))}
          </tbody>
        </table></div>
        {lines.slice(items.length).map((l, i) => <p key={i} className="note">{l}</p>)}
      </>
    );
  } else if (items.length && typeof items[0] === "object" && "passage" in items[0]) {                              // the rules: the text itself
    body = (
      <>
        {items.map((x, i) => (
          <div key={i} className="stack" style={{ gap: 4, marginBottom: 10 }}>
            <b className="ask-ref">{x.ref}</b>
            <span className="note">{x.label}{x.file ? ` · ${x.file}, page ${x.page}` : ""}{x.note ? ` · ${x.note}` : ""}</span>
            <div className="doc passage">{x.passage}</div>
          </div>
        ))}
        {lines.filter((l) => !l.endsWith("]")).map((l, i) => <p key={i} className="note">{l}</p>)}
      </>
    );
  } else if (items.length && typeof items[0] === "object" && "table" in items[0]) {                                // a list, as on its screen
    body = (
      <>
        {lines.map((l, i) => <p key={i} className="note">{l}</p>)}
        {items.map((x, i) => (
          <div key={i} style={{ marginBottom: 8 }}>
            <div className="tablewrap inner small" tabIndex={0}><table className="t">
              <thead><tr>{x.table.columns.map((c: string, j: number) => <th key={j}>{c}</th>)}</tr></thead>
              <tbody>{x.table.rows.map((r: any[], j: number) => <tr key={j}>{r.map((v, k) => <td key={k} className={typeof v === "number" ? "num" : ""}>{v === null ? "" : String(v)}</td>)}</tr>)}</tbody>
            </table></div>
            {x.table.total > x.table.rows.length && <p className="note">{t("ask_rows", { a: x.table.rows.length, n: num(x.table.total) })}</p>}
          </div>
        ))}
      </>
    );
  } else if (items.length && typeof items[0] === "object" && "cases_in_scope" in items[0]) {                       // persons
    body = (
      <div className="tablewrap inner small" tabIndex={0}><table className="t">
        <thead><tr><th>{t("c_person")}</th><th className="num">{t("c_ncases")}</th></tr></thead>
        <tbody>{items.slice(0, 200).map((x, i) => <tr key={i}><td><span className="crno">{x.name}</span><span className="under">{t("pseudo_id")}: {x.person_id}</span></td><td className="num">{num(x.cases_in_scope.length)}</td></tr>)}</tbody>
      </table></div>
    );
  } else {
    body = lines.length ? <div className="answer-lines">{lines.map((l, i) => <div key={i}>{l}</div>)}</div> : null;
  }
  const cases = (a.sources?.cases || []).slice(0, 200);
  return (
    <>
      {a.title && <div className="h3" style={{ marginBottom: 6 }}>{a.title}</div>}
      {body}
      {(a.restricted || []).map((s, i) => <RestrictedBox key={i} r={s} />)}
      {cases.length > 0 && (
        <div style={{ marginTop: 10 }}>
          <div className="note" style={{ marginBottom: 6 }}>{t("ask_open")}</div>
          <div className="caselinks">{cases.map((c) => <button key={c} type="button" className="btn caselink" onClick={() => onOpen(c)}>{c}</button>)}</div>
        </div>
      )}
      {a.audit_seq && <div className="audit-line" data-seq={a.audit_seq}>{t(a.intent === "rule_lookup" ? "ask_logged_rules" : "ask_logged", { n: num(a.audit_seq) })}</div>}
    </>
  );
}

export default function Ask() {
  const { t, lang, session, status } = useApp();
  const nav = useNavigate();
  const loc = useLocation();
  const [sp, setSp] = useSearchParams();
  if (session && convo.user !== session.user_id) { convo.user = session.user_id; convo.turns = []; }
  const [turns, setTurns] = useState<Turn[]>(convo.turns);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [ex, setEx] = useState<string[]>([]);
  const end = useRef<HTMLDivElement>(null);
  const on = (f: string) => !!status?.features_on.includes(f);

  useEffect(() => {
    if (!session) return;
    get<{ examples: Record<string, string[]> }>("/ask/examples", session).then((r) => setEx(Object.values(r.examples).map((x) => x[0]).filter(Boolean).slice(0, 6))).catch(() => setEx([]));
  }, [session?.user_id]);  // eslint-disable-line react-hooks/exhaustive-deps

  const send = async (text: string) => {
    const s = text.trim();
    if (!s || !session || busy) return;
    setBusy(true);
    const turn: Turn = { q: s, a: null };
    convo.turns = [...convo.turns, turn];
    setTurns(convo.turns);
    try { turn.a = await ask(session, s, lang); } catch { turn.failed = true; }
    convo.turns = [...convo.turns];
    setTurns(convo.turns);
    setBusy(false);
    setTimeout(() => end.current?.scrollIntoView({ block: "end" }), 50);
  };

  // ?ask=<question>: remove it from the address first (replace), then ask it once
  useEffect(() => {
    const pending = sp.get("ask");
    if (!pending || !session) return;
    const key = loc.key + "|" + pending;
    const n = new URLSearchParams(sp);
    n.delete("ask");
    setSp(n, { replace: true });
    if (asked.has(key)) return;
    asked.add(key);
    send(pending);
  }, [sp, session?.user_id]);  // eslint-disable-line react-hooks/exhaustive-deps

  const submit = (e: FormEvent) => { e.preventDefault(); const s = q; setQ(""); send(s); };
  const open = (id: string) => nav("/cases/" + encodeURIComponent(id), { state: { from: "/ask", fromLabel: t("nav_ask") } });
  return (
    <div className="fade askpage">
      <PageHead crumbs={[t("nav_home"), t("grp_case"), t("nav_ask")]} title={t("nav_ask")} sentence={t("s_ask")} />
      <div className="stack" style={{ gap: 6, marginBottom: 14 }}>
        <p className="infonote" id="ask-intro" style={{ marginBottom: 0 }}>{t("ask_intro")}</p>
        {on("rules") && <p className="note">{t("rl_hint")}</p>}
        {on("ask_insights") && <p className="note">{t("ask_p22_hint")}</p>}
      </div>
      {ex.length > 0 && (
        <div className="filters" role="group" aria-label={t("ask_try")}>
          <span className="note">{t("ask_try")}:</span>
          {ex.map((e) => <button key={e} type="button" className="chip suggestion" disabled={busy} onClick={() => send(e)}>{e}</button>)}
        </div>
      )}
      <div className="chat" aria-live="polite">
        {turns.length === 0 && <p className="note">{t("ask_empty")}</p>}
        {turns.map((x, i) => (
          <div key={i} className="turn">
            <div className="bubble you"><span className="sr">{t("ask_you")}: </span>{x.q}</div>
            <div className="card bubble answer">
              {x.failed ? <div className="alert">{t("load_failed")}</div> : !x.a ? <p className="note">{t("loading")}</p> : <AnswerBody a={x.a} onOpen={open} />}
            </div>
          </div>
        ))}
        <div ref={end} />
      </div>
      <form className="askbar card" onSubmit={submit}>
        <label className="sr" htmlFor="ask-in">{t("ask_placeholder")}</label>
        <input id="ask-in" className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("ask_placeholder")} autoComplete="off" />
        <button type="submit" className="btn primary" disabled={busy || !q.trim()}>{busy ? t("working") : t("ask_send")}</button>
      </form>
    </div>
  );
}
