// Trust: the AI components page and the audit log (v2's two pages). Viewing, filtering and verifying the chain write nothing.
import { useState } from "react";
import { get } from "../api";
import base from "../strings/base.json";
import { date, num, roleLabel } from "../i18n";
import { useApp } from "../state";
import { Pager, useRead } from "../ui";
import { Chip, Frame, Loading, Tiles, useListState } from "./ListKit";

type Two = { en: string; te: string };
type Comp = { key: string; status: string; status_label: Two; name: Two; method: Two; inputs: Two; result_2025: Two; result_2026: Two; limits: Two; never_uses: Two };
type Comps = { statement: Two; components: Comp[]; not_shown: string[] };

// A word and a mark for each status; the colour of the border only repeats them.
const MARK: Record<string, string> = { shown: "✓", plain_count: "≈", not_passed: "✕", off: "⏻", study_only: "◇" };
const STATUSES = ["shown", "plain_count", "not_passed", "off", "study_only"];
const FIELDS: [string, keyof Comp][] = [["ai_method", "method"], ["ai_inputs", "inputs"], ["ai_2025", "result_2025"], ["ai_2026", "result_2026"], ["ai_limits", "limits"], ["ai_never", "never_uses"]];

export function AiComponents() {
  const { t, lang } = useApp();
  const title = t("nav_ai");
  const L = useListState(title);
  const d = useRead<Comps>("/ai-components");
  const st = L.get("st");
  const only = L.get("only") === "1";
  const comps = d.data?.components || [];
  const count = (s: string) => comps.filter((c) => c.status === s).length;
  const rows = comps.filter((c) => (!st || c.status === st) && (!only || (d.data as Comps).not_shown.includes(c.key)));
  return (
    <Frame group="grp_trust" title={title} sentence={t("ai_title")} line="" features={["ai_components"]} scope={L.scope} onScope={() => undefined} noScope needsLists={false} howTo={[]}
      filters={d.data ? <Chip on={only} label={`${t("ai_only")} (${num(d.data.not_shown.length)})`} onClick={() => L.set({ only: only ? null : "1", st: null })} /> : undefined}>
      {!d.data ? <Loading r={d} /> : (
        <>
          <div className="card statement" id="ai-statement">{d.data.statement[lang]}</div>
          <Tiles tiles={[
            { key: "all", label: t("ai_t_all"), value: num(comps.length), active: !st && !only, onClick: () => L.set({ st: null, only: null }) },
            ...STATUSES.map((s) => ({ key: s, label: t("ai_t_" + s), value: num(count(s)), active: st === s, onClick: () => L.set({ st: st === s ? null : s, only: null }) })),
          ]} />
          <p className="note" id="ai-not-shown" style={{ marginBottom: 12 }}>{t("ai_not_shown", { n: d.data.not_shown.length, m: comps.length })}</p>
          {(st || only) && <p className="rowcount" aria-live="polite" style={{ fontWeight: 600, marginBottom: 10 }}>{t("ai_showing", { a: num(rows.length), n: num(comps.length) })}</p>}
          {rows.length === 0 && <p className="note rows-none">{t("rows_none")}</p>}
          {rows.map((c) => (
            <article key={c.key} className="card comp" data-key={c.key} data-status={c.status} aria-labelledby={"c-" + c.key}>
              <h2 id={"c-" + c.key}>{c.name[lang]}</h2>
              <span className={"stchip " + c.status}><span className="ic" aria-hidden="true">{MARK[c.status] || "•"}</span><span className="sl">{c.status_label[lang]}</span></span>
              <dl>
                {FIELDS.map(([lab, f]) => (<div key={f} style={{ display: "contents" }}><dt>{t(lab)}</dt><dd data-f={f}>{(c[f] as Two)[lang]}</dd></div>))}
              </dl>
            </article>
          ))}
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ audit log
type Row = { seq: number; ts: string | null; actor_id: string | null; role: string | null; event_type: string; object_type: string; action: string; after_json: string | null };
type Log = { total_visible: number; not_in_your_jurisdiction: number; rows: Row[] };
type Chain = { ok: boolean; rows_checked: number; head_hash?: string; first_bad_seq?: number; reason?: string };
const EVENTS: [string | null, string][] = [[null, "ev_all"], ["officer_action", "ev_officer"], ["ai_output", "ev_ai"], ["query", "ev_query"]];
const OBJECTS = ["query", "department_form", "legal_suggestion", "fact", "draft", "identity_merge", "consistency_flag", "custom_form", "custom_form_template", "ufir_report"];   // v2's list + jury round
// jury round: one colour per kind of entry (the word stays; the colour only repeats it)
const EV_HUE: Record<string, string> = { officer_action: "c6", ai_output: "c1", query: "c3" };
const OBJ_HUE: Record<string, string> = { query: "c3", department_form: "c2", legal_suggestion: "c7", fact: "c1", draft: "c8", identity_merge: "c4", consistency_flag: "c5",
  custom_form: "c2", custom_form_template: "c7", ufir_report: "c8", review_card: "c4", network: "c4", risk_score: "c5", export: "c5" };
const KEEP = ["form", "layout", "fields", "filled", "blank", "never", "cases", "intent", "n_cases", "recognised", "decision", "action"];
const TABLES = base as unknown as Record<string, Record<string, string[]>>;
const PAGE = 50;

/** What v2 prints in "Recorded detail": the counts and names stored with the entry, never more. */
function detail(row: Row): string {
  let after: unknown = null;
  try { after = JSON.parse(row.after_json || "null"); } catch { after = null; }
  if (!after || typeof after !== "object" || Array.isArray(after)) return "";
  const o = after as Record<string, unknown>;
  return Object.keys(o).filter((k) => KEEP.includes(k) && ["number", "string"].includes(typeof o[k])).map((k) => `${k}: ${o[k]}`).join(", ").slice(0, 160);
}

/** "2026-12-11T10:48:03+00:00" -> "11 Dec 2026, 10:48" (the log stores UTC; the column header says so). */
function when(lang: "en" | "te", ts: string | null): string {
  if (!ts) return "";
  return `${date(lang, ts.slice(0, 10))}, ${ts.slice(11, 16)}`;
}

export function AuditLog() {
  const { t, lang, session, users } = useApp();
  const title = t("nav_audit");
  const L = useListState(title);
  const ev = EVENTS.some(([k]) => k === L.get("ev")) ? L.get("ev") : null;
  const ot = OBJECTS.includes(L.get("ot") || "") ? L.get("ot") : null;
  const page = Math.max(1, Number(L.get("p")) || 1);
  const log = useRead<Log>("/audit", { limit: PAGE, offset: (page - 1) * PAGE, event_type: ev, object_type: ot });
  const recent = useRead<Log>("/audit", { limit: 1000 });              // the latest 1,000 entries in scope, for the picture on top (a read; writes nothing)
  const [chain, setChain] = useState<Chain | "busy" | "failed" | null>(null);
  const verify = () => {
    if (!session) return;
    setChain("busy");
    get<Chain>("/audit/verify", session).then(setChain).catch(() => setChain("failed"));
  };
  const i = lang === "te" ? 1 : 0;
  const word = (table: string, prefix: string, v: string | null) => {
    if (!v) return <span className="note">—</span>;
    const p = TABLES[table]?.[v];
    const k = prefix + v;
    const s = t(k) !== k ? t(k) : p ? p[i] : v.replace(/_/g, " ");
    return <span className="stored" title={v}>{s}</span>;
  };
  const actor = (id: string | null) => {
    if (!id) return <span className="note">—</span>;
    const u = users.find((x) => x.user_id === id);
    const k = "au_actor_" + id;
    const s = u ? u.title : t(k) !== k ? t(k) : id;
    return s === id ? <span>{id}</span> : <span className="stored" title={id}>{s}</span>;
  };
  const d = log.data;
  const pages = d ? Math.max(1, Math.ceil(d.total_visible / PAGE)) : 1;
  return (
    <Frame group="grp_trust" title={title} sentence={t("s_audit")} line="" scope={L.scope} onScope={() => undefined} noScope needsLists={false} howTo={[t("au_how_scope"), t("au_how_verify")]}
      filters={<>
        <span className="lbl-inline" id="au-ev-l">{t("a_event")}</span>
        {EVENTS.map(([k, lab]) => <Chip key={lab} on={ev === k} label={t(lab)} onClick={() => L.set({ ev: k, p: null })} />)}
        <label className="lbl-inline" htmlFor="f-object">{t("a_object")}</label>
        <select id="f-object" className="select" value={ot || ""} onChange={(e) => L.set({ ot: e.target.value || null, p: null })}>
          <option value="">{t("ev_all")}</option>
          {OBJECTS.map((o) => <option key={o} value={o}>{t("au_obj_" + o) !== "au_obj_" + o ? t("au_obj_" + o) : TABLES.OBJECT_TEXT[o]?.[i] || o}</option>)}
        </select>
        <button type="button" className="btn primary" id="btn-verify" onClick={verify} disabled={chain === "busy"}>{t("verify")}</button>
      </>}>
      <div className="infonote" id="au-note">{t("audit_note")}</div>
      {recent.data && recent.data.rows.length > 0 && (() => {
        const rs = recent.data.rows;
        const byEv = new Map<string, number>(); const byObj = new Map<string, number>(); const byDay = new Map<string, number>();
        for (const r of rs) { byEv.set(r.event_type, (byEv.get(r.event_type) || 0) + 1); byObj.set(r.object_type, (byObj.get(r.object_type) || 0) + 1); const dd = (r.ts || "").slice(0, 10); if (dd) byDay.set(dd, (byDay.get(dd) || 0) + 1); }
        let acc = 0;
        const evs = [...byEv.entries()].sort((a, b) => b[1] - a[1]);
        const ring = evs.map(([k, n]) => { const a = acc; acc += (360 * n) / rs.length; return `var(--${EV_HUE[k] || "c7"}) ${a}deg ${acc}deg`; }).join(", ");
        const days = [...byDay.entries()].sort((a, b) => a[0].localeCompare(b[0])).slice(-21);
        const dmax = Math.max(1, ...days.map((x) => x[1]));
        const objs = [...byObj.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8);
        return (
          <section className="card infog" aria-label={t("j_au_picture")}>
            <div className="ring" style={{ background: `conic-gradient(${ring})` }} role="img" aria-label={evs.map(([k, n]) => `${k} ${n}`).join(", ")}>
              <span className="mid"><b>{num(rs.length)}</b><span className="note">{t("j_au_latest")}</span></span>
            </div>
            <div className="legend2">
              <b>{t("a_event")}</b>
              {evs.map(([k, n]) => (
                <button key={k} type="button" className={EV_HUE[k] || "c7"} aria-pressed={ev === k} disabled={!EVENTS.some(([e]) => e === k)} onClick={() => L.set({ ev: ev === k ? null : k, p: null })}><i aria-hidden="true" />{word("", "au_ev_", k)}<b>{num(n)}</b></button>
              ))}
            </div>
            <div className="legend2">
              <b>{t("a_object")}</b>
              {objs.map(([k, n]) => (
                <button key={k} type="button" className={OBJ_HUE[k] || "c7"} aria-pressed={ot === k} disabled={!OBJECTS.includes(k)} onClick={() => L.set({ ot: ot === k ? null : k, p: null })}><i aria-hidden="true" />{word("OBJECT_TEXT", "au_obj_", k)}<b>{num(n)}</b></button>
              ))}
            </div>
            <div className="stack c1" style={{ flex: "1 1 260px", gap: 6 }}>
              <b>{t("j_au_by_day")}</b>
              <div className="daybars" role="img" aria-label={days.map(([dd, n]) => `${dd}: ${n}`).join(", ")}>
                {days.map(([dd, n]) => <span key={dd} title={`${date(lang, dd)}: ${num(n)}`} style={{ height: `${Math.max(4, (100 * n) / dmax)}%` }} />)}
              </div>
              <span className="note">{days.length ? `${date(lang, days[0][0])} – ${date(lang, days[days.length - 1][0])}` : ""}</span>
            </div>
          </section>
        );
      })()}
      {chain === "busy" && <p className="note" role="status">{t("loading")}</p>}
      {chain === "failed" && <div className="alert" role="alert">{t("load_failed")}</div>}
      {chain && typeof chain === "object" && (
        <div className={"chainline big" + (chain.ok ? "" : " bad")} id="chain-line" role="status">
          {chain.ok ? `✓ ${t("verify_ok", { n: num(chain.rows_checked) })} · ${(chain.head_hash || "").slice(0, 16)}…` : `✕ ${t("verify_bad", { n: num(chain.first_bad_seq || 0) })}${chain.reason ? " — " + chain.reason : ""}`}
        </div>
      )}
      {!d ? <Loading r={log} /> : (
        <>
          <div className="listbar">
            <b className="rowcount" id="au-count" aria-live="polite">{t("audit_n", { n: num(d.total_visible) })}{d.total_visible > PAGE ? " · " + t("rows_showing", { a: num((page - 1) * PAGE + 1), b: num((page - 1) * PAGE + d.rows.length), n: num(d.total_visible) }) : ""}</b>
            <Pager page={Math.min(page, pages)} pages={pages} onPage={(p) => L.set({ p: p > 1 ? String(p) : null })} />
          </div>
          {d.rows.length === 0 ? <p className="note rows-none">{t("rows_none")}</p> : (
            <div className="tablewrap" tabIndex={0} role="region" aria-label={title}>
              <table className="t" aria-label={title} id="au-table">
                <thead><tr>
                  <th className="num">{t("a_seq")}</th><th>{t("a_time")}</th><th>{t("a_actor")}</th><th>{t("a_role")}</th><th>{t("a_event")}</th><th>{t("a_object")}</th><th>{t("a_action")}</th><th>{t("a_detail")}</th>
                </tr></thead>
                <tbody>
                  {d.rows.map((r) => (
                    <tr key={r.seq} data-seq={r.seq}>
                      <td className="num">{num(r.seq)}</td><td className="nowrap" title={r.ts || ""}>{when(lang, r.ts)}</td><td>{actor(r.actor_id)}</td>
                      <td>{r.role ? <span className="stored" title={r.role}>{roleLabel(lang, r.role)}</span> : <span className="note">—</span>}</td>
                      <td><span className={"evchip " + (EV_HUE[r.event_type] || "c7")}>{word("", "au_ev_", r.event_type)}</span></td><td><span className={"evchip " + (OBJ_HUE[r.object_type] || "c7")}>{word("OBJECT_TEXT", "au_obj_", r.object_type)}</span></td><td>{word("ACTION_TEXT", "au_act_", r.action)}</td><td>{detail(r)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </Frame>
  );
}
