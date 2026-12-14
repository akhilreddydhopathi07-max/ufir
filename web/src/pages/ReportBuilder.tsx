// Report builder: pick the sections, put them in order, rename them, add a note under any of them or write a whole new section,
// choose the layout and the language, see the report with live counts, then generate it as a Word file (one audit entry) or print
// it. Every count in the preview opens the screen behind it, where the cases can be checked and changed. A layout can be saved
// to a file and loaded again (and is remembered in this browser). Previewing writes nothing.
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, postJsonFile, type Generated, type Restricted } from "../api";
import { Icon } from "../Icon";
import { num } from "../i18n";
import { useApp } from "../state";
import { RestrictedBox, useRead } from "../ui";
import { Frame, Loading, useListState } from "./ListKit";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Sec = { key: string; id: string; title: string; note: string; text?: string };
type Data = { scope: string; scope_id: string; as_of: string | null; order: string[]; layouts: string[];
  sections: Record<string, { key: string; title: [string, string]; href: string; count: number; table: { columns: [string, string][]; rows: any[][] } | null; note: string }> };
const HUES: Record<string, string> = { kpis: "c1", by_month: "c1", by_offence: "c2", by_station: "c8", pending: "c5", no_accused: "c3", repeat: "c4", checks: "c7",
  hotspots: "c3", where_next: "c5", belts: "c2", spikes: "c6", digest: "c6", custom: "c7" };
const SAVE = "ufir.report.layout";
let uid = 0;
const newId = () => "s" + Date.now().toString(36) + (uid++);

export default function ReportBuilder() {
  const { t, session } = useApp();
  const nav = useNavigate();
  const title = t("j_rb_title");
  const L = useListState(title);
  const sc = L.scope;
  const d = useRead<Data>("/reports/builder", sc);
  const saved = useMemo(() => { try { return JSON.parse(window.localStorage.getItem(SAVE) || "null"); } catch { return null; } }, []);
  const [secs, setSecs] = useState<Sec[] | null>(saved?.sections || null);
  const [layout, setLayout] = useState<string>(saved?.layout || "standard");
  const [rlang, setRlang] = useState<"en" | "te">(saved?.lang === "te" ? "te" : "en");
  const [rtitle, setRtitle] = useState<string>(saved?.title || t("j_rb_default_title"));
  const [sub, setSub] = useState<string>(saved?.subtitle || "");
  const [out, setOut] = useState<Generated | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<Restricted | string | null>(null);
  const [add, setAdd] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const i = rlang === "te" ? 1 : 0;

  // first visit: every available section in the default order
  useEffect(() => { if (d.data && !secs) setSecs(d.data.order.map((k) => ({ key: k, id: newId(), title: "", note: "" }))); }, [d.data, secs]);
  useEffect(() => {
    if (!secs) return;
    try { window.localStorage.setItem(SAVE, JSON.stringify({ sections: secs, layout, lang: rlang, title: rtitle, subtitle: sub })); } catch { /* not kept */ }
  }, [secs, layout, rlang, rtitle, sub]);
  useEffect(() => { setOut(null); }, [secs, layout, rlang, rtitle, sub, sc.station, sc.district]);

  const list = secs || [];
  const avail = d.data ? d.data.order.filter((k) => !list.some((s) => s.key === k)) : [];
  const move = (id: string, by: number) => setSecs((xs) => {
    const a = [...(xs || [])]; const j = a.findIndex((s) => s.id === id); const k = j + by;
    if (j < 0 || k < 0 || k >= a.length) return a; [a[j], a[k]] = [a[k], a[j]]; return a;
  });
  const patch = (id: string, p: Partial<Sec>) => setSecs((xs) => (xs || []).map((s) => (s.id === id ? { ...s, ...p } : s)));
  const remove = (id: string) => setSecs((xs) => (xs || []).filter((s) => s.id !== id));
  const addSection = (key: string) => { if (!key) return; setSecs((xs) => [...(xs || []), { key, id: newId(), title: key === "custom" ? t("j_rb_custom_default") : "", note: "", text: "" }]); setAdd(""); };
  const reset = () => { if (d.data) setSecs(d.data.order.map((k) => ({ key: k, id: newId(), title: "", note: "" }))); setLayout("standard"); setRtitle(t("j_rb_default_title")); setSub(""); };
  const secTitle = (s: Sec) => s.title || (s.key === "custom" ? t("j_rb_custom_default") : d.data?.sections[s.key]?.title[i] || s.key);
  const hrefWithScope = (href: string) => {
    const p = new URLSearchParams(href.split("?")[1] || "");
    if (sc.station) p.set("station", sc.station);
    if (sc.district) p.set("district", sc.district);
    return href.split("?")[0] + (p.toString() ? "?" + p.toString() : "");
  };
  const generate = async () => {
    setBusy(true); setErr(null); setOut(null);
    try {
      setOut(await postJsonFile("/reports/builder", session, { title: rtitle, subtitle: sub, layout, lang: rlang, station: sc.station, district: sc.district,
        sections: list.map((s) => (s.key === "custom" ? { key: "custom", title: secTitle(s), text: s.text || "" } : { key: s.key, title: s.title || undefined, note: s.note || undefined })) }));
    } catch (e) { setErr(e instanceof ApiError && e.restricted ? e.restricted : e instanceof ApiError && (e.body as any)?.detail ? String((e.body as any).detail) : "failed"); }
    setBusy(false);
  };
  const saveFile = () => {
    const blob = new Blob([JSON.stringify({ kind: "ufir-report-layout", version: 1, title: rtitle, subtitle: sub, layout, lang: rlang, sections: list }, null, 1)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "ufir_report_layout.json"; a.click();
  };
  const loadFile = async (f: File | undefined) => {
    if (!f) return;
    try {
      const j = JSON.parse(await f.text());
      if (j.kind !== "ufir-report-layout" || !Array.isArray(j.sections)) throw new Error("bad");
      setSecs(j.sections.filter((s: any) => s && typeof s.key === "string").map((s: any) => ({ key: s.key, id: newId(), title: String(s.title || ""), note: String(s.note || ""), text: String(s.text || "") })));
      if (j.layout) setLayout(String(j.layout)); if (j.lang === "te" || j.lang === "en") setRlang(j.lang); if (j.title) setRtitle(String(j.title)); setSub(String(j.subtitle || ""));
      setErr(null);
    } catch { setErr(t("j_rb_bad_file")); }
  };

  return (
    <Frame group="grp_reports" title={title} sentence={t("j_rb_sentence")} line={t("j_rb_line")} scope={sc} onScope={(dd, s) => L.set({ district: dd, station: s })} needsLists={false}
      howTo={[t("j_rb_how1"), t("j_rb_how2"), t("j_rb_how3")]}>
      {d.restricted ? <RestrictedBox r={d.restricted} /> : !d.data ? <Loading r={d} /> : (
        <div className="builder">
          <section className="card pad stack noprint" aria-label={t("j_rb_design")}>
            <div className="h3" style={{ marginBottom: 0 }}>{t("j_rb_design")}</div>
            <label className="lbl">{t("j_rb_report_title")}<input className="input" value={rtitle} onChange={(e) => setRtitle(e.target.value)} /></label>
            <label className="lbl">{t("j_rb_subtitle")}<input className="input" value={sub} onChange={(e) => setSub(e.target.value)} placeholder={t("j_rb_subtitle_ph")} /></label>
            <div className="filters" style={{ marginBottom: 0 }}>
              <label className="lbl">{t("j_rb_layout")}
                <select className="select" value={layout} onChange={(e) => setLayout(e.target.value)}>
                  {d.data.layouts.map((x) => <option key={x} value={x}>{t("j_rb_layout_" + x)}</option>)}
                </select>
              </label>
              <label className="lbl">{t("mr_lang")}
                <select className="select" value={rlang} onChange={(e) => setRlang(e.target.value === "te" ? "te" : "en")}><option value="en">English</option><option value="te">తెలుగు</option></select>
              </label>
            </div>
            <div className="h3" style={{ margin: "8px 0 0" }}>{t("j_rb_sections", { n: list.length })}</div>
            <div>
              {list.map((s, j) => (
                <div key={s.id} className={"secrow " + (HUES[s.key] || "c1")}>
                  <span className="ktag">{j + 1}</span>
                  <input className="input" aria-label={t("j_rb_rename")} value={s.title} placeholder={secTitle(s)} onChange={(e) => patch(s.id, { title: e.target.value })} />
                  <span className="mv">
                    <button type="button" onClick={() => move(s.id, -1)} disabled={j === 0} aria-label={t("j_rb_up")} title={t("j_rb_up")}>↑</button>
                    <button type="button" onClick={() => move(s.id, 1)} disabled={j === list.length - 1} aria-label={t("j_rb_down")} title={t("j_rb_down")}>↓</button>
                    <button type="button" onClick={() => remove(s.id)} aria-label={t("j_rb_remove")} title={t("j_rb_remove")}>✕</button>
                  </span>
                  {s.key === "custom"
                    ? <textarea className="input full" aria-label={t("j_rb_text")} placeholder={t("j_rb_text_ph")} value={s.text || ""} onChange={(e) => patch(s.id, { text: e.target.value })} />
                    : <input className="input full" aria-label={t("j_rb_note")} placeholder={t("j_rb_note_ph")} value={s.note} onChange={(e) => patch(s.id, { note: e.target.value })} />}
                </div>
              ))}
            </div>
            <div className="filters" style={{ marginBottom: 0 }}>
              <label className="sr" htmlFor="rb-add">{t("j_rb_add")}</label>
              <select id="rb-add" className="select" value={add} onChange={(e) => addSection(e.target.value)}>
                <option value="">{t("j_rb_add")}{avail.length ? ` (${avail.length})` : ""}</option>
                {avail.map((k) => <option key={k} value={k}>{d.data!.sections[k].title[i]}</option>)}
                <option value="custom">✎ {t("j_rb_add_custom")}</option>
              </select>
              <button type="button" className="btn" onClick={reset}>{t("j_rb_reset")}</button>
            </div>
            <div className="filters" style={{ marginBottom: 0 }}>
              <button type="button" className="btn" onClick={saveFile}><Icon name="arrow" size={18} /> {t("j_rb_save")}</button>
              <button type="button" className="btn" onClick={() => file.current?.click()}>{t("j_rb_load")}</button>
              <input ref={file} type="file" accept="application/json,.json" hidden onChange={(e) => { loadFile(e.target.files?.[0]); e.target.value = ""; }} />
            </div>
            <div className="rowbtns">
              <button type="button" className="btn primary big" id="rb-generate" disabled={busy || !list.length} onClick={generate}>{busy ? t("working") : t("j_rb_generate")}</button>
            </div>
            <div className="rowbtns">
              {out && <a className="btn" href={out.url} download={out.filename} title={out.filename}><Icon name="arrow" size={18} /> {t("download")} (.docx)</a>}
              <button type="button" className="btn" onClick={() => window.print()}>{t("j_rb_print")}</button>
            </div>
            {out && <div className="ok" role="status">{t("j_rb_done", { n: out.seq === null ? "—" : num(out.seq) })}</div>}
            {err && (typeof err === "string" ? <div className="alert" role="alert">{err === "failed" ? t("load_failed") : err}</div> : <RestrictedBox r={err} />)}
          </section>

          <article className={"preview-paper " + layout} aria-label={t("j_rb_preview")}>
            <p className="note noprint" style={{ marginBottom: 8 }}>{t("j_rb_preview_hint")}</p>
            <h1>{rtitle || t("j_rb_default_title")}</h1>
            {sub && <p>{sub}</p>}
            <span className="mk">{t("j_rb_mark")}</span>
            <p className="note">{t("j_rb_scope", { s: d.data.scope, d: d.data.as_of || "—" })}</p>
            {layout === "compact" && (
              <div className="tablewrap inner" style={{ marginTop: 12 }}>
                <table className="t compact"><thead><tr><th>{t("j_rb_section")}</th><th className="num">{t("sc_count")}</th></tr></thead>
                  <tbody>{list.filter((s) => s.key !== "custom" && d.data!.sections[s.key]).map((s) => <tr key={s.id}><td>{secTitle(s)}</td><td className="num">{num(d.data!.sections[s.key].count)}</td></tr>)}</tbody>
                </table>
              </div>
            )}
            {list.map((s) => {
              const x = s.key === "custom" ? null : d.data!.sections[s.key];
              if (s.key !== "custom" && !x) return null;
              return (
                <section key={s.id} className={"psec " + (HUES[s.key] || "c1")}>
                  <h2>{secTitle(s)}
                    {x && <button type="button" className="cnt" onClick={() => nav(hrefWithScope(x.href), { state: { from: "/reports/builder", fromLabel: title } })}
                      title={t("j_rb_count_open")} aria-label={`${num(x.count)} · ${t("j_rb_count_open")}`}>{num(x.count)} →</button>}
                  </h2>
                  {s.key === "custom" ? (s.text ? s.text.split("\n").map((p, k) => <p key={k}>{p}</p>) : <p className="note">{t("j_rb_text_empty")}</p>) : (
                    <>
                      {s.note && <p>{s.note}</p>}
                      {x!.note && <p className="note"><i>{x!.note}</i></p>}
                      {x!.table && x!.table.rows.length > 0 ? (
                        <div className="tablewrap inner small">
                          <table className="t compact">
                            <thead><tr>{x!.table.columns.map((c, k) => <th key={k}>{c[i]}</th>)}</tr></thead>
                            <tbody>{x!.table.rows.slice(0, 12).map((r, k) => <tr key={k}>{r.map((v, m) => <td key={m} className={typeof v === "number" ? "num" : ""}>{typeof v === "number" ? num(v) : String(v ?? "")}</td>)}</tr>)}</tbody>
                          </table>
                        </div>
                      ) : <p className="note">{t("rows_none")}</p>}
                      {x!.table && x!.table.rows.length > 12 && <p className="note">{t("j_rb_more_rows", { n: x!.table.rows.length - 12 })}</p>}
                    </>
                  )}
                </section>
              );
            })}
          </article>
        </div>
      )}
    </Frame>
  );
}
