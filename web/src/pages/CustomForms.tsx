// Custom Department forms (jury round): a station designs its own form once - or uploads its own Word form with {{placeholders}} -
// and u-FIR pre-fills it for any case in scope from the same First Information Report fields the Department forms tab uses.
// The officer checks and edits every value before generating. Saving, uploading and generating write one audit entry each.
import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ApiError, postFile, postJson, postJsonFile, sendJson, type Generated } from "../api";
import { Icon } from "../Icon";
import { num } from "../i18n";
import { useApp } from "../state";
import { RestrictedBox, useRead } from "../ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Field = { id?: string; label: string; source: string; default?: string };
type Tpl = { id: string; name: string; description: string; stations: string[]; fields: Field[]; created_by: string; has_docx: boolean; can_edit: boolean };
type Catalog = { fields: { key: string; label: string }[] };
type PField = { id: string; label: string; source_key: string; value: string | null; source: string | null; status: string };
const COMMON = ["1.fir_no", "1.date", "1.ps", "1.district", "2.acts_sections", "5.place", "6.unit", "7.accused[1].name"];
const errText = (e: unknown) => (e instanceof ApiError ? String((e.body as any)?.detail || (e.restricted ? e.restricted.message : "")) : "") || "failed";

export default function CustomForms() {
  const { t, session, stations, lang } = useApp();
  const [sp, setSp] = useSearchParams();
  const [rev, setRev] = useState(0);
  const list = useRead<{ templates: Tpl[] }>("/forms/custom", { r: rev });
  const cat = useRead<Catalog>("/forms/custom/catalog");
  const cases = useRead<{ items: { case_id: string; cr_no: string; station: string }[] }>("/case-list");
  const [edit, setEdit] = useState<Tpl | "new" | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const fillId = sp.get("tpl");
  const fill = list.data?.templates.find((x) => x.id === fillId) || null;
  const setFill = (id: string | null) => { const n = new URLSearchParams(sp); if (id) n.set("tpl", id); else n.delete("tpl"); setSp(n, { replace: true }); };
  const label = (k: string) => (k === "text" ? t("j_cf_src_text") : cat.data?.fields.find((f) => f.key === k)?.label || k);
  const stName = (c: string) => stations.find((s) => s.code === c)?.station || c;

  const upload = async (f: File | undefined) => {
    if (!f) return;
    setErr(null); setMsg(null);
    try {
      const r = await postFile<{ template: Tpl; matched: number; audit_seq: number }>("/forms/custom/upload", session, f);
      setMsg(t("j_cf_uploaded", { f: r.template.name, n: r.template.fields.length, m: r.matched, s: num(r.audit_seq) }));
      setRev((x) => x + 1); setFill(r.template.id);
    } catch (e) { setErr(errText(e)); }
  };
  const archive = async (x: Tpl) => {
    if (!window.confirm(t("j_cf_remove_q", { f: x.name }))) return;
    try { await sendJson("DELETE", "/forms/custom/" + encodeURIComponent(x.id), session); setRev((r) => r + 1); if (fillId === x.id) setFill(null); } catch (e) { setErr(errText(e)); }
  };
  return (
    <div className="stack" style={{ gap: 16 }}>
      <div className="infonote">{t("j_cf_intro")}</div>
      <div className="rowbtns">
        <button type="button" className="btn primary" onClick={() => { setEdit("new"); setFill(null); }}><Icon name="doc" size={20} /> {t("j_cf_make")}</button>
        <button type="button" className="btn" onClick={() => file.current?.click()}>⬆ {t("j_cf_upload")}</button>
        <input ref={file} type="file" accept=".docx" hidden onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
      </div>
      <details className="read">
        <summary>{t("j_cf_placeholders_head")}</summary>
        <p className="note">{t("j_cf_placeholders")}</p>
        <code style={{ whiteSpace: "normal" }}>{"{{fir_no}} {{date}} {{station}} {{district}} {{sections}} {{place}} {{detected_by}} {{accused_name}} {{remarks}}"}</code>
      </details>
      {msg && <div className="ok" role="status">{msg}</div>}
      {err && <div className="alert" role="alert">{err === "failed" ? t("load_failed") : err}</div>}
      {edit && cat.data && <Builder key={edit === "new" ? "new" : edit.id} tpl={edit === "new" ? null : edit} catalog={cat.data} onDone={(saved) => { setEdit(null); setRev((x) => x + 1); if (saved) { setMsg(t("j_cf_saved", { f: saved.name })); } }} />}
      {!list.data ? <p className="note">{list.failed ? t("load_failed") : t("loading")}</p> : list.data.templates.length === 0 ? <p className="note">{t("j_cf_none")}</p> : (
        <div className="cflist">
          {list.data.templates.map((x) => (
            <article key={x.id} className="card cfcard" aria-labelledby={"cf-" + x.id}>
              <h3 id={"cf-" + x.id}>{x.name}</h3>
              {x.description && <span className="note">{x.description}</span>}
              <span>{t("j_cf_fields", { n: x.fields.length, m: x.fields.filter((f) => f.source !== "text").length })}</span>
              <span className="note">{x.stations.length ? x.stations.map(stName).join(", ") : t("j_cf_all_stations")}{x.has_docx ? " · " + t("j_cf_has_docx") : " · " + t("j_cf_table_layout")}</span>
              <div className="rowbtns">
                <button type="button" className="btn primary" onClick={() => { setFill(x.id); setEdit(null); }}>{t("j_cf_fill")}</button>
                {x.can_edit && <button type="button" className="btn" onClick={() => { setEdit(x); setFill(null); }}>{t("j_cf_edit")}</button>}
                {x.can_edit && <button type="button" className="btn" onClick={() => archive(x)}>{t("j_cf_remove")}</button>}
              </div>
            </article>
          ))}
        </div>
      )}
      {fill && <Fill tpl={fill} cases={cases.data?.items || []} label={label} lang={lang} onClose={() => setFill(null)} />}
    </div>
  );
}

function Builder({ tpl, catalog, onDone }: { tpl: Tpl | null; catalog: Catalog; onDone: (saved: Tpl | null) => void }) {
  const { t, session, stations } = useApp();
  const [name, setName] = useState(tpl?.name || "");
  const [desc, setDesc] = useState(tpl?.description || "");
  const [st, setSt] = useState<string[]>(tpl?.stations || (session?.role === "HQ" ? [] : stations.map((s) => s.code)));
  const short = (k: string) => (catalog.fields.find((c) => c.key === k)?.label || k).replace(/^[0-9a-z().\s]+\.\s*/i, "");
  const [fields, setFields] = useState<Field[]>(tpl?.fields.map((f) => ({ ...f })) || [{ label: short("1.fir_no"), source: "1.fir_no" }]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const patch = (j: number, p: Partial<Field>) => setFields((xs) => xs.map((f, k) => (k === j ? { ...f, ...p } : f)));
  const addCommon = () => setFields((xs) => [...xs, ...COMMON.filter((k) => !xs.some((f) => f.source === k) && catalog.fields.some((c) => c.key === k))
    .map((k) => ({ label: short(k), source: k }))]);
  const save = async () => {
    setBusy(true); setErr(null);
    const body = { name, description: desc, stations: st, fields: fields.map((f) => ({ id: f.id, label: f.label || catalog.fields.find((c) => c.key === f.source)?.label || "Field", source: f.source, default: f.default })) };
    try {
      const r = tpl ? await sendJson<{ template: Tpl }>("PUT", "/forms/custom/" + encodeURIComponent(tpl.id), session, body)
        : await postJson<{ template: Tpl }>("/forms/custom", session, body);
      onDone(r.template);
    } catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  return (
    <section className="card pad stack c7" aria-label={t(tpl ? "j_cf_edit" : "j_cf_make")} style={{ borderTop: "5px solid var(--c7)" }}>
      <div className="h3" style={{ marginBottom: 0 }}>{tpl ? t("j_cf_editing", { f: tpl.name }) : t("j_cf_make")}</div>
      <label className="lbl">{t("j_cf_name")}<input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder={t("j_cf_name_ph")} /></label>
      <label className="lbl">{t("j_cf_desc")}<input className="input" value={desc} onChange={(e) => setDesc(e.target.value)} /></label>
      <div className="stack" style={{ gap: 6 }}>
        <span className="lbl">{t("j_cf_for_stations")}</span>
        <div className="filters" style={{ marginBottom: 0 }}>
          {session?.role === "HQ" && <button type="button" className="chip" aria-pressed={st.length === 0} onClick={() => setSt([])}>{t("j_cf_all_stations")}</button>}
          {stations.map((s) => <button key={s.code} type="button" className="chip" aria-pressed={st.includes(s.code)}
            onClick={() => setSt((x) => (x.includes(s.code) ? x.filter((c) => c !== s.code) : [...x, s.code]))}>{s.station}</button>)}
        </div>
      </div>
      <div className="stack" style={{ gap: 8 }}>
        <span className="lbl">{t("j_cf_fields_head")}</span>
        {fields.map((f, j) => (
          <div key={j} className="fieldrow">
            <input className="input" aria-label={t("j_cf_field_label")} placeholder={t("j_cf_field_label")} value={f.label} onChange={(e) => patch(j, { label: e.target.value })} />
            <select className="select" aria-label={t("j_cf_field_source")} value={f.source} onChange={(e) => patch(j, { source: e.target.value })}>
              <option value="text">✎ {t("j_cf_src_text")}</option>
              {catalog.fields.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
            </select>
            <button type="button" className="btn" onClick={() => setFields((xs) => xs.filter((_, k) => k !== j))} aria-label={t("j_rb_remove")}>✕</button>
          </div>
        ))}
        <div className="rowbtns">
          <button type="button" className="btn" onClick={() => setFields((xs) => [...xs, { label: "", source: "text" }])}>+ {t("j_cf_add_field")}</button>
          <button type="button" className="btn" onClick={addCommon}>+ {t("j_cf_add_common")}</button>
        </div>
      </div>
      {err && <div className="alert" role="alert">{err === "failed" ? t("load_failed") : err}</div>}
      <div className="rowbtns">
        <button type="button" className="btn primary" disabled={busy || !name.trim() || !fields.length} onClick={save}>{busy ? t("working") : t("j_cf_save")}</button>
        <button type="button" className="btn" onClick={() => onDone(null)}>{t("close")}</button>
      </div>
    </section>
  );
}

function Fill({ tpl, cases, label, onClose }: { tpl: Tpl; cases: { case_id: string; cr_no: string; station: string }[]; label: (k: string) => string; lang: string; onClose: () => void }) {
  const { t, session } = useApp();
  const [caseId, setCaseId] = useState("");
  const [q, setQ] = useState("");
  const [vals, setVals] = useState<Record<string, string>>({});
  const [out, setOut] = useState<Generated | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const matches = useMemo(() => { const s = q.trim().toLowerCase(); return (s ? cases.filter((c) => c.case_id.toLowerCase().includes(s) || c.cr_no.toLowerCase().includes(s)) : cases).slice(0, 8); }, [q, cases]);
  const pv = useRead<{ fields: PField[]; counts: { fields: number; filled: number; blank: number } }>(caseId ? `/forms/custom/${encodeURIComponent(tpl.id)}/preview` : null, { case_id: caseId });
  useEffect(() => { setVals({}); setOut(null); }, [caseId, tpl.id]);
  const generate = async () => {
    setBusy(true); setErr(null);
    const edited: Record<string, string> = {};
    for (const f of pv.data?.fields || []) if (vals[f.id] !== undefined && vals[f.id] !== (f.value || "")) edited[f.id] = vals[f.id];
    try { setOut(await postJsonFile(`/forms/custom/${encodeURIComponent(tpl.id)}/generate`, session, { values: edited }, { case_id: caseId })); }
    catch (e) { setErr(errText(e)); }
    setBusy(false);
  };
  return (
    <section className="card pad stack" style={{ borderTop: "5px solid var(--c2)" }} aria-label={t("j_cf_fill_head", { f: tpl.name })}>
      <div className="h3" style={{ marginBottom: 0 }}>{t("j_cf_fill_head", { f: tpl.name })}</div>
      <div className="filters" style={{ marginBottom: 0 }}>
        <label className="sr" htmlFor="cf-case">{t("find_case")}</label>
        <input id="cf-case" className="input" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("j_cf_case_ph")} autoComplete="off" />
        {matches.map((c) => <button key={c.case_id} type="button" className="chip" aria-pressed={caseId === c.case_id} onClick={() => setCaseId(c.case_id)}>{c.cr_no} · {c.station}</button>)}
      </div>
      {caseId && (pv.restricted ? <RestrictedBox r={pv.restricted} /> : !pv.data ? <p className="note">{pv.failed ? t("load_failed") : t("loading")}</p> : (
        <>
          <div className="fill" aria-hidden="true"><i style={{ width: `${(100 * pv.data.counts.filled) / Math.max(1, pv.data.counts.fields)}%` }} /></div>
          <span className="note">{t("prefilled", { a: pv.data.counts.filled, n: pv.data.counts.fields })} · {caseId}</span>
          <div className="tablewrap inner" tabIndex={0}>
            <table className="t">
              <thead><tr><th>{t("j_cf_field_label")}</th><th>{t("j_cf_value")}</th><th>{t("j_cf_source")}</th></tr></thead>
              <tbody>{pv.data.fields.map((f) => (
                <tr key={f.id}>
                  <td>{f.label}<span className="under">{label(f.source_key)}</span></td>
                  <td><input className="input" style={{ width: "100%" }} aria-label={f.label} value={vals[f.id] ?? f.value ?? ""} placeholder={t("j_cf_blank")} onChange={(e) => setVals((v) => ({ ...v, [f.id]: e.target.value }))} /></td>
                  <td className="note">{f.source || "—"}</td>
                </tr>))}
              </tbody>
            </table>
          </div>
          <div className="rowbtns">
            <button type="button" className="btn primary" disabled={busy} onClick={generate}>{busy ? t("working") : t("j_cf_generate")}</button>
            {out && <a className="btn" href={out.url} download={out.filename}><Icon name="arrow" size={18} /> {t("download")}</a>}
          </div>
          {out && <div className="ok" role="status">{t("j_cf_generated", { n: out.seq === null ? "—" : num(out.seq), l: t(out.layout === "station_template" ? "j_cf_has_docx" : "j_cf_table_layout") })}</div>}
        </>
      ))}
      {err && <div className="alert" role="alert">{err === "failed" ? t("load_failed") : err}</div>}
      <div><button type="button" className="btn" onClick={onClose}>{t("close")}</button></div>
    </section>
  );
}
