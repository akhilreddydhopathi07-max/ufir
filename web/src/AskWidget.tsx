// Ask u-FIR, bottom right on every page: a 🤖 button opens a small chat with ready questions, the answer (the same service as the
// Ask page: POST /ask, no language model, role-filtered, one audit entry per question; answers come back in well under a second)
// and "continue with" suggestions after each answer. The conversation is the Ask page's own (one per tab), so "Open the full page"
// shows the same turns. Department forms are one tap away from here too.
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { get } from "./api";
import { AnswerBody, ask, convo, type Turn } from "./pages/Ask";
import { useApp } from "./state";

const EVENT = "ufir-ask";
/** Open the widget from anywhere (a Home button, a chip); with a question, it is asked straight away. */
export function openAsk(question?: string) {
  window.dispatchEvent(new CustomEvent(EVENT, { detail: question || "" }));
}

// What to ask next after each kind of answer, and the screen that shows it in full.
const NEXT: Record<string, string[]> = {
  register_counts: ["cases by offence type in 2026", "number of cases by month", "how many litres were seized by station in 2026"],
  register_seizures: ["seizures by offence type", "ID liquor seized in 2026", "top hotspots in my jurisdiction"],
  repeat_offenders: ["pending arrests in my station", "top hotspots in my jurisdiction"],
  top_hotspots: ["hotspots for fermented jaggery wash", "repeat offenders in my jurisdiction", "cases by offence type in 2026"],
  pending_arrests: ["repeat offenders in my jurisdiction", "number of cases by month"],
  rule_lookup: ["text of section 23 of the Prohibition Act", "rule on compounding an offence under the excise act"],
  charging_practice: ["what does section 59 of the Excise Act say", "cases by offence type in 2025"],
  sections_for_case: ["how is illicitly distilled liquor charged"],
  cases_in_place: ["top hotspots in my jurisdiction", "number of cases by month"],
  cases_against: ["repeat offenders in my jurisdiction"],
};
const PAGE: Record<string, [string, string]> = {
  register_counts: ["j_go_metric", "/metrics/cases?by=month"], register_seizures: ["j_go_seizures", "/metrics/litres?by=offence"],
  repeat_offenders: ["nav_repeat", "/review/repeat-accused"], top_hotspots: ["j_qa_patterns", "/patterns"], pending_arrests: ["ck_pending", "/review/pending-arrests"],
  charging_practice: ["ck_charging", "/review/charging"], cases_in_place: ["nav_cases", "/cases"],
};
const FORMS_WORDS = /\b(form|forms|memo|notice|chargesheet|charge sheet|panchanama|destruction|template)\b|ఫారం|ఫారాలు|నోటీసు/i;

export default function AskWidget() {
  const { t, lang, session } = useApp();
  const nav = useNavigate();
  const loc = useLocation();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [, force] = useState(0);
  const [ex, setEx] = useState<string[]>([]);
  const [forms, setForms] = useState<{ id: string; name: string }[] | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const end = useRef<HTMLDivElement>(null);
  if (session && convo.user !== session.user_id) { convo.user = session.user_id; convo.turns = []; }
  const turns: Turn[] = convo.turns;

  useEffect(() => {
    if (!session) return;
    get<{ examples: Record<string, string[]> }>("/ask/examples", session)
      .then((r) => setEx(Object.values(r.examples).map((x) => x[0]).filter(Boolean).slice(0, 7))).catch(() => setEx([]));
  }, [session?.user_id]);  // eslint-disable-line react-hooks/exhaustive-deps

  const send = async (text: string) => {
    const s = text.trim();
    if (!s || !session || busy) return;
    setBusy(true);
    const turn: Turn = { q: s, a: null };
    convo.turns = [...convo.turns, turn];
    force((n) => n + 1);
    try { turn.a = await ask(session, s, lang); } catch { turn.failed = true; }
    convo.turns = [...convo.turns];
    setBusy(false);
    force((n) => n + 1);
    setTimeout(() => end.current?.scrollIntoView({ block: "end" }), 30);
  };

  useEffect(() => {
    const h = (e: Event) => {
      setOpen(true);
      const question = (e as CustomEvent<string>).detail;
      if (question) send(question);
      setTimeout(() => input.current?.focus(), 30);
    };
    window.addEventListener(EVENT, h);
    return () => window.removeEventListener(EVENT, h);
  });
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("keydown", k);
    setTimeout(() => input.current?.focus(), 30);
    return () => document.removeEventListener("keydown", k);
  }, [open]);
  const last = turns[turns.length - 1];
  const wantsForms = !!last && FORMS_WORDS.test(last.q);
  useEffect(() => {
    if (!open || forms || !session || !(wantsForms || turns.length === 0)) return;
    get<{ templates: { id: string; name: string }[] }>("/forms/custom", session).then((r) => setForms(r.templates)).catch(() => setForms([]));
  }, [open, wantsForms, turns.length, session?.user_id]);  // eslint-disable-line react-hooks/exhaustive-deps

  if (!session || loc.pathname === "/ask") return null;
  const openCase = (id: string) => { setOpen(false); nav("/cases/" + encodeURIComponent(id), { state: { from: loc.pathname + loc.search, fromLabel: t("nav_ask") } }); };
  const submit = (e: FormEvent) => { e.preventDefault(); const s = q; setQ(""); send(s); };
  const next = last?.a ? (NEXT[last.a.intent || ""] || ex.slice(0, 3)).filter((x) => x !== last.q) : [];
  const page = last?.a?.intent ? PAGE[last.a.intent] : undefined;
  const FormsCard = () => (
    <div className="ask-forms">
      <b>{t("j_ask_forms_head")}</b>
      <Link to="/forms" onClick={() => setOpen(false)}>{t("nav_dept_forms")} →</Link>
      <Link to="/forms?tab=custom" onClick={() => setOpen(false)}>{t("j_cf_make")} →</Link>
      {(forms || []).slice(0, 4).map((f) => <Link key={f.id} to={`/forms?tab=custom&tpl=${encodeURIComponent(f.id)}`} onClick={() => setOpen(false)}>{f.name} →</Link>)}
    </div>
  );
  return (
    <>
      {open && (
        <section className="card ask-panel fade" role="dialog" aria-label={t("nav_ask")} aria-modal="false">
          <header>
            <span aria-hidden="true" style={{ fontSize: "1.5rem" }}>🤖</span>
            <b>{t("nav_ask")}</b>
            <span className="sp" />
            <button type="button" onClick={() => { setOpen(false); nav("/ask"); }}>{t("j_ask_full")}</button>
            <button type="button" onClick={() => setOpen(false)} aria-label={t("close")}>✕</button>
          </header>
          <div className="ask-body" aria-live="polite">
            {turns.length === 0 && (
              <>
                <p>{t("j_ask_hello")}</p>
                <div className="ask-sugg" role="group" aria-label={t("ask_try")}>
                  {ex.map((e) => <button key={e} type="button" className="chip" disabled={busy} onClick={() => send(e)}>{e}</button>)}
                </div>
                <FormsCard />
              </>
            )}
            {turns.slice(-6).map((x, i) => (
              <div key={i} className="turn">
                <div className="bubble you"><span className="sr">{t("ask_you")}: </span>{x.q}</div>
                <div className="card bubble answer">
                  {x.failed ? <div className="alert">{t("load_failed")}</div> : !x.a ? <p className="note">{t("j_answering")}</p> : <AnswerBody a={x.a} onOpen={openCase} />}
                </div>
              </div>
            ))}
            {wantsForms && <FormsCard />}
            {last?.a && (next.length > 0 || page) && (
              <div className="ask-next">
                <span className="lbl">{t("j_ask_next")}</span>
                <div className="ask-sugg">
                  {next.slice(0, 3).map((e) => <button key={e} type="button" className="chip" disabled={busy} onClick={() => send(e)}>↪ {e}</button>)}
                </div>
                {page && <Link to={page[1]} onClick={() => setOpen(false)} className="btn">{t("j_ask_see", { p: t(page[0]) })} →</Link>}
              </div>
            )}
            <div ref={end} />
          </div>
          <form className="ask-form" onSubmit={submit}>
            <label className="sr" htmlFor="askw-in">{t("ask_placeholder")}</label>
            <input id="askw-in" ref={input} className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("ask_placeholder")} autoComplete="off" />
            <button type="submit" className="btn primary" disabled={busy || !q.trim()}>{busy ? t("working") : t("ask_send")}</button>
          </form>
        </section>
      )}
      <button type="button" className="ask-fab" aria-expanded={open} onClick={() => setOpen(!open)} title={t("nav_ask")}>
        <span className="emo" aria-hidden="true">🤖</span><span className="ask-lbl">{open ? t("close") : t("nav_ask")}</span>
      </button>
    </>
  );
}
