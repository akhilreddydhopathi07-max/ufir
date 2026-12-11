// The parts every review-list and pattern page shares: the frame (head, filters, status, the visible line, "How to read this", the
// export panel), the tiles, one table, the detail panel, case references, the stored description with its highlights.
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, get, post, type Generated, type Restricted } from "../api";
import { Icon } from "../Icon";
import { date, num } from "../i18n";
import { PageHead } from "../Shell";
import { useApp } from "../state";
import { OffenceChip, Pager, RestrictedBox, ScopeFilters, useRead } from "../ui";

export type Ref = { case_id: string; station_code: string; station: string; district: string; cr_no: string; date: string; nature: string };

/** Filters and the selected row live in the address, so a case opened from here comes back to the same list, filters and selection. */
export function useListState(title: string) {
  const { session } = useApp();
  const [sp, setSp] = useSearchParams();
  const loc = useLocation();
  const nav = useNavigate();
  const role = session?.role;
  const district = role === "HQ" ? sp.get("district") : null;
  const station = role !== "SI" ? sp.get("station") : null;
  const here = loc.pathname + loc.search;
  const set = (patch: Record<string, string | null>, keepSel = false) => {
    const n = new URLSearchParams(sp);
    if (!keepSel) { n.delete("sel"); n.delete("sub"); }
    for (const [k, v] of Object.entries(patch)) { if (v) n.set(k, v); else n.delete(k); }
    setSp(n, { replace: true });
  };
  const openCase = (caseId: string, tab?: string) =>
    nav("/cases/" + encodeURIComponent(caseId) + (tab ? "?tab=" + tab : ""), { state: { from: here, fromLabel: title } });
  return { sp, get: (k: string) => sp.get(k), set, scope: { station, district }, role, here, openCase };
}

export const DIGEST_LISTS = ["digest_spikes", "digest_entered", "digest_repeat", "digest_pending"];
export const CHECK_LISTS = ["pending", "no_accused", "habitual", "quantity", "bottle_count", "substance", "shared_coordinates", "register_health", "charged_differently"];

export function Frame({ group, title, sentence, line, features, howTo, exportGroup, exportDefault, scope, onScope, filters, children, needsLists = true, noScope = false, noAsOf = false }: {
  group: "grp_review" | "grp_patterns" | "grp_reports" | "grp_case" | "grp_trust"; title: string; sentence: string; line: string; features?: string[]; howTo: ReactNode[];
  exportGroup?: "checks" | "patterns" | "digest"; exportDefault?: string; scope: { station: string | null; district: string | null };
  onScope: (d: string | null, s: string | null) => void; filters?: ReactNode; children: ReactNode; needsLists?: boolean; noScope?: boolean; noAsOf?: boolean;
}) {
  const { t, lang, status, store } = useApp();
  const head = <PageHead crumbs={[t("nav_home"), t(group), title]} title={title} sentence={sentence} />;
  if (store && store.kind !== "register") return <div className="fade">{head}<div className="alert">{t("v3_register_only")}</div></div>;
  if (!status) return <div className="fade">{head}<p className="note">{t("loading")}</p></div>;
  if (needsLists && !status.ok) return <div className="fade">{head}<div className="alert">{t(status.reason === "stale" ? "ck_stale" : "ck_missing")}</div></div>;
  if (features && !features.some((f) => status.features_on.includes(f))) return <div className="fade">{head}<div className="alert">{t("switched_off")}</div></div>;
  return (
    <div className="fade">
      {head}
      <div className="pageline">
        {line && <span className="review-line">{line}</span>}
        {status.as_of && !noAsOf && <span className="note">{t("ck_as_of", { d: date(lang, status.as_of) })}</span>}
      </div>
      {noScope ? (filters ? <div className="filters">{filters}</div> : null) : <ScopeFilters district={scope.district} station={scope.station} onChange={onScope}>{filters}</ScopeFilters>}
      {children}
      {howTo.filter(Boolean).length > 0 && (
        <details className="read">
          <summary>{t("how_to_read")}</summary>
          <ul>{howTo.filter(Boolean).map((h, i) => <li key={i}>{h}</li>)}</ul>
        </details>
      )}
      {exportGroup && <ExportPanel group={exportGroup} preset={exportDefault} scope={scope} />}
    </div>
  );
}

export type TileDef = { key: string; label: string; value: string; active?: boolean; onClick?: () => void };
export function Tiles({ tiles }: { tiles: TileDef[] }) {
  const { t } = useApp();
  if (!tiles.length) return null;
  return (
    <div className={"tiles auto" + (tiles.length === 5 || tiles.length === 6 ? " n" + tiles.length : "")}>
      {tiles.map((x) => x.onClick ? (
        <button key={x.key} type="button" className="card tile" aria-pressed={!!x.active} onClick={x.onClick} title={t("tile_filters")}>
          <span className="k">{x.label}</span><span className="v">{x.value}</span>
        </button>
      ) : (
        <div key={x.key} className="card tile static"><span className="k">{x.label}</span><span className="v">{x.value}</span></div>
      ))}
    </div>
  );
}

export function Chip({ on, label, onClick }: { on: boolean; label: string; onClick: () => void }) {
  return <button type="button" className="chip" aria-pressed={on} onClick={onClick}>{label}</button>;
}

export type Col<R> = { key: string; label: string; num?: boolean; nowrap?: boolean; render: (r: R) => ReactNode };

/** One table: sticky header, right-aligned numbers, a count line, pages of 50, a selectable row (Enter or Space selects too). */
/** Address parameters that narrow a list; the count line above a table is shown only when the table is paged or narrowed by one of them. */
const FILTER_KEYS = ["district", "station", "f", "band", "blk", "nz", "off", "pat", "ph", "types", "q", "only", "ev", "ot", "st"];
export function DataTable<R>({ rows, cols, rowKey, selected, onSelect, pageSize = 50, label, plain }: {
  rows: R[]; cols: Col<R>[]; rowKey: (r: R) => string; selected?: string | null; onSelect?: (r: R) => void; pageSize?: number; label?: string; plain?: boolean;
}) {
  const { t } = useApp();
  const [sp] = useSearchParams();
  const filtered = !plain && FILTER_KEYS.some((k) => sp.get(k));
  const at = selected ? rows.findIndex((r) => rowKey(r) === selected) : -1;
  const [page, setPage] = useState(at >= 0 ? Math.floor(at / pageSize) + 1 : 1);
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  useEffect(() => { if (page > pages) setPage(1); }, [pages, page]);
  const cur = Math.min(page, pages);
  const shown = rows.slice((cur - 1) * pageSize, cur * pageSize);
  if (!rows.length) return <p className="note rows-none">{t("rows_none")}</p>;
  return (
    <div>
      {(pages > 1 || filtered) && (
        <div className="listbar">
          <b className="rowcount" aria-live="polite">{t("rows_showing", { a: num((cur - 1) * pageSize + 1), b: num((cur - 1) * pageSize + shown.length), n: num(rows.length) })}</b>
          <Pager page={cur} pages={pages} onPage={setPage} />
        </div>
      )}
      <div className="tablewrap" tabIndex={0} role="region" aria-label={label || t("table")}>
        <table className="t" aria-label={label}>
          <thead><tr>{cols.map((c) => <th key={c.key} className={c.num ? "num" : ""}>{c.label}</th>)}</tr></thead>
          <tbody>
            {shown.map((r) => {
              const k = rowKey(r);
              return (
                <tr key={k} className={(onSelect ? "click" : "") + (selected === k ? " hot" : "")} aria-selected={onSelect ? selected === k : undefined}
                  tabIndex={onSelect ? 0 : undefined} onClick={onSelect ? () => onSelect(r) : undefined}
                  onKeyDown={onSelect ? (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(r); } } : undefined}>
                  {cols.map((c) => <td key={c.key} className={(c.num ? "num" : "") + (c.nowrap ? " nowrap" : "")}>{c.render(r)}</td>)}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** The columns every case list starts with: Cr. No. (case ID under it), date, station, offence type. */
export function useRefCols<R extends Ref>(withStation = true): Col<R>[] {
  const { t, lang } = useApp();
  return [
    { key: "cr", label: `${t("c_crno")} · ${t("c_offence")}`, render: (r) => <><span className="crno">{r.cr_no}</span><span className="under">{r.case_id}</span><OffenceChip o={r.nature} /></> },
    { key: "date", label: t("c_date"), nowrap: true, render: (r) => date(lang, r.date) },
    ...(withStation ? [{ key: "st", label: t("c_station"), render: (r: R) => r.station }] : []),
  ];
}

export function Split({ table, detail }: { table: ReactNode; detail: ReactNode }) {
  return <div className="split"><div className="split-main">{table}</div><aside className="card detail" aria-live="polite">{detail}</aside></div>;
}

export function DetailEmpty() {
  const { t } = useApp();
  return <p className="note">{t("detail_empty")}</p>;
}

export function OpenCase({ caseId, onOpen }: { caseId: string; onOpen: () => void }) {
  const { t } = useApp();
  return <button type="button" className="btn primary" onClick={onOpen} aria-label={t("open_case_btn", { c: caseId })}><Icon name="folder" size={20} /> {t("open_case")}</button>;
}

/** Case references for a list of IDs (in pieces of 150); the service leaves out any case outside the caller's scope. */
export function useCaseRefs(ids: string[] | null): { refs: Ref[] | null; failed: boolean } {
  const { session } = useApp();
  const [out, setOut] = useState<{ refs: Ref[] | null; failed: boolean }>({ refs: null, failed: false });
  const key = (ids || []).join(",");
  useEffect(() => {
    setOut({ refs: null, failed: false });
    if (!ids || !session) return;
    let live = true;
    (async () => {
      const all: Ref[] = [];
      for (let i = 0; i < ids.length; i += 150) {
        const r = await get<{ cases: Ref[] }>("/case-refs", session, { ids: ids.slice(i, i + 150).join(",") });
        all.push(...r.cases);
      }
      all.sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
      if (live) setOut({ refs: all, failed: false });
    })().catch(() => live && setOut({ refs: null, failed: true }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, session?.user_id]);
  return out;
}

/** A short case list inside a detail panel: select a row to open that case (the back link returns here). */
export function CaseRefList({ ids, heading, onOpen }: { ids: string[]; heading: string; onOpen: (id: string) => void }) {
  const { t, lang } = useApp();
  const { refs, failed } = useCaseRefs(ids);
  return (
    <div className="stack" style={{ gap: 8 }}>
      <div className="h3" style={{ marginBottom: 0 }}>{heading}</div>
      {failed && <div className="alert">{t("load_failed")}</div>}
      {!refs && !failed && <p className="note">{t("loading")}</p>}
      {refs && (
        <>
          <span className="note">{t("open_case_hint")}</span>
          <div className="tablewrap inner small" tabIndex={0}>
            <table className="t">
              <thead><tr><th>{t("c_crno")} · {t("c_offence")}</th><th>{t("c_date")}</th></tr></thead>
              <tbody>
                {refs.map((r) => (
                  <tr key={r.case_id} className="click" tabIndex={0} onClick={() => onOpen(r.case_id)} onKeyDown={(e) => { if (e.key === "Enter") onOpen(r.case_id); }}>
                    <td><span className="crno">{r.cr_no}</span><span className="under">{r.station} · {r.case_id}</span><OffenceChip o={r.nature} /></td>
                    <td className="nowrap">{date(lang, r.date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {refs.length === 0 && <p className="note">{t("rows_none")}</p>}
        </>
      )}
    </div>
  );
}

/** The stored (masked) description of a flagged case, with the words that were read highlighted. Nothing is processed here. */
export function Description({ caseId, spans }: { caseId: string; spans: [number, number][] }) {
  const { t } = useApp();
  const d = useRead<{ text: string | null }>(`/cases/${encodeURIComponent(caseId)}/description`);
  if (d.restricted) return <RestrictedBox r={d.restricted} />;
  if (!d.data) return <p className="note">{d.failed ? t("load_failed") : t("loading")}</p>;
  const text = d.data.text;
  if (text === null) return null;
  const out: ReactNode[] = [];
  let pos = 0;
  for (const [a, b] of [...spans].sort((x, y) => x[0] - y[0])) {
    if (a < pos) continue;
    out.push(text.slice(pos, a), <mark key={a}>{text.slice(a, b)}</mark>);
    pos = b;
  }
  out.push(text.slice(pos));
  return (<><span className="note">{t("qt_desc")}</span><div className="doc">{out}</div></>);
}

/** The export panel: the lists v2 offers on this page, a format, "Prepare" (one audit entry), then the download. */
export function ExportPanel({ group, preset, scope }: { group: "checks" | "patterns" | "digest"; preset?: string; scope: { station: string | null; district: string | null } }) {
  const { t, lang, session } = useApp();
  const meta = useRead<{ enabled: boolean; lists: { name: string; label_key: string }[] }>("/export-lists");
  const lists = useMemo(() => (meta.data?.lists || []).filter((l) => (group === "checks" ? CHECK_LISTS.includes(l.name) : group === "digest" ? DIGEST_LISTS.includes(l.name)
    : !CHECK_LISTS.includes(l.name) && !DIGEST_LISTS.includes(l.name))), [meta.data, group]);
  const [name, setName] = useState<string>("");
  const [fmt, setFmt] = useState("xlsx");
  const [busy, setBusy] = useState(false);
  const [out, setOut] = useState<Generated | null>(null);
  const [err, setErr] = useState<Restricted | "failed" | null>(null);
  const chosen = name || (lists.some((l) => l.name === preset) ? (preset as string) : lists[0]?.name || "");
  useEffect(() => { setOut(null); setErr(null); }, [chosen, fmt, scope.station, scope.district, lang]);
  if (!meta.data || !meta.data.enabled || !lists.length) return null;
  const prepare = async () => {                            // the one logged action on these pages: one POST, one audit entry
    setBusy(true); setErr(null); setOut(null);
    try { setOut(await post(`/exports/${chosen}`, session, { format: fmt, station: scope.station, district: scope.district, lang })); }
    catch (e) { setErr(e instanceof ApiError && e.restricted ? e.restricted : "failed"); }
    setBusy(false);
  };
  return (
    <details className="card exportpanel">
      <summary><Icon name="arrow" size={18} /> {t("ex_head")}</summary>
      <p className="note">{t("ex_note")}</p>
      <div className="filters" style={{ marginBottom: 0 }}>
        <label className="lbl">{t("ex_list")}
          <select className="select" value={chosen} onChange={(e) => setName(e.target.value)}>
            {lists.map((l) => <option key={l.name} value={l.name}>{t(l.label_key)} ({l.name.replace(/_/g, " ")})</option>)}
          </select>
        </label>
        <label className="lbl">{t("ex_format")}
          <select className="select" value={fmt} onChange={(e) => setFmt(e.target.value)}>
            <option value="xlsx">Excel (.xlsx)</option><option value="csv">CSV</option>
          </select>
        </label>
        <button type="button" className="btn primary" id="btn-export" disabled={busy || !chosen} onClick={prepare}>{busy ? t("working") : t("ex_make")}</button>
        {out && <a className="btn" href={out.url} download={out.filename}>{t("ex_download", { f: out.filename })}</a>}
      </div>
      {out && <div className="ok" id="ex-line" role="status">{t("ex_done", { r: out.rows === null ? "—" : num(out.rows), n: out.seq === null ? "—" : num(out.seq) })}</div>}
      {err && (err === "failed" ? <div className="alert" role="alert">{t("load_failed")}</div> : <RestrictedBox r={err} />)}
    </details>
  );
}

/** A plain description list (label: value) for a detail panel. */
export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return <dl className="facts">{rows.map(([k, v], i) => <div key={i}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
}

export function Loading({ r }: { r: { data: unknown; restricted: Restricted | null; failed: boolean; off: boolean } }) {
  const { t } = useApp();
  if (r.restricted) return <RestrictedBox r={r.restricted} />;
  if (r.off) return <div className="alert">{t("switched_off")}</div>;
  if (r.failed) return <div className="alert" role="alert">{t("load_failed")}</div>;
  return <p className="note">{t("loading")}</p>;
}

export function CaseLink({ id, onOpen }: { id: string; onOpen: () => void }) {
  return <Link to={"/cases/" + encodeURIComponent(id)} onClick={(e) => { e.preventDefault(); onOpen(); }}>{id}</Link>;
}
