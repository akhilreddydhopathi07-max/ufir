// One measure, every way it can be cut: by month, offence type, station, year or district (HQ). Opened from a Home tile
// ("cases" opens cases by month, "litres seized" opens litres by offence type). Every bar opens the matching cases. Reads only.
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import type { Summary, SummaryRow } from "../api";
import { Icon } from "../Icon";
import { date, num } from "../i18n";
import { PageHead } from "../Shell";
import { useApp } from "../state";
import { OffenceChip, RestrictedBox, ScopeFilters, useRead } from "../ui";
import { DataTable } from "./ListKit";
import { FIRST_VIEW, HUE, LABEL, type Measure } from "./Home";

const MEASURES: Measure[] = ["cases", "litres", "kgs", "vehicles", "arrested"];
const BYS = ["month", "offence", "station", "year", "district"] as const;
type By = typeof BYS[number];

export default function Metric() {
  const { t, lang, session, store, stations } = useApp();
  const nav = useNavigate();
  const { measure: mp } = useParams();
  const [sp, setSp] = useSearchParams();
  const measure: Measure = (MEASURES as string[]).includes(mp || "") ? (mp as Measure) : "cases";
  const role = session?.role;
  const allowed = BYS.filter((b) => (b !== "district" || role === "HQ") && (b !== "station" || role !== "SI"));
  const by: By = (allowed as readonly string[]).includes(sp.get("by") || "") ? (sp.get("by") as By) : (allowed.includes(FIRST_VIEW[measure] as By) ? FIRST_VIEW[measure] as By : "month");
  const district = role === "HQ" ? sp.get("district") : null;
  const station = role !== "SI" ? sp.get("station") : null;
  const params = { station, district: role === "HQ" && !station ? district : null };
  const reg = store?.kind === "register";
  const d = useRead<Summary>(reg ? "/register/summary" : null, { group_by: by, ...params });
  const set = (patch: Record<string, string | null>) => {
    const n = new URLSearchParams(sp);
    for (const [k, v] of Object.entries(patch)) { if (v) n.set(k, v); else n.delete(k); }
    setSp(n, { replace: true });
  };
  const mLabel = t(LABEL[measure]);
  const title = t("j_metric_title", { m: mLabel, b: t("j_by_" + by) });
  const head = <PageHead crumbs={[t("nav_home"), mLabel]} title={title} sentence={t("j_metric_sentence")} />;
  if (store && !reg) return <div className="fade">{head}<div className="alert">{t("v3_register_only")}</div></div>;

  const rows: SummaryRow[] = [...(d.data?.rows || [])].sort((a, b) => (by === "month" || by === "year" ? a.key.localeCompare(b.key) : b[measure] - a[measure]));
  const max = Math.max(...rows.map((r) => r[measure]), 1);
  const total = rows.reduce((s, r) => s + r[measure], 0);
  const top = [...rows].sort((a, b) => b[measure] - a[measure])[0];
  const keyLabel = (k: string) => (by === "month" ? date(lang, k) : k);
  const casesFor = (r: SummaryRow) => {
    const q = new URLSearchParams();
    if (params.station) q.set("station", params.station);
    if (params.district) q.set("district", params.district);
    if (by === "month") q.set("month", r.key);
    else if (by === "year") q.set("year", r.key);
    else if (by === "offence") q.set("offence", r.key);
    else if (by === "district") q.set("district", r.key);
    else if (by === "station") { const c = stations.find((s) => s.station === r.key)?.code; if (c) q.set("station", c); }
    return "/cases?" + q.toString();
  };
  const here = "/metrics/" + measure + "?" + sp.toString();
  const open = (r: SummaryRow) => nav(casesFor(r), { state: { from: here, fromLabel: title } });
  const share = (v: number) => (total ? Math.round((100 * v) / total) : 0);
  return (
    <div className={"fade " + HUE[measure]}>
      {head}
      <div className="measure-switch" role="group" aria-label={t("j_measure")}>
        <span className="note">{t("j_measure")}:</span>
        <div className="seg">
          {MEASURES.map((m) => <button key={m} type="button" aria-pressed={measure === m} onClick={() => nav("/metrics/" + m + "?" + new URLSearchParams({ ...Object.fromEntries(sp), by }).toString(), { replace: true })}>{t(LABEL[m])}</button>)}
        </div>
      </div>
      <div className="measure-switch" role="group" aria-label={t("j_cut_by")}>
        <span className="note">{t("j_cut_by")}:</span>
        <div className="seg">
          {allowed.map((b) => <button key={b} type="button" aria-pressed={by === b} onClick={() => set({ by: b })}>{t("j_by_" + b)}</button>)}
        </div>
      </div>
      <ScopeFilters district={district} station={station} onChange={(dd, s) => set({ district: dd, station: s })} />
      {d.restricted && <RestrictedBox r={d.restricted} />}
      {d.failed && <div className="alert" role="alert">{t("load_failed")}</div>}
      {!d.data && !d.restricted && !d.failed && <p className="note">{t("loading")}</p>}
      {d.data && (
        <>
          <div className="statline">
            <span className="stat"><span>{t("j_total")}</span><b>{num(total)}</b></span>
            <span className="stat"><span>{t("j_groups", { b: t("j_by_" + by) })}</span><b>{num(rows.length)}</b></span>
            {top && <span className="stat"><span>{t("j_highest")}</span><b>{keyLabel(top.key)} · {num(top[measure])} ({share(top[measure])}%)</b></span>}
          </div>
          <div className="grid-2">
            <section className="card panel">
              <h2>{title}</h2>
              <div className="sub">{t("j_bar_hint_cases")}</div>
              {rows.length === 0 ? <p className="note">{t("no_rows")}</p> : (
                <div className="hbars">
                  {rows.map((r) => (
                    <button key={r.key} type="button" className="hbbtn" onClick={() => open(r)} aria-label={`${keyLabel(r.key)}: ${num(r[measure])}. ${t("j_open_these")}`}>
                      <span className="lab" title={r.key}>{by === "offence" ? <OffenceChip o={r.key} /> : keyLabel(r.key)}</span>
                      <span className="track"><i style={{ width: `${(r[measure] / max) * 100}%` }} /></span>
                      <span className="n">{num(r[measure])}</span>
                    </button>
                  ))}
                </div>
              )}
            </section>
            <section className="stack">
              <div className="h3" style={{ marginBottom: 0 }}>{t("j_all_measures")}</div>
              <DataTable rows={rows} rowKey={(r) => r.key} label={title} pageSize={60} plain onSelect={open} cols={[
                { key: "k", label: t("j_by_" + by), render: (r) => (by === "offence" ? <OffenceChip o={r.key} /> : keyLabel(r.key)) },
                { key: "c", label: t("c_cases"), num: true, render: (r) => num(r.cases) }, { key: "l", label: t("c_litres"), num: true, render: (r) => num(r.litres) },
                { key: "g", label: t("c_kg"), num: true, render: (r) => num(r.kgs) }, { key: "v", label: t("kpi_vehicles"), num: true, render: (r) => num(r.vehicles) },
                { key: "a", label: t("j_arrested"), num: true, render: (r) => num(r.arrested) }, { key: "b", label: t("j_to_arrest"), num: true, render: (r) => num(r.to_be_arrested) },
              ]} />
              <p className="note">{t("j_table_hint")}</p>
              <div className="rowbtns">
                <Link className="btn" to="/"><Icon name="home" size={20} /> {t("j_back_home")}</Link>
                <Link className="btn" to="/reports/builder"><Icon name="card" size={20} /> {t("j_qa_report")}</Link>
              </div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
