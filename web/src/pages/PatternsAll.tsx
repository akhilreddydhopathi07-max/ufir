// Every pattern on one page: where it happens (hotspots), where next and the manufacturing belts, how people move, who acts
// together (co-accused groups), brand and hazard words, spike alerts and, for HQ, detecting units. A four-step path on top says
// which card answers which question. Each card reads the same scoped endpoint as its own page (unchanged) and writes nothing.
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Icon } from "../Icon";
import { num } from "../i18n";
import { APMap } from "../APMap";
import type { PlotStation } from "../Plot";
import { useApp } from "../state";
import { offenceMark, pyTitle, useRead, type Loaded } from "../ui";
import { Frame, useListState } from "./ListKit";

/* eslint-disable @typescript-eslint/no-explicit-any */
function Card({ id, hue, icon, title, big, unit, read, children, to, more }: {
  id: string; hue: string; icon: string; title: string; big?: number | null; unit?: string; read: Loaded<any> | null; children?: ReactNode; to: string; more?: ReactNode;
}) {
  const { t } = useApp();
  return (
    <section className={"card pcard " + hue} id={id} aria-labelledby={id + "-h"}>
      <h2 id={id + "-h"}><span className="bubble-ic" aria-hidden="true"><Icon name={icon} size={20} /></span>{title}</h2>
      {read && read.off ? <p className="note">{t("switched_off")}</p> : read && !read.data ? <p className="note">{read.failed ? t("load_failed") : read.restricted ? t("restricted") : t("loading")}</p> : (
        <>
          {big !== undefined && big !== null && <div className="big">{num(big)}<small>{unit}</small></div>}
          {children}
        </>
      )}
      <div className="acts">
        <Link className="btn primary" to={to}>{t("j_open_full")} <Icon name="arrow" size={18} /></Link>
        {more}
      </div>
    </section>
  );
}

export default function PatternsAll() {
  const { t, status, session } = useApp();
  const title = t("j_patterns_title");
  const L = useListState(title);
  const sc = L.scope;
  const on = (f: string) => !!status?.ok && status.features_on.includes(f);
  const role = session?.role;
  const q = new URLSearchParams({ ...(sc.station ? { station: sc.station } : {}), ...(sc.district ? { district: sc.district } : {}) }).toString();
  const go = (path: string, extra?: Record<string, string>) => {
    const p = new URLSearchParams(q);
    for (const [k, v] of Object.entries(extra || {})) p.set(k, v);
    return path + (p.toString() ? "?" + p.toString() : "");
  };
  const hs = useRead<any>("/hotspots/ranked");
  const sts = useRead<{ stations: PlotStation[] }>("/stations");
  const nx = useRead<any>(on("forecast") ? "/patterns/where-next" : null, { ...sc, kind: "village", limit: 5 });
  const bl = useRead<any>(on("belts") ? "/patterns/belts" : null, sc);
  const mv = useRead<any>(on("movement") ? "/patterns/movement" : null, sc);
  const gr = useRead<any>(on("groups") ? "/patterns/groups" : null);
  const br = useRead<any>(on("brand") ? "/patterns/words/brand" : null, sc);
  const hz = useRead<any>(on("hazard") ? "/patterns/words/hazard" : null, sc);
  const sp = useRead<any>(on("spikes") ? "/patterns/spikes" : null, sc);
  const un = useRead<any>(on("units") && role === "HQ" ? "/patterns/unit-yield" : null, sc);

  const clusters = (hs.data?.clusters || []).filter((c: any) => role === "SI" || (sc.station ? c.stations.includes(sc.station) : !sc.district || c.districts.includes(sc.district)));
  const top = clusters.slice(0, 5);
  const plotStations = (sts.data?.stations || []).filter((s) => !sc.station || s.code === sc.station);
  const flows = [...(mv.data?.flows || [])].sort((a: any, b: any) => b.entries - a.entries).slice(0, 5);
  const units = (un.data?.rows || []).filter((r: any) => r.nature === "All offence types").slice(0, 5);
  const steps = [
    { hue: "c3", to: "#hotspots", head: t("j_step1"), text: t("j_step1_d") },
    { hue: "c5", to: "#where-next", head: t("j_step2"), text: t("j_step2_d") },
    { hue: "c4", to: "#groups", head: t("j_step3"), text: t("j_step3_d") },
    { hue: "c6", to: "#spikes", head: t("j_step4"), text: t("j_step4_d") },
  ];
  return (
    <Frame group="grp_patterns" title={title} sentence={t("j_patterns_sentence")} line={t("for_review")} scope={sc} onScope={(d, s) => L.set({ district: d, station: s })} needsLists={false}
      howTo={[t("j_patterns_how")]} exportGroup="patterns">
      <nav className="pathway" aria-label={t("j_pathway")}>
        {steps.map((s) => <a key={s.to} href={s.to} className={"pstep " + s.hue}><b>{s.head}</b>{s.text}</a>)}
      </nav>
      <div className="pgrid">
        <Card id="hotspots" hue="c3" icon="target" title={t("nav_hotspots")} big={hs.data ? clusters.length : null} unit={t("j_u_hotspots")} read={hs} to={go("/patterns/hotspots")}>
          {top.length > 0 && plotStations.length > 0 && (
            <APMap label={t("j_hs_map_title")} height={300} stations={plotStations}
              points={top.map((c: any, i: number) => { const [col, sym] = offenceMark(c.offence); const s0 = plotStations.find((s) => s.code === c.stations[0]); return { id: c.cluster_id, lat: c.lat, lon: c.lon, size: c.n_cases, color: col, sym, inside: String(i + 1),
                districts: c.districts, near: s0 && s0.lat !== null && s0.lon !== null ? { lat: s0.lat, lon: s0.lon } : undefined,
                title: `${i + 1}. ${c.offence} · ${c.n_cases} ${t("nr_cases")}` }; })}
              renderPopup={(id) => { const i = top.findIndex((c: any) => c.cluster_id === id); const c: any = top[i]; if (!c) return null; return (
                <>
                  <div className="pophead"><span className="poprank">{t("j_hs_rank", { r: i + 1 })}</span><b>{c.offence}</b></div>
                  <p>{num(c.n_cases)} {t("nr_cases")}, {num(c.n_recent)} {t("j_recent")} · {c.localities.slice(0, 2).map(pyTitle).join(", ")}</p>
                  <div className="rowbtns"><Link className="btn primary" to={go("/patterns/hotspots", { sel: c.cluster_id })}>{t("j_hs_open")}</Link></div>
                </>); }} />
          )}
          <ol>{top.map((c: any) => <li key={c.cluster_id}><Link to={go("/patterns/hotspots", { sel: c.cluster_id })}>{c.offence}</Link> · {num(c.n_cases)} {t("nr_cases")}, {num(c.n_recent)} {t("j_recent")} · {c.localities.slice(0, 2).map(pyTitle).join(", ")}</li>)}</ol>
        </Card>
        {on("forecast") && (
          <Card id="where-next" hue="c5" icon="compass" title={t("pt_next")} big={nx.data ? nx.data.recently_risen : null} unit={t("j_u_risen")} read={nx} to={go("/patterns/where-next")}>
            <ol>{(nx.data?.rows || []).map((r: any) => <li key={r.area}><Link to={go("/patterns/where-next", { sel: r.area })}>{pyTitle(r.label)}</Link> · {num(r.n_90)} {t("j_in_90")}{r.emerging ? " · ▲ " + t("j_emerging") : ""}</li>)}</ol>
          </Card>
        )}
        {on("belts") && (
          <Card id="belts" hue="c2" icon="layers" title={t("pt_belts")} big={bl.data ? bl.data.belts.length : null} unit={t("j_u_belts")} read={bl} to={go("/patterns/belts")}>
            <ol>{(bl.data?.belts || []).slice(0, 5).map((b: any) => <li key={b.mandal_key}><b>{b.mandal}</b> · {num(b.villages_3_or_more)} {t("j_villages3")} · {num(b.cases)} {t("nr_cases")} · {num(b.wash_litres)} L</li>)}</ol>
          </Card>
        )}
        {on("movement") && (
          <Card id="movement" hue="c8" icon="route" title={t("pt_movement")} big={mv.data ? mv.data.moved : null} unit={mv.data?.moved_pct !== null && mv.data ? t("j_u_moved", { p: mv.data.moved_pct }) : ""} read={mv} to={go("/patterns/movement")}>
            <ol>{flows.map((f: any) => <li key={f.from_key + f.to_key}>{f.from} → {f.to} · {num(f.entries)} {t("j_entries")}</li>)}</ol>
          </Card>
        )}
        {on("groups") && (
          <Card id="groups" hue="c4" icon="group" title={t("pt_groups")} big={gr.data ? gr.data.rows.length : null} unit={t("j_u_groups")} read={gr} to="/patterns/groups">
            <ol>{(gr.data?.rows || []).slice(0, 5).map((g: any) => <li key={g.network_id}><Link to={"/patterns/groups?sel=" + encodeURIComponent(g.network_id)}>{g.network_id}</Link> · {num(g.size)} {t("j_members")} · {(g.visible_districts || []).join(", ")}</li>)}</ol>
            <p className="note">{t("j_groups_note")}</p>
          </Card>
        )}
        {(on("brand") || on("hazard")) && (
          <Card id="words" hue="c7" icon="tag" title={t("pt_words")} big={br.data ? br.data.cases : hz.data ? hz.data.cases : null} unit={t("j_u_words")} read={on("brand") ? br : hz} to={go("/patterns/words")}>
            {br.data && <><b>{t("j_brands")}</b><ol>{br.data.names.slice(0, 5).map((n: any) => <li key={n.name}>{n.name} · {num(n.cases)} {t("nr_cases")} ({n.y2025} → {n.y2026})</li>)}</ol></>}
            {hz.data && <><b>{t("j_hazards")}</b><ol>{hz.data.names.slice(0, 5).map((n: any) => <li key={n.name}>{n.name} · {num(n.cases)} {t("nr_cases")}</li>)}</ol>{hz.data.names.length === 0 && <p className="note">{t("rows_none")}</p>}</>}
          </Card>
        )}
        {on("spikes") && (
          <Card id="spikes" hue="c6" icon="bell" title={t("pt_spikes")} big={sp.data ? sp.data.current.length : null} unit={t("nr_alerts")} read={sp} to={go("/patterns/spikes")}
            more={<Link className="btn" to={go("/review")}>{t("j_queue_all")}</Link>}>
            <ol>{(sp.data?.current || []).map((a: any) => <li key={a.station_code + a.nature}><b>{a.station}</b> · {a.nature} · {num(a.observed)} {t("j_vs")} {a.expected} {t("j_expected")}</li>)}</ol>
            {sp.data && sp.data.current.length === 0 && <p className="note">{t("j_no_alerts")}</p>}
            <p className="note">{t("j_spike_next")}</p>
          </Card>
        )}
        {on("units") && role === "HQ" && (
          <Card id="units" hue="c1" icon="badge" title={t("pt_units")} big={un.data ? units.length : null} unit={t("j_u_units")} read={un} to={go("/patterns/units")}>
            <ol>{units.map((u: any) => <li key={u.unit}><b>{u.unit}</b> · {num(u.cases)} {t("nr_cases")} · {u.with_arrest_pct}% {t("j_with_arrest")}</li>)}</ol>
          </Card>
        )}
      </div>
    </Frame>
  );
}
