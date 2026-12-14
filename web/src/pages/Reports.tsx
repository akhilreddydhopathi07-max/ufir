// Reports: station scorecard, monthly report, weekly digest (v2's reports page, one page each). Viewing writes nothing;
// a generated report or an export writes one audit entry.
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Icon } from "../Icon";
import { post, ApiError, type Generated, type Restricted, type Summary } from "../api";
import { date, num } from "../i18n";
import { useApp } from "../state";
import { OffenceChip, RestrictedBox, splitFirst, useRead } from "../ui";
import { DataTable, Frame, Loading, Tiles, useListState, useRefCols, type Col, type Ref } from "./ListKit";

const n1 = (x: number) => new Intl.NumberFormat("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(x || 0);
const n2 = (x: number) => new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(x || 0);
type St = { code: string; station: string; district: string | null };

function Plain<R>({ rows, cols, label }: { rows: R[]; cols: Col<R>[]; label: string }) {
  return <DataTable rows={rows} cols={cols} rowKey={(r) => JSON.stringify(r)} label={label} pageSize={100} plain />;
}

// ------------------------------------------------------------------------------------------------ station scorecard
/* eslint-disable @typescript-eslint/no-explicit-any */
export function Scorecard() {
  const { t, lang, session } = useApp();
  const title = t("rp_scorecard");
  const L = useListState(title);
  const sts = useRead<{ stations: St[] }>("/reports/scorecard");
  const list = sts.data?.stations || [];
  const code = list.some((s) => s.code === L.get("station")) ? (L.get("station") as string) : list[0]?.code;
  const d = useRead<any>(code ? `/reports/scorecard/${code}` : null);
  const sc = d.data;
  return (
    <Frame group="grp_reports" title={title} sentence={t("s_scorecard")} line={splitFirst(t("sc_note"))[0]} features={["scorecard"]} scope={L.scope} onScope={() => undefined} noScope
      howTo={[t("rp_intro"), t("sc_note"), t("pd_note")]}
      filters={list.length > 1 && (
        <label className="lbl">{t("station")}
          <select className="select" id="f-station" value={code || ""} onChange={(e) => L.set({ station: e.target.value })}>
            {list.map((s) => <option key={s.code} value={s.code}>{s.station} — {s.district}</option>)}
          </select>
        </label>
      )}>
      {session?.role === "SI" && list.length === 1 && <p className="note">{list[0].station} — {list[0].district}</p>}
      {!sc ? <Loading r={d} /> : sc.error ? <p className="note">{sc.error}</p> : (
        <>
          <div className="h3" id="sc-head">{sc.station} — {sc.district} · <span className="note">{t("ck_as_of", { d: date(lang, sc.as_of) })}</span></div>
          <Tiles tiles={[
            { key: "c", label: t("kpi_cases"), value: num(sc.cases.total) }, { key: "l", label: t("kpi_litres"), value: num(sc.seizures.litres) },
            { key: "k", label: t("kpi_kg"), value: n1(sc.seizures.kgs) }, { key: "v", label: t("kpi_vehicles"), value: num(sc.seizures.vehicles) },
            { key: "a", label: t("kpi_arrested"), value: `${num(sc.arrests.arrested)} / ${num(sc.arrests.to_be_arrested)}` },
          ]} />
          <div className="grid-2 pair" id="sc-pair1">
            <section className="stack">
              <div className="h3" style={{ marginBottom: 0 }}>{t("sc_by_year")}</div>
              <Plain label={t("sc_by_year")} rows={sc.cases.by_year} cols={[{ key: "y", label: t("year"), render: (r: any) => r.year }, { key: "c", label: t("c_cases"), num: true, render: (r: any) => num(r.cases) }]} />
              {sc.cases.latest_month && <p className="note">{t("sc_latest", { m: date(lang, sc.cases.latest_month.key), a: num(sc.cases.latest_month.cases), b: sc.cases.month_before ? num(sc.cases.month_before.cases) : "—" })}</p>}
            </section>
            <section className="stack">
              <div className="h3" style={{ marginBottom: 0 }}>{t("by_offence")}</div>
              <Plain label={t("by_offence")} rows={sc.cases.by_offence} cols={[
                { key: "o", label: t("c_offence"), render: (r: any) => <OffenceChip o={r.offence_type} /> }, { key: "c", label: t("c_cases"), num: true, render: (r: any) => num(r.cases) },
                { key: "l", label: t("c_litres"), num: true, render: (r: any) => n2(r.litres) }, { key: "k", label: t("c_kg"), num: true, render: (r: any) => n2(r.kgs) }]} />
            </section>
          </div>
          <div className="grid-2 pair" id="sc-pair2">
            <section className="stack">
              <div className="h3" style={{ marginBottom: 0 }}>{t("ck_pending")} · {t("ck_leads")} · {t("sc_checks")}</div>
              <Plain label={t("sc_checks")} cols={[{ key: "m", label: t("sc_measure"), render: (r: [string, number]) => r[0] }, { key: "c", label: t("sc_count"), num: true, render: (r: [string, number]) => num(r[1]) }]}
                rows={[[t("h_pending_named"), sc.pending.named], [t("h_pending_ph"), sc.pending.placeholder_only], [t("h_pending_365"), sc.pending.over_365],
                  [t("h_no_accused"), sc.no_accused.cases], [t("h_with_lead"), sc.no_accused.with_lead],
                  ...(sc.checks.quantity_shown ? [[t("h_quantity"), sc.checks.quantity], [t("qt_count"), sc.checks.litres_equal_bottle_count]] : []),
                  [t("h_substance"), sc.checks.substance], [t("h_shared"), sc.checks.shared_other_village], [t("h_heavy"), sc.checks.heavy_points]] as [string, number][]} />
            </section>
            <section className="stack">
              <div className="h3" style={{ marginBottom: 0 }}>{t("sc_charging")}</div>
              <Plain label={t("sc_charging")} rows={sc.charging.by_offence} cols={[
                { key: "o", label: t("c_offence"), render: (r: any) => <OffenceChip o={r.offence_type} /> }, { key: "c", label: t("c_cases"), num: true, render: (r: any) => num(r.cases) },
                { key: "p", label: t("c_pattern"), render: (r: any) => r.patterns.map((x: any) => `${x.pattern} (${x.cases})`).join(" · ") }]} />
              {sc.charging.charged_differently !== null && <p className="note">{t("sc_differently", { n: sc.charging.charged_differently })}</p>}
            </section>
          </div>
          <div className="grid-2 pair" id="sc-pair3">
            {sc.belts !== null && (
              <section className="stack" id="sc-belts">
                <div className="h3" style={{ marginBottom: 0 }}>{t("sc_belts", { d: date(lang, sc.belts.window_end), n: sc.belts.belts.length })}</div>
                {sc.belts.villages.length ? <Plain label="belts" rows={sc.belts.villages} cols={[
                  { key: "v", label: t("bl_village"), render: (r: any) => r.village }, { key: "m", label: t("bl_mandal"), render: (r: any) => r.mandal },
                  { key: "c", label: t("bl_cases"), num: true, render: (r: any) => num(r.cases) }, { key: "l", label: t("bl_litres"), num: true, render: (r: any) => num(r.wash_litres) },
                  { key: "d", label: t("hb_last"), render: (r: any) => date(lang, r.last) }]} /> : <p className="note">{t("sc_none")}</p>}
              </section>
            )}
            {sc.where_next !== null && (
              <section className="stack" id="sc-next">
                <div className="h3" style={{ marginBottom: 0 }}>{t("sc_next")}</div>
                {sc.where_next.rows.length ? <Plain label="next" rows={sc.where_next.rows} cols={[
                  { key: "r", label: t("c_rank"), num: true, render: (r: any) => num(r.rank) }, { key: "v", label: t("bl_village"), render: (r: any) => r.village },
                  { key: "9", label: t("nx_90"), num: true, render: (r: any) => num(r.n_90) }, { key: "a", label: t("nx_all"), num: true, render: (r: any) => num(r.n_cases) },
                  { key: "d", label: t("nx_last"), render: (r: any) => date(lang, r.last) }]} /> : <p className="note">{t("sc_none")}</p>}
              </section>
            )}
          </div>
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ monthly report
export function Monthly() {
  const { t, lang, session } = useApp();
  const nav = useNavigate();
  const title = t("rp_monthly");
  const L = useListState(title);
  const role = session?.role;
  const months = useRead<Summary>("/register/summary", { group_by: "month" });
  const sts = useRead<{ stations: St[] }>("/reports/scorecard");
  const list = sts.data?.stations || [];
  const dists = [...new Set(list.map((s) => s.district).filter(Boolean) as string[])].sort();
  const ms = (months.data?.rows || []).map((r) => r.key).sort().reverse();
  const month = ms.includes(L.get("month") || "") ? (L.get("month") as string) : ms[0];
  const kinds = ["one", ...(role === "HQ" || role === "DS" ? ["district"] : []), ...(role === "HQ" ? ["all"] : [])];
  const kind = kinds.includes(L.get("for") || "") ? (L.get("for") as string) : "one";
  const station = kind === "one" ? (list.some((s) => s.code === L.get("station")) ? L.get("station") : list[0]?.code) || null : null;
  const district = kind === "district" ? (dists.includes(L.get("district") || "") ? L.get("district") : dists[0]) || null : null;
  const rlang = L.get("rlang") === "te" ? "te" : "en";
  const params = { month, station, district };
  const p = useRead<any>(month && (kind !== "one" || station) ? "/reports/monthly" : null, params);
  const [out, setOut] = useState<Generated | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<Restricted | "failed" | null>(null);
  useEffect(() => { setOut(null); setErr(null); }, [month, station, district, rlang]);
  const generate = async () => {                          // one POST, one audit entry
    setBusy(true); setErr(null);
    try { setOut(await post("/reports/monthly", session, { ...params, lang: rlang })); } catch (e) { setErr(e instanceof ApiError && e.restricted ? e.restricted : "failed"); }
    setBusy(false);
  };
  type Row = { offence_type: string; this: number; prev: number; year_ago: number; total?: boolean };
  const rows: Row[] = p.data?.offence ? [...p.data.offence, { offence_type: t("h_total"), this: p.data.total.this, prev: p.data.total.prev, year_ago: p.data.total.year_ago, total: true }] : [];
  return (
    <Frame group="grp_reports" title={title} sentence={t("s_monthly")} line={splitFirst(t("rp_intro"))[0]} features={["monthly_report"]} scope={L.scope} onScope={() => undefined} noScope
      howTo={[t("rp_intro"), t("mr_note")]}
      filters={<>
        <label className="lbl">{t("c_month")}<select className="select" id="f-month" value={month || ""} onChange={(e) => L.set({ month: e.target.value }, true)}>
          {ms.map((m) => <option key={m} value={m}>{date(lang, m)}</option>)}</select></label>
        {kinds.length > 1 && <label className="lbl">{t("mr_for")}<select className="select" id="f-for" value={kind} onChange={(e) => L.set({ for: e.target.value }, true)}>
          {kinds.map((k) => <option key={k} value={k}>{t("mr_" + k)}</option>)}</select></label>}
        {kind === "one" && list.length > 1 && <label className="lbl">{t("station")}<select className="select" id="f-station" value={station || ""} onChange={(e) => L.set({ station: e.target.value }, true)}>
          {list.map((s) => <option key={s.code} value={s.code}>{s.station}</option>)}</select></label>}
        {kind === "district" && dists.length > 1 && <label className="lbl">{t("district")}<select className="select" id="f-district" value={district || ""} onChange={(e) => L.set({ district: e.target.value }, true)}>
          {dists.map((d) => <option key={d} value={d}>{d}</option>)}</select></label>}
        <label className="lbl">{t("mr_lang")}<select className="select" id="f-rlang" value={rlang} onChange={(e) => L.set({ rlang: e.target.value === "te" ? "te" : null }, true)}>
          <option value="en">English</option><option value="te">తెలుగు</option></select></label>
      </>}>
      <div className="infonote">{t("mr_note")}</div>
      {!ms.length && months.data && <p className="note">{t("mr_bad")}</p>}
      {p.restricted ? <RestrictedBox r={p.restricted} /> : !p.data ? <Loading r={p} /> : p.data.error ? <p className="note">{p.data.error}</p> : (
        <>
          <div className="h3" id="mr-head">{t("mr_preview")} — {p.data.scope}, {date(lang, month)}</div>
          <div style={{ maxWidth: 960, marginBottom: 16 }}>
            <DataTable rows={rows} rowKey={(r) => r.offence_type} label={t("mr_preview")} pageSize={100} onSelect={(r) => {
              const q = new URLSearchParams({ month: month as string });
              if (!r.total) q.set("offence", r.offence_type);
              if (station) q.set("station", station);
              if (district) q.set("district", district);
              nav("/cases?" + q.toString(), { state: { from: L.here, fromLabel: title } });
            }} cols={[
              { key: "o", label: t("c_offence"), render: (r) => (r.total ? <b>{r.offence_type}</b> : <OffenceChip o={r.offence_type} />) },
              { key: "a", label: t("mr_this"), num: true, render: (r) => num(r.this) }, { key: "b", label: t("mr_prev"), num: true, render: (r) => num(r.prev) },
              { key: "c", label: t("mr_year_ago"), num: true, render: (r) => num(r.year_ago) }]} />
          </div>
          <p className="note" style={{ marginTop: -8, marginBottom: 12 }}>{t("j_mr_click")}</p>
          <div className="rowbtns">
            <button type="button" className="btn primary" id="btn-report" disabled={busy} onClick={generate}>{busy ? t("working") : t("mr_generate")}</button>
            {out && <a className="btn" href={out.url} download={out.filename}>{t("download")}</a>}
            <Link className="btn" to="/reports/builder">{t("j_mr_customise")}</Link>
          </div>
          {out && <div className="ok" id="mr-line" role="status" style={{ marginTop: 10 }}>{t("mr_done", { n: out.seq === null ? "—" : num(out.seq) })}</div>}
          {err && (err === "failed" ? <div className="alert" role="alert">{t("load_failed")}</div> : <RestrictedBox r={err} />)}
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ weekly digest
type DRef = Ref & { name?: string; mark?: number; age_days?: number };
export function Digest() {
  const { t, lang } = useApp();
  const title = t("rp_digest");
  const L = useListState(title);
  const d = useRead<any>("/reports/digest", L.scope);
  const blk = L.get("blk");
  const refCols = useRefCols<DRef>();
  const g = d.data;
  const show = (k: string) => !blk || blk === k;
  return (
    <Frame group="grp_reports" title={title} sentence={t("s_digest")} line={t("dg_note")} features={["digest"]} scope={L.scope} onScope={(dd, s) => L.set({ district: dd, station: s })}
      howTo={[g?.counts && t("dg_joined", { n: g.counts.repeat_joined }) + " " + t("hb_note"), t("pd_note")]} exportGroup="digest" exportDefault="digest_spikes">
      {d.restricted ? <RestrictedBox r={d.restricted} /> : !g ? <Loading r={d} /> : g.error ? <p className="note">{g.error}</p> : (
        <>
          <div className="h3" id="dg-week">{t("dg_week", { a: date(lang, g.week.from), b: date(lang, g.week.to) })}</div>
          {(() => {
            const parts = [
              g.spikes !== null && { k: "spikes", hue: "c6", icon: "bell", label: t("t_dg_spikes"), n: g.counts.spikes, d: t("j_dg_spikes_d") },
              g.entered !== null && { k: "entered", hue: "c5", icon: "compass", label: t("t_dg_entered"), n: g.counts.entered, d: t("j_dg_entered_d") },
              g.repeat !== null && { k: "repeat", hue: "c4", icon: "repeat", label: t("t_dg_repeat"), n: g.counts.repeat_cases, d: t("j_dg_repeat_d") },
              g.pending !== null && { k: "pending", hue: "c3", icon: "clock", label: t("t_dg_pending"), n: g.counts.pending_crossed, d: t("j_dg_pending_d") },
            ].filter(Boolean) as { k: string; hue: string; icon: string; label: string; n: number; d: string }[];
            const all = parts.reduce((a, x) => a + x.n, 0);
            const max = Math.max(1, ...parts.map((x) => x.n));
            let acc = 0;
            const ring = parts.map((x) => { const a = acc; acc += all ? (360 * x.n) / all : 0; return `var(--${x.hue}) ${a}deg ${acc}deg`; }).join(", ");
            return (
              <>
                <div className="dgcards" role="group" aria-label={t("j_dg_cards")}>
                  {parts.map((x) => (
                    <button key={x.k} type="button" className={"dgcard " + x.hue} aria-pressed={blk === x.k} onClick={() => L.set({ blk: blk === x.k ? null : x.k })}>
                      <span className="k"><span className="bubble-ic" aria-hidden="true"><Icon name={x.icon} size={20} /></span>{x.label}</span>
                      <span className="v">{num(x.n)}</span>
                      <span className="meter" aria-hidden="true"><i style={{ width: `${(100 * x.n) / max}%` }} /></span>
                      <span className="d">{x.d}</span>
                    </button>
                  ))}
                </div>
                <section className="card infog" aria-label={t("j_dg_glance")}>
                  <div className="ring" style={{ background: all ? `conic-gradient(${ring})` : "var(--surface-2)" }} role="img" aria-label={parts.map((x) => `${x.label} ${x.n}`).join(", ")}>
                    <span className="mid"><b>{num(all)}</b><span className="note">{t("j_dg_changes")}</span></span>
                  </div>
                  <div className="legend2">
                    <b>{t("j_dg_glance")}</b>
                    {parts.map((x) => (
                      <button key={x.k} type="button" className={x.hue} aria-pressed={blk === x.k} onClick={() => L.set({ blk: blk === x.k ? null : x.k })}>
                        <i aria-hidden="true" />{x.label}<b>{all ? Math.round((100 * x.n) / all) : 0}%</b>
                      </button>
                    ))}
                  </div>
                  <p className="note" style={{ flex: "1 1 260px" }}>{t("j_dg_hint")}</p>
                </section>
              </>
            );
          })()}
          {g.spikes !== null && show("spikes") && (
            <section className="stack dgblock c6" style={{ marginBottom: 18 }}>
              <div className="h3" style={{ marginBottom: 0 }}>{t("dg_spikes", { n: g.counts.spikes })}</div>
              {g.spikes.length ? <Plain label="spikes" rows={g.spikes} cols={[
                { key: "w", label: t("sp_week"), render: (r: any) => date(lang, r.date) }, { key: "s", label: t("c_station"), render: (r: any) => r.station },
                { key: "o", label: t("c_offence"), render: (r: any) => <OffenceChip o={r.nature} /> }, { key: "n", label: t("sp_obs"), num: true, render: (r: any) => num(r.observed) },
                { key: "e", label: t("sp_exp"), num: true, render: (r: any) => String(r.expected) }]} /> : <p className="note">{t("dg_none")}</p>}
            </section>
          )}
          {g.entered !== null && show("entered") && (
            <section className="stack dgblock c5" style={{ marginBottom: 18 }}>
              <div className="h3" style={{ marginBottom: 0 }}>{t("dg_entered", { n: g.counts.entered })}</div>
              {g.entered.length ? <Plain label="entered" rows={g.entered} cols={[
                { key: "r", label: t("c_rank"), num: true, render: (r: any) => num(r.rank) }, { key: "v", label: t("bl_village"), render: (r: any) => r.village },
                { key: "9", label: t("nx_90"), num: true, render: (r: any) => num(r.n_90) }, { key: "a", label: t("nx_all"), num: true, render: (r: any) => num(r.n_cases) },
                { key: "l", label: t("nx_last"), render: (r: any) => date(lang, r.last) }]} /> : <p className="note">{t("dg_none")}</p>}
            </section>
          )}
          {g.repeat !== null && show("repeat") && (
            <section className="stack dgblock c4" style={{ marginBottom: 18 }}>
              <div className="h3" style={{ marginBottom: 0 }}>{t("dg_repeat", { n: g.counts.repeat_cases })}</div>
              {g.repeat.rows.length ? <DataTable rows={g.repeat.rows as DRef[]} rowKey={(r) => r.case_id + (r.name || "")} onSelect={(r) => L.openCase(r.case_id)} label="repeat"
                cols={[...refCols, { key: "p", label: t("c_person"), render: (r) => r.name }]} /> : <p className="note">{t("dg_none")}</p>}
              <p className="note">{t("dg_joined", { n: g.counts.repeat_joined })}</p>
            </section>
          )}
          {g.pending !== null && show("pending") && (
            <section className="stack dgblock c3" style={{ marginBottom: 18 }}>
              <div className="h3" style={{ marginBottom: 0 }}>{t("dg_pending", { n: g.counts.pending_crossed })}</div>
              {g.pending.rows.length ? <DataTable rows={g.pending.rows as DRef[]} rowKey={(r) => r.case_id} onSelect={(r) => L.openCase(r.case_id)} label="pending"
                cols={[...refCols, { key: "m", label: t("dg_mark"), num: true, render: (r) => num(r.mark || 0) }, { key: "a", label: t("pd_age"), num: true, render: (r) => num(r.age_days || 0) }]} />
                : <p className="note">{t("dg_none")}</p>}
            </section>
          )}
        </>
      )}
    </Frame>
  );
}
