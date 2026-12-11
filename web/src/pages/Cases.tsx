import { useMemo } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import type { CaseRow } from "../api";
import { date, num } from "../i18n";
import { PageHead } from "../Shell";
import { useApp } from "../state";
import { OffenceChip, Pager, RestrictedBox, ScopeFilters, useRead } from "../ui";

const PAGE = 100;

/** The case list. One read of every case in scope (the same service call as v2's list); the filters and pages work on that list,
 *  with v2's rules: Cr. No. or case ID contains the text; year; district and station. The filters live in the address, so the back
 *  link from a case returns to the same list. */
export default function Cases() {
  const { t, lang, session, store } = useApp();
  const nav = useNavigate();
  const loc = useLocation();
  const [sp, setSp] = useSearchParams();
  const role = session?.role;
  const q = (sp.get("q") || "").trim();
  const year = sp.get("year") || "";
  const offence = sp.get("offence") || "";
  const district = role === "HQ" ? sp.get("district") : null;
  const station = role !== "SI" ? sp.get("station") : null;
  const page = Math.max(1, Number(sp.get("p")) || 1);
  const set = (patch: Record<string, string | null>) => {
    const n = new URLSearchParams(sp);
    n.delete("p");
    for (const [k, v] of Object.entries(patch)) { if (v) n.set(k, v); else n.delete(k); }
    setSp(n, { replace: true });
  };

  const reg = store?.kind === "register";
  const all = useRead<{ total: number; items: CaseRow[] }>(reg ? "/case-list" : null);
  const items = all.data?.items || [];
  const scoped = useMemo(() => items.filter((x) => (!station || x.station_code === station) && (!district || x.district === district)), [items, station, district]);
  const years = useMemo(() => Array.from(new Set(scoped.map((x) => (x.fir_date || "").slice(0, 4)).filter(Boolean))).sort().reverse(), [scoped]);
  const offences = useMemo(() => Array.from(new Set(scoped.map((x) => x.nature).filter(Boolean) as string[])).sort(), [scoped]);
  const rows = useMemo(() => {
    const ql = q.toLowerCase();
    return scoped.filter((x) => (!ql || x.cr_no.toLowerCase().includes(ql) || x.case_id.toLowerCase().includes(ql)) && (!year || (x.fir_date || "").startsWith(year)) && (!offence || x.nature === offence));
  }, [scoped, q, year, offence]);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  const cur = Math.min(page, pages);
  const shown = rows.slice((cur - 1) * PAGE, cur * PAGE);
  const here = loc.pathname + loc.search;
  const open = (id: string) => nav("/cases/" + encodeURIComponent(id), { state: { from: here } });

  const head = <PageHead crumbs={[t("nav_home"), t("nav_cases")]} title={t("cases_head")} sentence={t("cases_sentence")} />;
  if (store && !reg) return <div className="fade">{head}<div className="alert">{t("v3_register_only")}</div></div>;
  return (
    <div className="fade">
      {head}
      <ScopeFilters district={district} station={station} onChange={(d, s) => set({ district: d, station: s })}>
        <label className="sr" htmlFor="f-q">{t("find_case")}</label>
        <input id="f-q" className="input" type="search" value={sp.get("q") || ""} placeholder={t("find_case")} onChange={(e) => set({ q: e.target.value })} autoComplete="off" />
        <label className="sr" htmlFor="f-year">{t("year")}</label>
        <select id="f-year" className="select" value={year} onChange={(e) => set({ year: e.target.value })}>
          <option value="">{t("all_years")}</option>
          {years.map((y) => <option key={y} value={y}>{y}</option>)}
        </select>
        {offences.length > 0 && (
          <>
            <label className="sr" htmlFor="f-off">{t("offence_filter")}</label>
            <select id="f-off" className="select" value={offence} onChange={(e) => set({ offence: e.target.value })}>
              <option value="">{t("all_offences")}</option>
              {offences.map((o) => <option key={o} value={o}>{o}</option>)}
            </select>
          </>
        )}
        {(q || year || offence || district || station) && <button type="button" className="btn" onClick={() => setSp(new URLSearchParams(), { replace: true })}>{t("clear_filters")}</button>}
      </ScopeFilters>

      {all.restricted && <RestrictedBox r={all.restricted} />}
      {all.failed && <div className="alert" role="alert">{t("load_failed")}</div>}
      {!all.data && !all.restricted && !all.failed && <p className="note">{t("loading")}</p>}
      {all.data && (
        <>
          <div className="listbar">
            <b id="case-count" aria-live="polite">
              {rows.length ? t("showing", { a: num((cur - 1) * PAGE + 1), b: num((cur - 1) * PAGE + shown.length), n: num(rows.length) }) : t("showing_none")}
            </b>
            <Pager page={cur} pages={pages} onPage={(p) => { const n = new URLSearchParams(sp); n.set("p", String(p)); setSp(n); window.scrollTo(0, 0); }} />
          </div>
          {rows.length > 0 && (
            <div className="tablewrap" tabIndex={0}>
              <table className="t" aria-describedby="case-count">
                <thead>
                  <tr><th>{t("c_crno")}</th><th>{t("c_date")}</th><th>{t("c_station")}</th><th>{t("c_offence")}</th><th className="num">{t("c_accused")}</th><th>{t("c_vehicle_seized")}</th></tr>
                </thead>
                <tbody>
                  {shown.map((x) => (
                    <tr key={x.case_id} className="click" onClick={() => open(x.case_id)}>
                      <td>
                        <Link className="crno" to={"/cases/" + encodeURIComponent(x.case_id)} state={{ from: here }} onClick={(e) => e.stopPropagation()}>{x.cr_no}</Link>
                        <span className="under">{x.case_id}</span>
                      </td>
                      <td style={{ whiteSpace: "nowrap" }}>{date(lang, x.fir_date)}</td>
                      <td>{x.station}</td>
                      <td><OffenceChip o={x.nature} /></td>
                      <td className="num">{x.n_accused === null || x.n_accused === undefined ? "" : num(x.n_accused)}</td>
                      <td>{x.vehicle ? t("yes") : ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {pages > 1 && <div className="listbar" style={{ marginTop: 12 }}><span /><Pager page={cur} pages={pages} onPage={(p) => { const n = new URLSearchParams(sp); n.set("p", String(p)); setSp(n); window.scrollTo(0, 0); }} /></div>}
        </>
      )}
    </div>
  );
}
