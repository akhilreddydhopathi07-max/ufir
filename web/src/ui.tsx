// Parts shared by every page: a scoped read, the restricted box, offence chips, the role filters, a dialog and a pager.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { ApiError, get, type Restricted } from "./api";
import { num } from "./i18n";
import { useApp } from "./state";

export type Loaded<T> = { data: T | null; restricted: Restricted | null; failed: boolean; off: boolean; notFound: boolean };
const EMPTY = { data: null, restricted: null, failed: false, off: false, notFound: false };

/** One scoped read. 403 with the stub -> restricted; 404 -> off / not found; 503 (lists not built) -> off; anything else -> failed. */
export function useRead<T>(path: string | null, params?: Record<string, string | number | null | undefined>): Loaded<T> {
  const { session } = useApp();
  const [s, setS] = useState<Loaded<T>>(EMPTY);
  const key = path + "|" + JSON.stringify(params || {}) + "|" + session?.user_id;
  useEffect(() => {
    setS(EMPTY);
    if (!path || !session) return;
    let live = true;
    const p: Record<string, string> = {};
    for (const [k, v] of Object.entries(params || {})) if (v !== null && v !== undefined && v !== "") p[k] = String(v);
    get<T>(path, session, p)
      .then((data) => live && setS({ ...EMPTY, data }))
      .catch((e) => {
        if (!live) return;
        const r = e instanceof ApiError ? e.restricted : null;
        const st = e instanceof ApiError ? e.status : 0;
        setS({ data: null, restricted: r, failed: !r && st !== 404 && st !== 503, off: st === 404 || st === 503, notFound: st === 404 });
      });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return s;
}

export function RestrictedBox({ r }: { r: Restricted }) {
  const { t, lang } = useApp();
  return <div className="restricted" role="alert">⛔ {t("restricted")} — {lang === "te" && r.message_te ? r.message_te : r.message}</div>;
}

// Shape and colour per offence type, as in v2 (src/ui/style.py OFFENCE): the shape and the words carry the meaning, colour only repeats it.
const OFFENCE: Record<string, [string, string]> = {
  "Illicitly Distilled - Liquor": ["#B42318", "●"], "Fermented Jaggery Wash": ["#B54708", "■"], "Duty Paid - Liquor": ["#175CD3", "◆"], "Duty Paid - Beer": ["#175CD3", "◆"],
  "Public Consumption": ["#475467", "▲"], "Non-Duty Paid - Liquor": ["#6941C6", "▼"], "Non-Duty Paid - Beer": ["#6941C6", "▼"], "Dry Ganja": ["#067647", "✚"],
  "Narcotics Drugs & Psychotropic Substances": ["#067647", "✚"],
};
export function offenceMark(o: string): [string, string] { return OFFENCE[o] || ["#475467", "◼"]; }
export function OffenceChip({ o }: { o: string | null | undefined }) {
  if (!o) return <span className="note">—</span>;
  const [c, sym] = offenceMark(o);
  return <span className="ochip" title={o}><span className="sym" style={{ background: c }} aria-hidden="true">{sym}</span><span>{o}</span></span>;
}

/** Percentages as v2 prints them (Python's "{:.0f}": an exact half goes to the even number). */
export const pct = (share: number) => num(100 * share) + "%";

/** District chips and a station select for HQ, a station select for a district officer, nothing for an SI. */
export function ScopeFilters({ district, station, onChange, children }: { district: string | null; station: string | null; onChange: (d: string | null, s: string | null) => void; children?: ReactNode }) {
  const { t, session, stations } = useApp();
  const role = session?.role;
  const districts = Array.from(new Set(stations.map((s) => s.district).filter(Boolean) as string[])).sort();
  const choices = stations.filter((s) => !district || s.district === district);
  const scoped = role !== "SI" && stations.length > 0;
  if (!scoped && !children) return null;
  return (
    <div className="filters" role="group" aria-label={t("scope")}>
      {scoped && role === "HQ" && (
        <>
          <button type="button" className="chip" aria-pressed={!district} onClick={() => onChange(null, null)}>{t("f_all_districts")}</button>
          {districts.map((d) => <button key={d} type="button" className="chip" aria-pressed={district === d} onClick={() => onChange(d, null)}>{d}</button>)}
        </>
      )}
      {scoped && (
        <>
          <label className="sr" htmlFor="f-station">{t("station")}</label>
          <select id="f-station" className="select" value={station || ""} onChange={(e) => onChange(district, e.target.value || null)}>
            <option value="">{t("f_all_stations")}</option>
            {choices.map((s) => <option key={s.code} value={s.code}>{s.station}</option>)}
          </select>
        </>
      )}
      {children}
    </div>
  );
}

export function Dialog({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const { t } = useApp();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
  }, []);
  return (
    <dialog ref={ref} className={"dialog card" + (wide ? " wide" : "")} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }} aria-label={title}>
      <header><h2>{title}</h2><button type="button" className="btn" onClick={onClose}>{t("close")}</button></header>
      <div className="dialog-body">{children}</div>
    </dialog>
  );
}

export function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  const { t } = useApp();
  if (pages <= 1) return null;
  return (
    <div className="pager">
      <button type="button" className="btn" disabled={page <= 1} onClick={() => onPage(page - 1)}>‹ {t("prev")}</button>
      <span>{t("page_of", { a: num(page), b: num(pages) })}</span>
      <button type="button" className="btn" disabled={page >= pages} onClick={() => onPage(page + 1)}>{t("next")} ›</button>
    </div>
  );
}
