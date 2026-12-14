// The eight pattern pages. Each reads one existing scoped endpoint; the drawings are plain SVG (Plot.tsx), offline.
import type { Summary } from "../api";
import { APMap } from "../APMap";
import { date, num } from "../i18n";
import { FlowPlot, NetworkPlot, PointPlot, type Edge, type PlotStation } from "../Plot";
import { useApp } from "../state";
import { OffenceChip, offenceMark, pyF, pyRound, pyTitle, splitFirst, useRead } from "../ui";
import {
  CaseRefList, Chip, DataTable, Description, DetailEmpty, Facts, Frame, Loading, OpenCase, Split, Tiles, useListState, useRefCols, type Col, type Ref,
} from "./ListKit";

function useFrame(titleKey: string) {
  const { t } = useApp();
  const title = t(titleKey);
  const L = useListState(title);
  const onScope = (d: string | null, s: string | null) => L.set({ district: d, station: s });
  return { t, title, L, onScope };
}

function Legend({ offences }: { offences: string[] }) {
  return <div className="legend">{offences.map((o) => <OffenceChip key={o} o={o} />)}</div>;
}

// ------------------------------------------------------------------------------------------------ hotspots
type Cluster = { cluster_id: string; rank: number; offence: string; priority: number; n_cases: number; n_recent: number; lat: number; lon: number; stations: string[];
  districts: string[]; localities: string[]; case_ids: string[]; first?: string; last?: string; radius_km?: number };
export function Hotspots() {
  const { t, title, L, onScope } = useFrame("nav_hotspots");
  const { lang } = useApp();
  const off = L.get("off");
  const role = L.role;
  const sumScope = { station: role !== "SI" ? L.scope.station : null, district: role === "HQ" && !L.scope.station ? L.scope.district : null };
  const offs = useRead<Summary>("/register/summary", { group_by: "offence", ...sumScope });
  const h = useRead<{ clusters: Cluster[]; total: number }>("/hotspots/ranked", { offence: off });
  const sts = useRead<{ stations: PlotStation[] }>("/stations");
  const name = (code: string) => sts.data?.stations.find((s) => s.code === code)?.station || code;
  const stPt = (code: string) => { const s = sts.data?.stations.find((x) => x.code === code); return s && s.lat !== null && s.lon !== null ? { lat: s.lat, lon: s.lon } : undefined; };
  // As v2: the ranked list is the caller's; a district or station filter keeps the hotspots that touch it.
  const cl = (h.data?.clusters || []).filter((c) => role === "SI" || (L.scope.station ? c.stations.includes(L.scope.station) : !L.scope.district || c.districts.includes(L.scope.district)));
  const shown = cl.slice(0, 50);
  const selIdx = shown.findIndex((c) => c.cluster_id === L.get("sel"));
  const sel = selIdx >= 0 ? shown[selIdx] : null;
  const top = [...(offs.data?.rows || [])].sort((a, b) => b.cases - a.cases).slice(0, 8).map((r) => r.key);
  const plotStations = (sts.data?.stations || []).filter((s) => !L.scope.station || s.code === L.scope.station);
  type Row = Cluster & { i: number };
  const rows: Row[] = shown.map((c, i) => ({ ...c, i: i + 1 }));
  const cols: Col<Row>[] = [
    { key: "r", label: t("c_rank"), num: true, render: (c) => num(c.i) }, { key: "o", label: t("c_offence"), render: (c) => <OffenceChip o={c.offence} /> },
    { key: "s", label: t("c_station"), render: (c) => c.stations.map(name).join(", ") }, { key: "n", label: t("c_cases"), num: true, render: (c) => num(c.n_cases) },
    { key: "rc", label: t("c_recent"), num: true, render: (c) => num(c.n_recent) }, { key: "p", label: t("c_priority"), num: true, render: (c) => String(pyRound(c.priority, 1)) },
    { key: "l", label: t("c_locality"), render: (c) => c.localities.slice(0, 2).join(", ") },
  ];
  return (
    <Frame group="grp_patterns" title={title} sentence={t("s_hotspots")} line={t("hs_rule")} scope={L.scope} onScope={onScope} needsLists={false}
      howTo={[t("j_hs_how")]}
      filters={top.length > 0 && <>
        <Chip on={!off} label={t("all_offences")} onClick={() => L.set({ off: null })} />
        {top.map((o) => <button key={o} type="button" className="chip" aria-pressed={off === o} onClick={() => L.set({ off: o })}><OffenceChip o={o} /></button>)}
      </>}>
      {!h.data ? <Loading r={h} /> : (
        <>
          <Tiles tiles={[{ key: "b", label: t("t_hs_all"), value: num(cl.length) }, { key: "a", label: t("t_hs_shown"), value: num(shown.length) }]} />
          {!shown.length ? <p className="note">{t("no_hotspot")}</p> : (
            <>
              <div className="grid-2 eq">
                <section className="card panel">
                  <h2>{t("j_hs_map_title")}</h2>
                  <APMap label={t("j_hs_map_title")} height={460} stations={plotStations} selected={L.get("sel")} onPick={(id) => L.set({ sel: id }, true)}
                    focusDistricts={[...new Set(shown.flatMap((c) => c.districts))]}
                    points={shown.map((c, i) => { const [col, sym] = offenceMark(c.offence); return { id: c.cluster_id, lat: c.lat, lon: c.lon, size: c.n_cases, color: col, sym, inside: String(i + 1),
                      districts: c.districts, near: stPt(c.stations[0]),
                      title: `${i + 1}. ${c.offence} · ${c.n_cases} ${t("nr_cases")} · ${c.stations.map(name).join(", ")} · ${c.localities.slice(0, 2).join(", ")}` }; })}
                    renderPopup={(id) => { const i = shown.findIndex((c) => c.cluster_id === id); const c = shown[i]; if (!c) return null; return (
                      <>
                        <div className="pophead"><span className="poprank">{t("j_hs_rank", { r: i + 1 })}</span><OffenceChip o={c.offence} /></div>
                        <Facts rows={[
                          [t("c_cases"), num(c.n_cases)], [t("c_recent"), num(c.n_recent)], [t("c_priority"), String(pyRound(c.priority, 1))],
                          [t("c_station"), c.stations.map(name).join(", ")], [t("c_district"), c.districts.join(", ")],
                          [t("c_locality"), c.localities.slice(0, 3).map(pyTitle).join(" · ")],
                          ...(c.first ? [[t("j_hs_period"), `${date(lang, c.first)} – ${date(lang, c.last)}`] as [string, string]] : []),
                          ...(typeof c.radius_km === "number" && c.radius_km > 0 ? [[t("j_hs_spread"), t("j_hs_km", { k: String(pyRound(c.radius_km, 1)) })] as [string, string]] : []),
                        ]} />
                        <div className="rowbtns"><button type="button" className="btn primary" onClick={() => document.getElementById("hs-cases")?.scrollIntoView({ behavior: "smooth", block: "start" })}>
                          {t("j_hs_see_cases", { n: num(c.case_ids.length) })}</button></div>
                      </>); }}
                    legend={<Legend offences={[...new Set(shown.map((c) => c.offence))]} />} />
                </section>
                <section>
                  <div className="h3">{t("hs_table", { a: shown.length, b: cl.length })}</div>
                  <DataTable rows={rows} cols={cols} rowKey={(c) => c.cluster_id} selected={L.get("sel")} onSelect={(c) => L.set({ sel: c.cluster_id }, true)} label={title} />
                </section>
              </div>
              {sel && (
                <section id="hs-cases" className="card pad" style={{ marginBottom: 18, scrollMarginTop: 80 }}>
                  <CaseRefList ids={sel.case_ids} heading={t("hs_cases", { r: selIdx + 1, o: sel.offence, n: sel.case_ids.length })} onOpen={(id) => L.openCase(id)} />
                </section>
              )}
            </>
          )}
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ where next
type Area = { kind: string; rank: number; area: string; label: string; score: number; n_cases: number; n_90: number; n_prior_90: number; emerging: boolean; last: string;
  lat: number | null; lon: number | null; n_villages: number; stations: string[]; top_nature: string; case_ids: string[] };
type Hit = { hit: number; index: number; sd: number };
type Next = { rows: Area[]; areas: number; method: "decay" | "last3" | "all"; h: number; size_km: number | null; recently_risen: number; as_of: string;
  scores: { score?: Hit; last3?: Hit; all?: Hit; random?: number; emerging?: { flagged: number; busy: number } } };

function nextTest(t: (k: string, v?: Record<string, string | number>) => string, kind: string, d: Next): string {
  const sc = d.scores;
  if (!sc.score || !sc.last3 || !sc.all) return "";
  const shown = sc[{ decay: "score", last3: "last3", all: "all" }[d.method] as "score" | "last3" | "all"] as Hit;
  const other = d.method === "decay" ? Math.max(sc.last3.hit, sc.all.hit) : sc.score.hit;     // the best plain count, or the weighted ranking (as v2)
  const x = sc.random ? String(pyRound(shown.hit / sc.random)) : "—";
  return t(d.method === "decay" ? "nx_test" : "nx_test_count", { u: t("nx_u_" + kind), a: pyF(shown.hit), x, b: pyF(other), s: pyF(shown.sd) });
}

export function WhereNext() {
  const { t, title, L, onScope } = useFrame("pt_next");
  const { lang, status } = useApp();
  const kind: "village" | "cell" = L.get("kind") === "cell" ? "cell" : "village";     // villages first
  const v = useRead<Next>("/patterns/where-next", { ...L.scope, kind: "village", limit: 200 });
  const c = useRead<Next>("/patterns/where-next", { ...L.scope, kind: "cell", limit: 200 });
  const sts = useRead<{ stations: PlotStation[] }>("/stations");
  const d = kind === "village" ? v.data : c.data;
  const sel = d?.rows.find((r) => r.area === L.get("sel"));
  const drawing = !!status?.features_on.includes("next_drawing");
  const riseKey = kind === "village" ? "rv" : "rc";
  const only = L.get(riseKey) === "1";
  const cols: Col<Area>[] = [
    { key: "r", label: t("c_rank"), num: true, render: (r) => num(r.rank) },
    { key: "a", label: t("nx_area"), render: (r) => <>{pyTitle(r.label)}{r.emerging ? <span className="tag risen">{t("nx_risen")}</span> : null}</> },
    { key: "s", label: t("nx_score"), num: true, render: (r) => String(r.score) }, { key: "9", label: t("nx_90"), num: true, render: (r) => num(r.n_90) },
    { key: "n", label: t("nx_all"), num: true, render: (r) => num(r.n_cases) },
  ];
  const em = v.data?.scores.emerging;
  return (
    <Frame group="grp_patterns" title={title} sentence={t("s_next")} line={t("for_review")} features={["forecast"]} scope={L.scope} onScope={onScope}
      howTo={[v.data && t("nx_note", { d: date(lang, v.data.as_of) }), em && t("nx_risen_note", { a: pyF(em.flagged), b: pyF(em.busy) }), drawing && t("nx_draw_note")]}
      exportGroup="patterns" exportDefault={kind === "cell" ? "where_next_cells" : "where_next_villages"}
      filters={<div className="seg" role="group" aria-label={t("nx_area")}>
        <button type="button" aria-pressed={kind === "village"} onClick={() => L.set({ kind: null })} id="sw-village">{t("nx_village")}</button>
        <button type="button" aria-pressed={kind === "cell"} onClick={() => L.set({ kind: "cell" })} id="sw-cell">{c.data ? t("nx_cell", { k: pyF(c.data.size_km).replace(/\.0$/, "") }) : "…"}</button>
      </div>}>
      {!v.data || !c.data ? <Loading r={!v.data ? v : c} /> : (
        <>
          <Tiles tiles={[
            { key: "v", label: t("t_nx_v"), value: num(v.data.areas), active: kind === "village" && !only, onClick: () => L.set({ kind: null, rv: null }) },
            { key: "c", label: t("t_nx_c"), value: num(c.data.areas), active: kind === "cell" && !only, onClick: () => L.set({ kind: "cell", rc: null }) },
            { key: "rv", label: t("t_nx_rv"), value: num(v.data.recently_risen), active: kind === "village" && only, onClick: () => L.set({ kind: null, rv: "1" }) },
            { key: "rc", label: t("t_nx_rc"), value: num(c.data.recently_risen), active: kind === "cell" && only, onClick: () => L.set({ kind: "cell", rc: "1" }) },
          ]} />
          <section className="stack nexttable" data-kind={kind} style={{ marginBottom: 12 }}>
            <div className="h3" style={{ marginBottom: 0 }}>{kind === "village" ? t("nx_village") : t("nx_cell", { k: pyF(d!.size_km).replace(/\.0$/, "") })}</div>
            <p className="note">{d!.method === "decay" ? t("nx_m_decay", { h: d!.h }) : t("nx_m_" + d!.method)}</p>
            <p className="testline">{nextTest(t, kind, d!)}</p>
            <div><Chip on={only} label={t("nx_risen_only", { n: d!.recently_risen })} onClick={() => L.set({ [riseKey]: only ? null : "1" })} /></div>
          </section>
          <Split table={<DataTable rows={d!.rows.filter((r) => r.emerging || !only).slice(0, 100)} cols={cols} rowKey={(r) => r.area} selected={L.get("sel")}
            onSelect={(r) => L.set({ sel: r.area }, true)} label={kind} pageSize={25} />}
            detail={!sel ? <DetailEmpty /> : (
              <div className="stack">
                <div className="h3">{pyTitle(sel.label)}</div>
                <Facts rows={[[t("nx_score"), String(sel.score)], [t("nx_90"), num(sel.n_90)], [t("nx_prev90"), num(sel.n_prior_90)], [t("nx_risen"), sel.emerging ? t("yes") : t("ckl_no")],
                  [t("nx_all"), num(sel.n_cases)], [t("nx_last"), date(lang, sel.last)], [t("nx_main"), <OffenceChip o={sel.top_nature} />],
                  ...(kind === "cell" ? [[t("nx_nv"), num(sel.n_villages)] as [string, string]] : [])]} />
                <CaseRefList ids={sel.case_ids} heading={t("nx_cases_in", { a: pyTitle(sel.label) })} onOpen={(id) => L.openCase(id)} />
              </div>
            )} />
          {drawing && kind === "village" && (
            <section className="card panel" style={{ marginBottom: 18 }}>
              <h2>{t("nx_draw")}</h2>
              {(() => {
                const pts = v.data!.rows.slice(0, 20).filter((r) => r.lat && r.lon);
                if (!pts.length) return null;
                const la = pts.map((p) => p.lat as number), lo = pts.map((p) => p.lon as number), pad = 0.08;
                const near = (sts.data?.stations || []).filter((s) => s.lat !== null && s.lon !== null && (s.lat as number) >= Math.min(...la) - pad && (s.lat as number) <= Math.max(...la) + pad
                  && (s.lon as number) >= Math.min(...lo) - pad && (s.lon as number) <= Math.max(...lo) + pad);
                return <PointPlot label={t("nx_draw")} stations={near} selected={L.get("sel")} onPick={(id) => L.set({ sel: id }, true)} height={460}
                  points={pts.map((r) => ({ id: r.area, lat: r.lat as number, lon: r.lon as number, size: Math.max(r.n_90, 0.0001), color: "var(--bar)", sym: "●", inside: String(r.rank),
                    beside: pyTitle(r.label.split(",")[0]), title: `${r.rank}. ${pyTitle(r.label)} · ${t("nx_90")}: ${r.n_90} · ${t("nx_all")}: ${r.n_cases}` }))} />;
              })()}
            </section>
          )}
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ manufacturing belts
type Belt = { mandal_key: string; mandal: string; villages_3_or_more: number; villages: number; cases: number; wash_litres: number; stations: string[] };
type Vill = { village_key: string; village: string; mandal: string; cases: number; wash_litres: number; no_accused: number; first: string; last: string; case_ids: string[] };
export function Belts() {
  const { t, title, L, onScope } = useFrame("pt_belts");
  const { lang } = useApp();
  const d = useRead<{ belts: Belt[]; villages: Vill[]; window_end: string; persistence: { cases_2025: number | null; cases_2026: number | null; litres_2025: number | null; litres_2026: number | null } }>("/patterns/belts", L.scope);
  const sel = d.data?.villages.find((x) => x.village_key === L.get("sel"));
  const p = d.data?.persistence;
  const cols: Col<Vill>[] = [
    { key: "v", label: t("bl_village"), render: (x) => pyTitle(x.village) }, { key: "c", label: t("bl_cases"), num: true, render: (x) => num(x.cases) },
    { key: "l", label: t("bl_litres"), num: true, render: (x) => num(x.wash_litres) }, { key: "n", label: t("bl_noacc"), num: true, render: (x) => num(x.no_accused) },
    { key: "f", label: t("hb_first"), nowrap: true, render: (x) => date(lang, x.first) }, { key: "la", label: t("hb_last"), nowrap: true, render: (x) => date(lang, x.last) },
  ];
  return (
    <Frame group="grp_patterns" title={title} sentence={t("s_belts")} line={t("for_review")} features={["belts"]} scope={L.scope} onScope={onScope}
      howTo={[d.data && t("bl_note", { d: date(lang, d.data.window_end) })]} exportGroup="patterns" exportDefault="belts">
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[{ key: "b", label: t("t_bl_now"), value: num(d.data.belts.length) }, { key: "v", label: t("t_bl_villages"), value: num(d.data.villages.length) },
            ...(p && p.cases_2026 !== null ? [{ key: "c", label: t("t_bl_cases26"), value: pyF(p.cases_2026) + "%" }, { key: "l", label: t("t_bl_litres26"), value: pyF(p.litres_2026) + "%" }] : [])]} />
          {p && p.cases_2026 !== null && <div className="infonote" id="persist">{t("bl_persist", { a: pyF(p.cases_2025), b: pyF(p.cases_2026), c: pyF(p.litres_2025), d: pyF(p.litres_2026) })}</div>}
          <div className="h3">{t("bl_belts", { n: d.data.belts.length })}</div>
          {d.data.belts.length > 0 && (
            <div style={{ marginBottom: 18 }}>
              <DataTable rows={d.data.belts} rowKey={(b) => b.mandal_key} label={t("bl_belts", { n: d.data.belts.length })}
                cols={[{ key: "m", label: t("bl_mandal"), render: (b) => b.mandal }, { key: "v3", label: t("bl_v3"), num: true, render: (b) => num(b.villages_3_or_more) },
                  { key: "v", label: t("bl_v"), num: true, render: (b) => num(b.villages) }, { key: "c", label: t("bl_cases"), num: true, render: (b) => num(b.cases) },
                  { key: "l", label: t("bl_litres"), num: true, render: (b) => num(b.wash_litres) }, { key: "s", label: t("c_station"), render: (b) => b.stations.join(", ") }]} />
            </div>
          )}
          <div className="h3">{t("bl_villages", { d: date(lang, d.data.window_end) })}</div>
          <Split table={<DataTable rows={d.data.villages} cols={cols} rowKey={(x) => x.village_key} selected={L.get("sel")} onSelect={(x) => L.set({ sel: x.village_key }, true)} label={title} />}
            detail={!sel ? <DetailEmpty /> : <CaseRefList ids={sel.case_ids} heading={t("nx_cases_in", { a: pyTitle(sel.village) })} onOpen={(id) => L.openCase(id)} />} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ movement
type FlowRow = { from_key: string; to_key: string; from: string; to: string; entries: number; cases: string[]; top_nature: string; from_pt: [number, number] | null; to_pt: [number, number] | null };
export function Movement() {
  const { t, title, L, onScope } = useFrame("pt_movement");
  const d = useRead<{ flows: FlowRow[]; entries: number; moved: number; moved_pct: number | null; min_flow: number }>("/patterns/movement", L.scope);
  const key = (f: FlowRow) => `${f.from_key}>${f.to_key}`;
  const flows = (d.data?.flows || []).filter((f) => f.entries >= (d.data?.min_flow ?? 5));       // never under 5, here too
  const sel = flows.find((f) => key(f) === L.get("sel"));
  return (
    <Frame group="grp_patterns" title={title} sentence={t("s_movement")} line={t("for_review")} features={["movement"]} scope={L.scope} onScope={onScope}
      howTo={[d.data && t("mv_note", { k: d.data.min_flow }), t("mv_draw")]} exportGroup="patterns" exportDefault="movement">
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[{ key: "n", label: t("t_mv_entries"), value: num(d.data.entries) },
            { key: "m", label: t("t_mv_moved"), value: `${num(d.data.moved)} (${d.data.moved_pct === null ? "—" : pyF(d.data.moved_pct)}%)` },
            { key: "f", label: t("t_mv_flows"), value: num(flows.length) }]} />
          <div className="stack" style={{ marginBottom: 18 }}>
            <section>
              <DataTable rows={flows} rowKey={key} selected={L.get("sel")} onSelect={(f) => L.set({ sel: key(f) }, true)} label={title}
                cols={[{ key: "f", label: t("mv_from"), render: (f) => f.from }, { key: "t", label: t("mv_to"), render: (f) => f.to },
                  { key: "n", label: t("mv_n"), num: true, render: (f) => num(f.entries) }, { key: "o", label: t("nx_main"), render: (f) => <OffenceChip o={f.top_nature} /> }]} />
            </section>
            {flows.some((f) => f.from_pt && f.to_pt) ? <section className="card panel">
              <FlowPlot label={title} selected={L.get("sel")} onPick={(k) => L.set({ sel: k }, true)}
                flows={flows.map((f) => ({ key: key(f), from: f.from, to: f.to, from_pt: f.from_pt, to_pt: f.to_pt, entries: f.entries, title: `${t("flow_lbl", { a: f.from, b: f.to })}: ${f.entries}` }))} />
            </section> : flows.length > 0 ? <p className="note" id="mv-nodraw">{t("mv_none")}</p> : null}
          </div>
          {sel && <section className="card pad" style={{ margin: "18px 0" }}><CaseRefList ids={sel.cases} heading={t("flow_lbl", { a: sel.from, b: sel.to })} onOpen={(id) => L.openCase(id)} /></section>}
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ co-accused groups
type Grp = { network_id: string; size: number; n_visible: number; visible_districts: (string | null)[]; members_preview: string[] };
type Net = { network_id: string; size: number; visible_members: { person_id: string; name: string }[]; links: Edge[]; leads: Edge[] };
export function Groups() {
  const { t, title, L, onScope } = useFrame("pt_groups");
  const d = useRead<{ rows: Grp[] }>("/patterns/groups");
  const sel = d.data?.rows.find((g) => g.network_id === L.get("sel"));
  const net = useRead<Net>(sel ? `/networks/${encodeURIComponent(sel.network_id)}` : null);
  const ids = net.data ? [...new Set([...net.data.links, ...net.data.leads].flatMap((e) => e.cases))].sort() : [];
  const hidden = sel && net.data ? sel.size - net.data.visible_members.length : 0;
  return (
    <Frame group="grp_patterns" title={title} sentence={t("s_groups")} line={splitFirst(t("gp_note"))[0]} features={["groups"]} scope={L.scope} onScope={onScope}
      howTo={[t("gp_note"), t("gp_draw")]} exportGroup="patterns" exportDefault="groups">
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[{ key: "n", label: t("t_gp"), value: num(d.data.rows.length) }]} />
          <Split table={<DataTable rows={d.data.rows} rowKey={(g) => g.network_id} selected={L.get("sel")} onSelect={(g) => L.set({ sel: g.network_id }, true)} label={title}
            cols={[{ key: "g", label: t("gp_id"), render: (g) => g.network_id }, { key: "s", label: t("gp_size"), num: true, render: (g) => num(g.size) },
              { key: "v", label: t("gp_vis"), num: true, render: (g) => num(g.n_visible) }, { key: "d", label: t("c_district"), render: (g) => g.visible_districts.filter(Boolean).join(", ") },
              { key: "m", label: t("gp_members"), render: (g) => g.members_preview.join("; ") }]} />}
            detail={!sel ? <DetailEmpty /> : !net.data ? <Loading r={net} /> : (
              <div className="stack">
                <div className="h3">{t("network_title", { g: sel.network_id })}</div>
                <NetworkPlot label={t("network_title", { g: sel.network_id })} members={net.data.visible_members} edges={[...net.data.links, ...net.data.leads]} />
                {hidden > 0 && <p className="note" id="gp-hidden">{t("gp_hidden", { n: hidden })}</p>}
                <CaseRefList ids={ids} heading={t("gp_cases")} onOpen={(id) => L.openCase(id)} />
              </div>
            )} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ brand and hazard words
type WName = { name: string; cases: number; y2025: number; y2026: number; stations: number | string };
type WRow = Ref & { name: string; spans: [number, number][] };
type Words = { rows: WRow[]; names: WName[]; cases: number; hand_check: { read?: number; right?: number } };
export function WordsPage() {
  const { t, title, L, onScope } = useFrame("pt_words");
  const { status } = useApp();
  const on = (k: string) => !!status?.features_on.includes(k);
  const kinds = (["brand", "hazard", "source"] as const).filter(on);
  const kind = (kinds as readonly string[]).includes(L.get("kind") || "") ? (L.get("kind") as string) : kinds[0];
  const b = useRead<Words>(on("brand") ? "/patterns/words/brand" : null, L.scope);
  const h = useRead<Words>(on("hazard") ? "/patterns/words/hazard" : null, L.scope);
  const s = useRead<Words>(on("source") ? "/patterns/words/source" : null, L.scope);
  const d = kind === "brand" ? b : kind === "hazard" ? h : s;
  const word = d.data?.names.find((n) => n.name === L.get("sel"));
  const cases = word ? d.data!.rows.filter((r) => r.name === word.name) : [];
  const one = cases.find((r) => r.case_id === L.get("sub"));
  const cols = useRefCols<WRow>();
  const hb = b.data?.hand_check || {}, hh = h.data?.hand_check || {};
  return (
    <Frame group="grp_patterns" title={title} sentence={t("s_words")} line={t("for_review")} features={["brand", "hazard", "source"]} scope={L.scope} onScope={onScope}
      howTo={[t("wd_note", { b: hb.right ?? "—", bn: hb.read ?? "—", h: hh.right ?? "—", hn: hh.read ?? "—" }) + (on("source") ? "" : " " + t("wd_source_off"))]}
      exportGroup="patterns" exportDefault={kind === "hazard" ? "hazard_words" : "brand_words"}
      filters={kinds.length > 1 && kinds.map((k) => <Chip key={k} on={kind === k} label={t("wd_" + k)} onClick={() => L.set({ kind: k })} />)}>
      <Tiles tiles={[
        ...(on("brand") && b.data ? [{ key: "b", label: t("t_wd_brand"), value: num(b.data.cases), active: kind === "brand", onClick: () => L.set({ kind: "brand" }) }] : []),
        ...(on("hazard") && h.data ? [{ key: "h", label: t("t_wd_hazard"), value: num(h.data.cases), active: kind === "hazard", onClick: () => L.set({ kind: "hazard" }) }] : []),
      ]} />
      {!d.data ? <Loading r={d} /> : (
        <>
          <div className="h3">{t("wd_cases", { k: t("wd_" + kind).toLowerCase(), n: num(d.data.cases) })}</div>
          <Split table={<DataTable rows={d.data.names} rowKey={(n) => n.name} selected={L.get("sel")} onSelect={(n) => L.set({ sel: n.name }, false)} label={title}
            cols={[{ key: "w", label: t("wd_name"), render: (n) => n.name }, { key: "c", label: t("h_cases"), num: true, render: (n) => num(n.cases) },
              { key: "a", label: "2025", num: true, render: (n) => num(n.y2025) }, { key: "b", label: "2026", num: true, render: (n) => num(n.y2026) },
              { key: "s", label: t("wd_st"), render: (n) => String(n.stations) }]} />}
            detail={!word ? <p className="note">{t("wd_pick")}</p> : (
              <div className="stack">
                <div className="h3">{t("wd_cases_of", { w: word.name })}</div>
                <DataTable rows={cases} cols={cols} rowKey={(r) => r.case_id} selected={L.get("sub")} onSelect={(r) => L.set({ sub: r.case_id }, true)} pageSize={10} />
                {one && (
                  <>
                    {kind !== "brand" && <Description caseId={one.case_id} spans={one.spans} />}
                    <div><OpenCase caseId={one.case_id} onOpen={() => L.openCase(one.case_id)} /></div>
                  </>
                )}
              </div>
            )} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ detecting units (HQ only)
type Unit = { unit: string; nature: string; cases: number; median_litres: number; with_arrest_pct: number; with_vehicle_pct: number; no_accused_pct: number };
export function Units() {
  const { t, title, L, onScope } = useFrame("pt_units");
  const hq = L.role === "HQ";
  const d = useRead<{ rows: Unit[] }>(hq ? "/patterns/unit-yield" : null, L.scope);
  const allTypes = L.get("types") !== "1";          // v2 default: "All offence types" rows only
  const rows = (d.data?.rows || []).filter((r) => r.nature === "All offence types" || !allTypes);
  return (
    <Frame group="grp_patterns" title={title} sentence={t("s_units")} line={splitFirst(t("un_note"))[0]} features={["units"]} scope={L.scope} onScope={onScope}
      howTo={[t("un_note")]} exportGroup={hq ? "patterns" : undefined} exportDefault="unit_yield"
      filters={hq && <Chip on={allTypes} label={t("un_alltypes")} onClick={() => L.set({ types: allTypes ? "1" : null })} />}>
      {!hq ? <div className="infonote" id="un-hq">{t("un_hq")}</div> : !d.data ? <Loading r={d} /> : (
        <DataTable rows={rows} rowKey={(r) => r.unit + "|" + r.nature} label={title}
          cols={[{ key: "u", label: t("un_unit"), render: (r) => r.unit }, { key: "o", label: t("c_offence"), render: (r) => r.nature === "All offence types" ? r.nature : <OffenceChip o={r.nature} /> },
            { key: "c", label: t("h_cases"), num: true, render: (r) => num(r.cases) }, { key: "m", label: t("un_med"), num: true, render: (r) => String(r.median_litres) },
            { key: "a", label: t("un_arrest"), num: true, render: (r) => String(r.with_arrest_pct) }, { key: "v", label: t("un_veh"), num: true, render: (r) => String(r.with_vehicle_pct) },
            { key: "n", label: t("un_noacc"), num: true, render: (r) => String(r.no_accused_pct) }]} />
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ spike alerts
type Cur = { station_code: string; station: string; nature: string; as_of: string; observed: number; expected: number };
type Start = { station_code: string; station: string; nature: string; date: string; observed: number; expected: number; next_28_days: number; stayed_above: boolean };
export function Spikes() {
  const { t, title, L, onScope } = useFrame("pt_spikes");
  const { lang } = useApp();
  const d = useRead<{ current: Cur[]; starts: Start[]; window: number; base: number }>("/patterns/spikes", L.scope);
  const view = L.get("view");                     // now | hist | null (both)
  const sel = L.get("sel") || "";
  const [which, ...rest] = sel.split("|");
  const [code, nature, end] = rest;
  const cases = useRead<{ cases: Ref[] }>(sel ? "/patterns/spikes/cases" : null, { station: code, nature, end });
  const kNow = (r: Cur) => `now|${r.station_code}|${r.nature}|${r.as_of}`, kHist = (r: Start) => `hist|${r.station_code}|${r.nature}|${r.date}`;
  const exp = (x: number) => String(x);
  return (
    <Frame group="grp_patterns" title={title} sentence={t("s_spikes")} line={t("for_review")} features={["spikes"]} scope={L.scope} onScope={onScope}
      howTo={[d.data && t("sp_note", { w: d.data.window, b: d.data.base })]} exportGroup="patterns" exportDefault={view === "hist" ? "spike_starts" : "spikes_now"}>
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[
            { key: "now", label: t("t_sp_now"), value: num(d.data.current.length), active: view === "now", onClick: () => L.set({ view: view === "now" ? null : "now" }) },
            { key: "hist", label: t("t_sp_hist"), value: num(d.data.starts.length), active: view === "hist", onClick: () => L.set({ view: view === "hist" ? null : "hist" }) },
          ]} />
          <Split table={
            <div className="stack">
              {view !== "hist" && (
                <section className="stack">
                  <div className="h3" style={{ marginBottom: 0 }}>{t("sp_now", { d: d.data.current.length ? date(lang, d.data.current[0].as_of) : "—", n: d.data.current.length })}</div>
                  <DataTable rows={d.data.current} rowKey={kNow} selected={which === "now" ? sel : null} onSelect={(r) => L.set({ sel: kNow(r) }, true)} label={t("t_sp_now")}
                    cols={[{ key: "s", label: t("c_station"), render: (r) => r.station }, { key: "o", label: t("c_offence"), render: (r) => <OffenceChip o={r.nature} /> },
                      { key: "n", label: t("sp_obs"), num: true, render: (r) => num(r.observed) }, { key: "e", label: t("sp_exp"), num: true, render: (r) => exp(r.expected) }]} />
                </section>
              )}
              {view !== "now" && (
                <section className="stack">
                  <div className="h3" style={{ marginBottom: 0 }}>{t("sp_hist", { n: d.data.starts.length })}</div>
                  <DataTable rows={d.data.starts} rowKey={kHist} selected={which === "hist" ? sel : null} onSelect={(r) => L.set({ sel: kHist(r) }, true)} label={t("t_sp_hist")}
                    cols={[{ key: "w", label: t("sp_week"), nowrap: true, render: (r) => date(lang, r.date) }, { key: "s", label: t("c_station"), render: (r) => r.station },
                      { key: "o", label: t("c_offence"), render: (r) => <OffenceChip o={r.nature} /> }, { key: "n", label: t("sp_obs"), num: true, render: (r) => num(r.observed) },
                      { key: "e", label: t("sp_exp"), num: true, render: (r) => exp(r.expected) }, { key: "x", label: t("sp_next"), num: true, render: (r) => num(r.next_28_days) }]} />
                </section>
              )}
            </div>}
            detail={!sel ? <DetailEmpty /> : !cases.data ? <Loading r={cases} /> : (
              <div className="stack">
                <div className="h3">{t("sp_cases")}</div>
                <span className="note">{code && (d.data.current.find((r) => r.station_code === code)?.station || d.data.starts.find((r) => r.station_code === code)?.station)} · {nature} · {date(lang, end)}</span>
                <CaseRefList ids={cases.data.cases.map((x) => x.case_id)} heading="" onOpen={(id) => L.openCase(id)} />
              </div>
            )} />
        </>
      )}
    </Frame>
  );
}
