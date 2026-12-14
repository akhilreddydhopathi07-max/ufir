import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import type { Summary, SummaryRow } from "../api";
import { openAsk } from "../AskWidget";
import { Icon } from "../Icon";
import { date, num } from "../i18n";
import { PageHead } from "../Shell";
import { useApp } from "../state";
import { RestrictedBox, ScopeFilters, offenceMark, useRead, type Loaded } from "../ui";

export type Measure = "cases" | "litres" | "kgs" | "vehicles" | "arrested";
export const LABEL: Record<Measure, string> = { cases: "kpi_cases", litres: "kpi_litres", kgs: "kpi_kg", vehicles: "kpi_vehicles", arrested: "m_arrested" };
/** One colour per measure, the same on every screen (Home tiles, the drill-down page, the report builder). */
export const HUE: Record<Measure, string> = { cases: "c1", litres: "c2", kgs: "c3", vehicles: "c8", arrested: "c4" };
/** The view each Home tile opens first: cases by month, litres and kg by offence type, vehicles by month, arrests by station. */
export const FIRST_VIEW: Record<Measure, string> = { cases: "month", litres: "offence", kgs: "offence", vehicles: "month", arrested: "station" };
const MEASURES: Measure[] = ["cases", "litres", "kgs", "vehicles", "arrested"];

function Spark({ values }: { values: number[] }) {
  if (values.length < 2) return null;
  const max = Math.max(...values, 1);
  const pts = values.map((v, i) => `${(i * 100) / (values.length - 1)},${26 - (v / max) * 24}`).join(" ");
  return (
    <svg className="spark" width="100" height="28" viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true">
      <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

/** One bar per month. The month and the count show above a bar on hover or keyboard focus; a click (or Enter) opens that month's cases. */
function MonthBars({ rows, measure, onOpen }: { rows: SummaryRow[]; measure: Measure; onOpen: (month: string) => void }) {
  const { lang, t } = useApp();
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const [picked, setPicked] = useState<string | null>(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    setWidth(el.clientWidth);
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const max = Math.max(...rows.map((r) => r[measure]), 1);
  const every = Math.max(1, Math.ceil(rows.length / Math.max(2, Math.floor(width / 96))));     // about 96 px per label
  const last = rows.length - 1;
  const labelled = (i: number) => i === last || (i % every === 0 && last - i >= every);
  return (
    <div ref={box} onMouseLeave={() => setPicked(null)}>
      <div className="bars">
        {rows.map((r, i) => {
          const tip = t("month_tip", { m: date(lang, r.key), n: num(r[measure]) });
          const on = picked === r.key;
          return (
            <div key={r.key} className="barcol">
              {on && <span className={"tip" + (i < rows.length / 6 ? " l" : i > (rows.length * 5) / 6 ? " r" : "")} role="tooltip">{tip} · {t("j_click_open")}</span>}
              <button type="button" className="link-bar" aria-label={`${tip}. ${t("j_open_cases_month")}`} style={{ height: `${Math.max((r[measure] / max) * 100, r[measure] ? 1.5 : 0)}%` }}
                onMouseEnter={() => setPicked(r.key)} onFocus={() => setPicked(r.key)} onBlur={() => setPicked(null)} onClick={() => onOpen(r.key)} />
            </div>
          );
        })}
      </div>
      <div className="bars-x" aria-hidden="true">
        {rows.map((r, i) => <div key={r.key} className="barcol">{labelled(i) && <span>{date(lang, r.key)}</span>}</div>)}
      </div>
    </div>
  );
}

type Card = { key: string; icon: string; to: string; title: string; read: Loaded<unknown>; n?: number; unit: string; sub: string; how: string; hue: string };

export default function Home() {
  const { t, lang, session, status, store } = useApp();
  const nav = useNavigate();
  const role = session?.role;
  const [district, setDistrict] = useState<string | null>(null);
  const [station, setStation] = useState<string | null>(null);
  const [measure, setMeasure] = useState<Measure>("cases");
  useEffect(() => { setDistrict(null); setStation(null); }, [session?.user_id]);

  // As v2: an SI's reads are already limited to the own station; a district is passed only by HQ and only when no station is chosen.
  const params = { station: role !== "SI" ? station : null, district: role === "HQ" && !station ? district : null };
  const reg = store?.kind === "register";
  const on = (f: string) => !!status && status.ok && status.features_on.includes(f);

  const byMonth = useRead<Summary>(reg ? "/register/summary" : null, { group_by: "month", ...params });
  const byOffence = useRead<Summary>(reg ? "/register/summary" : null, { group_by: "offence", ...params });
  const [allOff, setAllOff] = useState(false);
  const pending = useRead<{ rows: { placeholder_only: boolean }[] }>(on("pending") ? "/review/pending-arrests" : null, params);
  const spikes = useRead<{ current: unknown[]; window: number; base: number }>(on("spikes") ? "/patterns/spikes" : null, params);
  const quantity = useRead<{ rows: unknown[] }>(on("quantity") ? "/review/quantity" : null, params);
  const substance = useRead<{ rows: unknown[] }>(on("substance") ? "/review/substance" : null, params);
  const leads = useRead<{ rows: unknown[]; with_lead: number }>(on("leads") ? "/review/no-accused" : null, params);
  const repeat = useRead<{ rows: unknown[] }>(on("habitual") ? "/review/repeat-accused" : null, params);
  const coords = useRead<{ rows: unknown[]; cases: number }>(on("coords") ? "/review/shared-coordinates" : null, { ...params, heavy_only: "true" });
  const charging = useRead<{ rows: unknown[] }>(on("charging") ? "/charging/unusual" : null, params);
  const hot = useRead<{ clusters: { stations: string[]; districts: string[] }[] }>(reg ? "/hotspots/ranked" : null);

  const rows: SummaryRow[] = useMemo(() => [...(byMonth.data?.rows || [])].sort((a, b) => a.key.localeCompare(b.key)), [byMonth.data]);
  const head = <PageHead crumbs={[t("nav_home")]} title={t("nav_home")} sentence={t("j_home_sentence")} />;
  if (store && !reg) return <div className="fade">{head}<div className="alert">{t("v3_register_only")}</div></div>;

  const keep = new URLSearchParams();
  if (params.station) keep.set("station", params.station);
  if (params.district) keep.set("district", params.district);
  const withScope = (path: string, extra?: Record<string, string>) => {
    const q = new URLSearchParams(keep);
    for (const [k, v] of Object.entries(extra || {})) q.set(k, v);
    const s = q.toString();
    return path + (s ? (path.includes("?") ? "&" : "?") + s : "");
  };
  const tot = byMonth.data?.total;
  const series = (m: Measure) => rows.map((r) => r[m]);
  const off = [...(byOffence.data?.rows || [])].sort((a, b) => b[measure] - a[measure]);
  const offMax = Math.max(...off.map((r) => r[measure]), 1);
  const mLabel = t(LABEL[measure]);
  const tiles: [Measure, string, string][] = tot ? [
    ["cases", t("kpi_cases"), num(tot.cases)], ["litres", t("kpi_litres"), num(tot.litres)], ["kgs", t("kpi_kg"), num(tot.kgs)],
    ["vehicles", t("kpi_vehicles"), num(tot.vehicles)], ["arrested", t("kpi_arrested"), `${num(tot.arrested)} / ${num(tot.to_be_arrested)}`],
  ] : [];

  // more measures, each a door to the screen that explains it
  const lastM = rows[rows.length - 1], prevM = rows[rows.length - 2];
  const delta = lastM && prevM ? lastM.cases - prevM.cases : 0;
  const hotN = (hot.data?.clusters || []).filter((c) => role === "SI" || (params.station ? c.stations.includes(params.station) : !params.district || c.districts.includes(params.district))).length;
  const accused = tot ? tot.arrested + tot.to_be_arrested : 0;
  const insights = tot ? [
    { key: "rate", hue: "c4", icon: "user", value: accused ? `${Math.round((100 * tot.arrested) / accused)}%` : "—", text: t("j_ins_rate", { a: num(tot.arrested), n: num(accused) }), to: withScope("/metrics/arrested", { by: "station" }) },
    { key: "avg", hue: "c2", icon: "flask", value: tot.cases ? num(tot.litres / tot.cases) : "—", text: t("j_ins_avg"), to: withScope("/metrics/litres", { by: "offence" }) },
    { key: "trend", hue: delta > 0 ? "c5" : "c6", icon: "calendar", value: lastM ? `${delta > 0 ? "▲" : delta < 0 ? "▼" : "="} ${num(Math.abs(delta))}` : "—",
      text: lastM && prevM ? t("j_ins_trend", { m: date(lang, lastM.key), a: num(lastM.cases), b: num(prevM.cases) }) : "", to: withScope("/metrics/cases", { by: "month" }) },
    { key: "hot", hue: "c3", icon: "target", value: hot.data ? num(hotN) : "…", text: t("j_ins_hot"), to: "/patterns" },
  ] : [];

  const named = pending.data ? pending.data.rows.filter((r) => !r.placeholder_only).length : 0;
  const cards = [
    on("pending") && { key: "pending", hue: "c5", icon: "clock", to: withScope("/review/pending-arrests"), title: t("ck_pending"), read: pending, n: pending.data?.rows.length, unit: t("nr_cases"),
      sub: pending.data ? t("nr_pending_sub", { n: num(named), p: num(pending.data.rows.length - named) }) : "", how: t("pd_note") },
    on("leads") && { key: "leads", hue: "c3", icon: "userq", to: withScope("/review/no-named-accused"), title: t("nav_no_accused"), read: leads, n: leads.data?.rows.length, unit: t("nr_cases"),
      sub: leads.data ? t("j_leads_sub", { n: num(leads.data.with_lead) }) : "", how: "" },
    on("habitual") && { key: "repeat", hue: "c4", icon: "repeat", to: withScope("/review/repeat-accused"), title: t("nav_repeat"), read: repeat, n: repeat.data?.rows.length, unit: t("j_persons"),
      sub: t("j_repeat_sub"), how: "" },
    on("spikes") && { key: "spikes", hue: "c6", icon: "bell", to: withScope("/patterns/spikes"), title: t("pt_spikes"), read: spikes, n: spikes.data?.current.length, unit: t("nr_alerts"),
      sub: t("nr_spikes_sub"), how: spikes.data ? t("sp_note", { w: spikes.data.window, b: spikes.data.base }) : "" },
    on("quantity") && { key: "quantity", hue: "c1", icon: "scale", to: withScope("/review/quantity"), title: t("ck_quantity"), read: quantity, n: quantity.data?.rows.length, unit: t("nr_cases"),
      sub: t("nr_quantity_sub"), how: t("qt_note") },
    on("substance") && { key: "substance", hue: "c8", icon: "flask", to: withScope("/review/substance"), title: t("ck_substance"), read: substance, n: substance.data?.rows.length, unit: t("nr_cases"),
      sub: t("nr_substance_sub"), how: t("sb_note") },
    on("coords") && { key: "coords", hue: "c2", icon: "pin", to: withScope("/review/shared-coordinates"), title: t("ck_coords"), read: coords, n: coords.data?.rows.length, unit: t("j_points"),
      sub: coords.data ? t("j_coords_sub", { n: num(coords.data.cases) }) : "", how: "" },
    on("charging") && { key: "charging", hue: "c7", icon: "book", to: withScope("/review/charging"), title: t("ck_charging"), read: charging, n: charging.data?.rows.length, unit: t("nr_cases"),
      sub: t("j_charging_sub"), how: "" },
  ].filter(Boolean) as Card[];

  const nf = on("new_fir") || !!status?.features_on.includes("new_fir");
  const quick = [
    { key: "upload", hue: "c2", icon: "doc", label: t("j_qa_upload"), to: nf ? "/new-fir" : "/cases#upload" },
    { key: "review", hue: "c5", icon: "list", label: t("j_qa_review"), to: "/review" },
    { key: "patterns", hue: "c3", icon: "target", label: t("j_qa_patterns"), to: "/patterns" },
    { key: "forms", hue: "c7", icon: "doc", label: t("j_qa_forms"), to: "/forms" },
    { key: "report", hue: "c1", icon: "card", label: t("j_qa_report"), to: "/reports/builder" },
  ];

  return (
    <div className="fade">
      {head}
      <nav className="quickrow" aria-label={t("j_quick")}>
        {quick.map((q) => <Link key={q.key} to={q.to} className={"qa " + q.hue}><span className="bubble-ic" aria-hidden="true"><Icon name={q.icon} size={20} /></span>{q.label}</Link>)}
        <button type="button" className="qa c6" onClick={() => openAsk()}><span className="bubble-ic" aria-hidden="true">🤖</span>{t("j_qa_ask")}</button>
      </nav>
      <ScopeFilters district={district} station={station} onChange={(d, s) => { setDistrict(d); setStation(s); }} />

      {byMonth.restricted && <RestrictedBox r={byMonth.restricted} />}
      {byMonth.failed && <div className="alert" role="alert">{t("load_failed")}</div>}
      {!byMonth.data && !byMonth.restricted && !byMonth.failed && <p className="note">{t("loading")}</p>}

      {tot && (
        <>
          <div className="tiles" role="list" aria-label={t("j_tiles_label")}>
            {tiles.map(([m, label, value]) => (
              <Link key={m} role="listitem" to={withScope("/metrics/" + m, { by: FIRST_VIEW[m] })} className={"card tile hue link " + HUE[m]} title={t("j_tile_open", { m: t(LABEL[m]) })}>
                <span className="k">{label}</span>
                <span className="v">{value}</span>
                <span className="s"><Spark values={series(m)} /> {t("per_month")}</span>
                <span className="go">{t("j_tile_go_" + FIRST_VIEW[m])} <Icon name="arrow" size={18} /></span>
              </Link>
            ))}
          </div>

          <div className="insights">
            {insights.map((x) => (
              <Link key={x.key} to={x.to} className={"card ins " + x.hue}>
                <span className="bubble-ic" aria-hidden="true"><Icon name={x.icon} size={20} /></span>
                <span><b>{x.value}</b><span>{x.text}</span></span>
              </Link>
            ))}
          </div>

          <div className="measure-switch" role="group" aria-label={t("j_chart_measure")}>
            <span className="note">{t("j_chart_measure")}:</span>
            <div className="seg">
              {MEASURES.map((m) => <button key={m} type="button" aria-pressed={measure === m} onClick={() => setMeasure(m)}>{t(LABEL[m])}</button>)}
            </div>
          </div>
          <div className="grid-2">
            <section className="card panel" aria-label={t("chart_month", { m: mLabel })}>
              <h2>{t("chart_month", { m: mLabel })}</h2>
              <div className="sub">{rows.length ? t("period", { a: date(lang, rows[0].key), b: date(lang, rows[rows.length - 1].key) }) + " · " + t("j_bar_hint") : t("no_rows")}</div>
              <MonthBars rows={rows} measure={measure} onOpen={(m) => nav(withScope("/cases", { month: m }), { state: { from: "/", fromLabel: t("nav_home") } })} />
            </section>
            <section className="card panel" aria-label={t("chart_offence", { m: mLabel })}>
              <h2>{t("chart_offence", { m: mLabel })}</h2>
              <div className="sub">{t("by_offence")} · {t("j_row_hint")}</div>
              {byOffence.restricted && <RestrictedBox r={byOffence.restricted} />}
              {off.length === 0 && byOffence.data && <p className="note">{t("no_rows")}</p>}
              <div className="offence">
                {(allOff ? off : off.slice(0, 8)).map((r) => {
                  const [c, sym] = offenceMark(r.key);
                  const go = () => nav(withScope("/cases", { offence: r.key }), { state: { from: "/", fromLabel: t("nav_home") } });
                  return (
                    <div key={r.key} style={{ display: "contents" }}>
                      <div className="name click" onClick={go}><span className="sym" style={{ background: c }} aria-hidden="true">{sym}</span>
                        <button type="button" className="linkish" title={r.key} onClick={(e) => { e.stopPropagation(); go(); }} aria-label={`${r.key}: ${num(r[measure])}. ${t("j_open_cases_offence")}`}>{r.key}</button></div>
                      <div className="n row-link" onClick={go}>{num(r[measure])}</div>
                      <div className="track row-link" onClick={go}><i style={{ width: `${(r[measure] / offMax) * 100}%` }} /></div>
                    </div>
                  );
                })}
              </div>
              {off.length > 8 && (
                <div className="rowbtns" style={{ marginTop: 10 }}>
                  <button type="button" className="btn" aria-expanded={allOff} onClick={() => setAllOff((x) => !x)}>{allOff ? t("j_off_fewer") : t("j_off_all", { n: off.length })}</button>
                  <Link className="btn" to={withScope("/metrics/" + measure, { by: "offence" })}>{t("j_off_table")}</Link>
                </div>
              )}
            </section>
          </div>
        </>
      )}

      {status && !status.ok && reg && <div className="alert">{t(status.reason === "stale" ? "ck_stale" : "ck_missing")}</div>}
      {cards.length > 0 && (
        <section aria-label={t("j_queue_title")}>
          <div className="queue-head">
            <div>
              <h2>{t("j_queue_title")}</h2>
              <span className="review-note">{t("j_queue_sub")}{status?.as_of ? " · " + t("ck_as_of", { d: date(lang, status.as_of) }) : ""}</span>
            </div>
            <Link to={withScope("/review")} className="btn primary"><Icon name="list" size={20} /> {t("j_queue_all")}</Link>
          </div>
          <div className="rq">
            {cards.map((c) => (
              <Link key={c.key} to={c.to} className={"card rqcard " + c.hue}>
                <span className="t"><span className="bubble-ic" aria-hidden="true"><Icon name={c.icon} size={20} /></span> {c.title}</span>
                {c.read.restricted ? <RestrictedBox r={c.read.restricted} /> : (
                  <span className="v">{c.n === undefined ? "…" : num(c.n)}<small>{c.unit}</small></span>
                )}
                <span className="d">{c.sub}</span>
                <span className="go">{t("open_list")} <Icon name="arrow" size={18} /></span>
              </Link>
            ))}
          </div>
          <details className="read">
            <summary>{t("how_to_read")}</summary>
            <ul>
              <li>{t("for_review")}.</li>
              {cards.filter((c) => c.how).map((c) => <li key={c.key}><b>{c.title}:</b> {c.how}</li>)}
            </ul>
          </details>
        </section>
      )}
    </div>
  );
}
