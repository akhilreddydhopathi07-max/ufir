import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import type { Summary, SummaryRow } from "../api";
import { Icon } from "../Icon";
import { date, num } from "../i18n";
import { PageHead } from "../Shell";
import { useApp } from "../state";
import { RestrictedBox, ScopeFilters, offenceMark, useRead, type Loaded } from "../ui";

type Measure = "cases" | "litres" | "kgs" | "vehicles" | "arrested";
const LABEL: Record<Measure, string> = { cases: "kpi_cases", litres: "kpi_litres", kgs: "kpi_kg", vehicles: "kpi_vehicles", arrested: "m_arrested" };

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

/** One bar per month. The month and the count show above a bar on hover or keyboard focus; the axis labels as many months as fit. */
function MonthBars({ rows, measure }: { rows: SummaryRow[]; measure: Measure }) {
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
              {on && <span className={"tip" + (i < rows.length / 6 ? " l" : i > (rows.length * 5) / 6 ? " r" : "")} role="tooltip">{tip}</span>}
              <button type="button" aria-pressed={on} aria-label={tip} style={{ height: `${Math.max((r[measure] / max) * 100, r[measure] ? 1.5 : 0)}%` }}
                onMouseEnter={() => setPicked(r.key)} onFocus={() => setPicked(r.key)} onBlur={() => setPicked(null)} onClick={() => setPicked(r.key)} />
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

export default function Home() {
  const { t, lang, session, status, store } = useApp();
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
  const pending = useRead<{ rows: { placeholder_only: boolean }[] }>(on("pending") ? "/review/pending-arrests" : null, params);
  const spikes = useRead<{ current: unknown[]; window: number; base: number }>(on("spikes") ? "/patterns/spikes" : null, params);
  const quantity = useRead<{ rows: unknown[] }>(on("quantity") ? "/review/quantity" : null, params);
  const substance = useRead<{ rows: unknown[] }>(on("substance") ? "/review/substance" : null, params);

  const rows: SummaryRow[] = useMemo(() => [...(byMonth.data?.rows || [])].sort((a, b) => a.key.localeCompare(b.key)), [byMonth.data]);
  const head = <PageHead crumbs={[t("nav_home")]} title={t("nav_home")} sentence={t("home_sentence")} />;
  if (store && !reg) return <div className="fade">{head}<div className="alert">{t("v3_register_only")}</div></div>;

  const tot = byMonth.data?.total;
  const series = (m: Measure) => rows.map((r) => r[m]);
  const off = [...(byOffence.data?.rows || [])].sort((a, b) => b[measure] - a[measure]);
  const offMax = Math.max(...off.map((r) => r[measure]), 1);
  const mLabel = t(LABEL[measure]);
  const tiles: [Measure, string, string][] = tot ? [
    ["cases", t("kpi_cases"), num(tot.cases)], ["litres", t("kpi_litres"), num(tot.litres)], ["kgs", t("kpi_kg"), num(tot.kgs)],
    ["vehicles", t("kpi_vehicles"), num(tot.vehicles)], ["arrested", t("kpi_arrested"), `${num(tot.arrested)} / ${num(tot.to_be_arrested)}`],
  ] : [];
  const named = pending.data ? pending.data.rows.filter((r) => !r.placeholder_only).length : 0;
  const cards = [
    on("pending") && { key: "pending", icon: "clock", to: "/review/pending-arrests", title: t("ck_pending"), read: pending, n: pending.data?.rows.length, unit: t("nr_cases"),
      sub: pending.data ? t("nr_pending_sub", { n: num(named), p: num(pending.data.rows.length - named) }) : "", how: t("pd_note") },
    on("spikes") && { key: "spikes", icon: "bell", to: "/patterns/spike-alerts", title: t("pt_spikes"), read: spikes, n: spikes.data?.current.length, unit: t("nr_alerts"),
      sub: t("nr_spikes_sub"), how: spikes.data ? t("sp_note", { w: spikes.data.window, b: spikes.data.base }) : "" },
    on("quantity") && { key: "quantity", icon: "scale", to: "/review/quantity-check", title: t("ck_quantity"), read: quantity, n: quantity.data?.rows.length, unit: t("nr_cases"),
      sub: t("nr_quantity_sub"), how: t("qt_note") },
    on("substance") && { key: "substance", icon: "flask", to: "/review/substance-check", title: t("ck_substance"), read: substance, n: substance.data?.rows.length, unit: t("nr_cases"),
      sub: t("nr_substance_sub"), how: t("sb_note") },
  ].filter(Boolean) as { key: string; icon: string; to: string; title: string; read: Loaded<unknown>; n?: number; unit: string; sub: string; how: string }[];

  return (
    <div className="fade">
      {head}
      <ScopeFilters district={district} station={station} onChange={(d, s) => { setDistrict(d); setStation(s); }} />

      {byMonth.restricted && <RestrictedBox r={byMonth.restricted} />}
      {byMonth.failed && <div className="alert" role="alert">{t("load_failed")}</div>}
      {!byMonth.data && !byMonth.restricted && !byMonth.failed && <p className="note">{t("loading")}</p>}

      {tot && (
        <>
          <div className="tiles">
            {tiles.map(([m, label, value]) => (
              <button key={m} type="button" className="card tile" aria-pressed={measure === m} onClick={() => setMeasure(m)} title={t("tile_show", { m: t(LABEL[m]) })}>
                <span className="k">{label}</span>
                <span className="v">{value}</span>
                <span className="s"><Spark values={series(m)} /> {t("per_month")}</span>
              </button>
            ))}
          </div>

          <div className="grid-2">
            <section className="card panel" aria-label={t("chart_month", { m: mLabel })}>
              <h2>{t("chart_month", { m: mLabel })}</h2>
              <div className="sub">{rows.length ? t("period", { a: date(lang, rows[0].key), b: date(lang, rows[rows.length - 1].key) }) : t("no_rows")}</div>
              <MonthBars rows={rows} measure={measure} />
            </section>
            <section className="card panel" aria-label={t("chart_offence", { m: mLabel })}>
              <h2>{t("chart_offence", { m: mLabel })}</h2>
              <div className="sub">{t("by_offence")}</div>
              {byOffence.restricted && <RestrictedBox r={byOffence.restricted} />}
              {off.length === 0 && byOffence.data && <p className="note">{t("no_rows")}</p>}
              <div className="offence">
                {off.map((r) => {
                  const [c, sym] = offenceMark(r.key);
                  return (
                    <div key={r.key} style={{ display: "contents" }}>
                      <div className="name"><span className="sym" style={{ background: c }} aria-hidden="true">{sym}</span><span title={r.key}>{r.key}</span></div>
                      <div className="n">{num(r[measure])}</div>
                      <div className="track"><i style={{ width: `${(r[measure] / offMax) * 100}%` }} /></div>
                    </div>
                  );
                })}
              </div>
            </section>
          </div>
        </>
      )}

      {status && !status.ok && reg && <div className="alert">{t(status.reason === "stale" ? "ck_stale" : "ck_missing")}</div>}
      {cards.length > 0 && (
        <section aria-label={t("needs_review")}>
          <div className="section-head">
            <h2>{t("needs_review")}</h2>
            <span className="note">{t("for_review")}{status?.as_of ? " · " + t("ck_as_of", { d: date(lang, status.as_of) }) : ""}</span>
          </div>
          <div className="review">
            {cards.map((c) => (
              <Link key={c.key} to={c.to} className="card rcard">
                <span className="t"><Icon name={c.icon} /> {c.title}</span>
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
              {cards.filter((c) => c.how).map((c) => <li key={c.key}><b>{c.title}:</b> {c.how}</li>)}
            </ul>
          </details>
        </section>
      )}
    </div>
  );
}
