// The eight review lists. Each reads one existing scoped endpoint; the figures on the tiles are the ones v2 prints in its bold
// sentences, and every caveat v2 shows is either the one visible line or, word for word, under "How to read this".
import { useApp } from "../state";
import { date, num } from "../i18n";
import { OffenceChip, pyF, pyRound, splitFirst, useRead } from "../ui";
import {
  CaseRefList, Chip, DataTable, Description, DetailEmpty, Facts, Frame, Loading, OpenCase, Split, Tiles, useListState, useRefCols, type Col, type Ref,
} from "./ListKit";

type Notes = { leads: { overall: number; overall_regulars: number; reachable: number; reachable_regulars: number } | Record<string, never>; substance_check: { real_difference?: number; misreading?: number } };

function useFrame(titleKey: string) {
  const { t } = useApp();
  const title = t(titleKey);
  const L = useListState(title);
  const onScope = (d: string | null, s: string | null) => L.set({ district: d, station: s });
  return { t, title, L, onScope };
}

// ------------------------------------------------------------------------------------------------ pending arrests
type PRow = Ref & { age_days: number; band: string; n_named: number; n_placeholder: number; placeholder_only: boolean };
export function Pending() {
  const { t, title, L, onScope } = useFrame("ck_pending");
  const { lang } = useApp();
  const d = useRead<{ rows: PRow[]; bands: Record<string, { named: number; placeholder_only: number }>; as_of: string }>("/review/pending-arrests", L.scope);
  const f = L.get("f");                              // ph | old | null
  const withPh = L.get("ph") === "1";                // v2 default: placeholder-ID cases hidden
  const band = L.get("band");
  const cols = useRefCols<PRow>();
  const bandName = (b: string) => (b === "over 365" ? t("pd_over") : b);
  const head = (
    <Frame group="grp_review" title={title} sentence={t("s_pending")} line={t("pd_note")} features={["pending"]} scope={L.scope} onScope={onScope}
      howTo={[t("pd_note"), t("pd_ph_note")]} exportGroup="checks" exportDefault="pending"
      filters={<>
        <Chip on={withPh} label={t("pd_show_ph")} onClick={() => L.set({ ph: withPh ? null : "1", f: null })} />
        <label className="sr" htmlFor="f-band">{t("pd_band")}</label>
        <select id="f-band" className="select" value={band || ""} onChange={(e) => L.set({ band: e.target.value || null, f: null })}>
          <option value="">{t("pd_all")}</option>
          {Object.keys(d.data?.bands || {}).map((b) => <option key={b} value={b}>{bandName(b)}</option>)}
        </select>
      </>}>
      {!d.data ? <Loading r={d} /> : <PendingBody />}
    </Frame>
  );
  function PendingBody() {
    const p = d.data!;
    const nAll = p.rows.length, nPh = p.rows.filter((r) => r.placeholder_only).length;
    const old = p.bands["over 365"] ? p.bands["over 365"].named + p.bands["over 365"].placeholder_only : 0;
    const rows = p.rows.filter((r) => f === "ph" ? r.placeholder_only : f === "old" ? r.band === "over 365" && (withPh || !r.placeholder_only)
      : (withPh || !r.placeholder_only) && (!band || r.band === band));
    const sel = p.rows.find((r) => r.case_id === L.get("sel"));
    const all: Col<PRow>[] = [...cols, { key: "age", label: t("pd_age"), num: true, render: (r) => num(r.age_days) },
      { key: "n", label: t("pd_n"), num: true, render: (r) => num(r.n_named) }, { key: "ph", label: t("pd_nph"), num: true, render: (r) => num(r.n_placeholder) }];
    return (
      <>
        <Tiles tiles={[
          { key: "all", label: t("t_pending_all"), value: num(nAll), active: !f && withPh && !band, onClick: () => L.set({ f: null, ph: "1", band: null }) },
          { key: "ph", label: t("t_pending_ph"), value: num(nPh), active: f === "ph", onClick: () => L.set({ f: "ph", band: null }) },
          { key: "named", label: t("t_pending_named"), value: num(nAll - nPh), active: !f && !withPh && !band, onClick: () => L.set({ f: null, ph: null, band: null }) },
          { key: "old", label: t("h_pending_365"), value: num(old), active: f === "old", onClick: () => L.set({ f: "old", band: null }) },
        ]} />
        <div className="card pad bandcard">
          <div className="h3">{t("pd_bands_head")}</div>
          <table className="t compact" id="bands">
            <thead><tr><th>{t("pd_band")}</th><th className="num">{t("pd_named")}</th><th className="num">{t("pd_ph")}</th></tr></thead>
            <tbody>{Object.entries(p.bands).map(([b, v]) => <tr key={b}><td>{bandName(b)}</td><td className="num">{num(v.named)}</td><td className="num">{num(v.placeholder_only)}</td></tr>)}</tbody>
          </table>
        </div>
        <Split table={<DataTable rows={rows} cols={all} rowKey={(r) => r.case_id} selected={L.get("sel")} onSelect={(r) => L.set({ sel: r.case_id }, true)} label={title} />}
          detail={sel ? (
            <div className="stack">
              <div className="h3">{t("c_crno")} {sel.cr_no}</div>
              <Facts rows={[[t("c_station"), `${sel.station}, ${sel.district}`], [t("c_date"), date(lang, sel.date)], [t("c_offence"), <OffenceChip o={sel.nature} />],
                [t("pd_age"), num(sel.age_days)], [t("pd_band"), bandName(sel.band)], [t("pd_n"), num(sel.n_named)], [t("pd_nph"), num(sel.n_placeholder)]]} />
              <div><OpenCase caseId={sel.case_id} onOpen={() => L.openCase(sel.case_id)} /></div>
            </div>
          ) : <DetailEmpty />} />
      </>
    );
  }
  return head;
}

// ------------------------------------------------------------------------------------------------ no named accused
type LRow = Ref & { n_leads: number };
type Lead = { rank: number; person_id: string; name: string; n_cases: number; last_date: string; min_km: number; cases: string[] };
export function NoAccused() {
  const { t, title, L, onScope } = useFrame("nav_no_accused");
  const { lang } = useApp();
  const d = useRead<{ rows: LRow[]; with_lead: number; d_km: number; t_days: number }>("/review/no-accused", L.scope);
  const notes = useRead<Notes>("/review/notes");
  const only = L.get("all") !== "1";                // v2 default: only cases with a lead
  const cols = useRefCols<LRow>();
  const sel = d.data?.rows.find((r) => r.case_id === L.get("sel"));
  const leads = useRead<{ rows: Lead[] }>(sel ? `/cases/${encodeURIComponent(sel.case_id)}/leads` : null);
  const lead = leads.data?.rows.find((x) => x.person_id === L.get("sub"));
  const note = d.data ? t("ld_note", { d: String(d.data.d_km), t: d.data.t_days }) : "";
  const sc = notes.data?.leads as Notes["leads"] & { overall?: number };
  return (
    <Frame group="grp_review" title={title} sentence={t("s_leads")} line={splitFirst(t("ld_note", { d: "", t: "" }))[0]} features={["leads"]} scope={L.scope} onScope={onScope}
      howTo={[note && `${note} ${t("pseudo").charAt(0).toUpperCase()}${t("pseudo").slice(1)}.`]} exportGroup="checks" exportDefault="no_accused"
      filters={<Chip on={only} label={t("ld_only")} onClick={() => L.set({ all: only ? "1" : null })} />}>
      {sc && sc.overall !== undefined && <div className="infonote">{t("ld_reach", { a: pyF(sc.overall), b: pyF(sc.overall_regulars), c: pyF(sc.reachable), d: pyF(sc.reachable_regulars) })}</div>}
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[
            { key: "all", label: t("t_leads_all"), value: num(d.data.rows.length), active: !only, onClick: () => L.set({ all: "1" }) },
            { key: "with", label: t("t_leads_with"), value: num(d.data.with_lead), active: only, onClick: () => L.set({ all: null }) },
          ]} />
          <Split table={<DataTable rows={d.data.rows.filter((r) => r.n_leads || !only)} cols={[...cols, { key: "n", label: t("ld_n"), num: true, render: (r) => num(r.n_leads) }]}
            rowKey={(r) => r.case_id} selected={L.get("sel")} onSelect={(r) => L.set({ sel: r.case_id }, false)} label={title} />}
            detail={!sel ? <DetailEmpty /> : (
              <div className="stack">
                <div className="h3">{t("ld_for", { c: `${sel.cr_no} · ${sel.station}` })}</div>
                <div><OpenCase caseId={sel.case_id} onOpen={() => L.openCase(sel.case_id)} /></div>
                {!leads.data ? <Loading r={leads} /> : leads.data.rows.length === 0 ? <p className="note">{t("ld_none")}</p> : (
                  <>
                    <span className="note">{t("lead_pick")}</span>
                    <div className="tablewrap inner small">
                      <table className="t" id="leads">
                        <thead><tr><th className="num">{t("c_rank")}</th><th>{t("c_person")}</th><th className="num">{t("ld_earlier")}</th><th>{t("ld_last")}</th><th className="num">{t("ld_km")}</th></tr></thead>
                        <tbody>{leads.data.rows.map((x, i) => (
                          <tr key={x.person_id} className={"click" + (lead?.person_id === x.person_id ? " hot" : "")} tabIndex={0}
                            onClick={() => L.set({ sub: x.person_id }, true)} onKeyDown={(e) => { if (e.key === "Enter") L.set({ sub: x.person_id }, true); }}>
                            <td className="num">{i + 1}</td><td>{x.name}</td><td className="num">{num(x.n_cases)}</td><td className="nowrap">{date(lang, x.last_date)}</td><td className="num">{x.min_km}</td>
                          </tr>))}
                        </tbody>
                      </table>
                    </div>
                    {lead && <CaseRefList ids={lead.cases} heading={t("ld_cases_of", { p: lead.name })} onOpen={(id) => L.openCase(id)} />}
                  </>
                )}
              </div>
            )} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ repeat accused
type HRow = { person_id: string; name: string; cases_in_span: number; n_cases: number; first: string; last: string; natures: string[]; cases: string[] };
type Prov = { id: string; act: string; section: string; title: string; text: string };
export function Repeat() {
  const { t, title, L, onScope } = useFrame("nav_repeat");
  const { lang } = useApp();
  const d = useRead<{ rows: HRow[]; provisions: Prov[]; min_cases: number }>("/review/repeat-accused", L.scope);
  const sel = d.data?.rows.find((r) => r.person_id === L.get("sel"));
  const cols: Col<HRow>[] = [
    { key: "p", label: t("c_person"), render: (r) => <><span className="crno">{r.name}</span><span className="under">{t("pseudo_id")}: {r.person_id}</span></> },
    { key: "s", label: t("hb_span"), num: true, render: (r) => num(r.cases_in_span) }, { key: "n", label: t("hb_total"), num: true, render: (r) => num(r.n_cases) },
    { key: "f", label: t("hb_first"), nowrap: true, render: (r) => date(lang, r.first) }, { key: "l", label: t("hb_last"), nowrap: true, render: (r) => date(lang, r.last) },
    { key: "t", label: t("hb_types"), render: (r) => r.natures.join(", ") },
  ];
  return (
    <Frame group="grp_review" title={title} sentence={t("s_habitual")} line={splitFirst(t("hb_note"))[0]} features={["habitual"]} scope={L.scope} onScope={onScope}
      howTo={[t("hb_note"), t("hb_limit")]} exportGroup="checks" exportDefault="habitual">
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[{ key: "n", label: t("hb_head", { k: d.data.min_cases, n: "" }).replace(/:\s*$/, ""), value: num(d.data.rows.length) }]} />
          <details className="card pad provisions">
            <summary className="h3" style={{ marginBottom: 0 }}>{t("hb_prov")}</summary>
            {d.data.provisions.length === 0 && <p className="note">{t("hb_prov_none")}</p>}
            {d.data.provisions.map((p) => (
              <div key={p.id} style={{ marginTop: 12 }}><b>{p.act}, s.{p.section} — {p.title}</b><div className="doc">{p.text}</div></div>
            ))}
            <p className="note">{t("hb_note")}</p>
          </details>
          <Split table={<DataTable rows={d.data.rows} cols={cols} rowKey={(r) => r.person_id} selected={L.get("sel")} onSelect={(r) => L.set({ sel: r.person_id }, true)} label={title} />}
            detail={!sel ? <DetailEmpty /> : <CaseRefList ids={sel.cases} heading={`${sel.name}`} onOpen={(id) => L.openCase(id)} />} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ quantity check
type QRow = Ref & { implied_l: number; recorded_l: number; diff_l: number; count_as_litres: boolean; spans: [number, number][] };
const n2 = (x: number) => new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(x);
export function Quantity() {
  const { t, title, L, onScope } = useFrame("ck_quantity");
  const d = useRead<{ rows: QRow[] }>("/review/quantity", L.scope);
  const only = L.get("pat") === "1";               // v2 default: off
  const cols = useRefCols<QRow>();
  const sel = d.data?.rows.find((r) => r.case_id === L.get("sel"));
  const nPat = d.data ? d.data.rows.filter((r) => r.count_as_litres).length : 0;
  return (
    <Frame group="grp_review" title={title} sentence={t("s_quantity")} line={t("for_review")} features={["quantity"]} scope={L.scope} onScope={onScope}
      howTo={[t("ck_for_station") + " " + t("qt_note"), d.data && t("qt_pattern", { n: num(nPat) })]} exportGroup="checks" exportDefault={only ? "bottle_count" : "quantity"}
      filters={<Chip on={only} label={t("qt_only_pattern")} onClick={() => L.set({ pat: only ? null : "1" })} />}>
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[
            { key: "all", label: t("t_qty_all"), value: num(d.data.rows.length), active: !only, onClick: () => L.set({ pat: null }) },
            { key: "pat", label: t("qt_count"), value: num(nPat), active: only, onClick: () => L.set({ pat: "1" }) },
          ]} />
          <Split table={<DataTable rows={d.data.rows.filter((r) => r.count_as_litres || !only)} rowKey={(r) => r.case_id} selected={L.get("sel")} onSelect={(r) => L.set({ sel: r.case_id }, true)} label={title}
            cols={[...cols, { key: "i", label: t("qt_implied"), num: true, render: (r) => n2(r.implied_l) }, { key: "r", label: t("qt_recorded"), num: true, render: (r) => n2(r.recorded_l) },
              { key: "d", label: t("qt_diff"), num: true, render: (r) => n2(r.diff_l) }, { key: "c", label: t("qt_count"), render: (r) => (r.count_as_litres ? t("yes") : "") }]} />}
            detail={!sel ? <DetailEmpty /> : (
              <div className="stack">
                <div className="h3">{t("c_crno")} {sel.cr_no} · {sel.station}</div>
                <Facts rows={[[t("qt_implied"), n2(sel.implied_l)], [t("qt_recorded"), n2(sel.recorded_l)], [t("qt_diff"), n2(sel.diff_l)], [t("qt_count"), sel.count_as_litres ? t("yes") : t("ckl_no")]]} />
                <Description caseId={sel.case_id} spans={sel.spans} />
                <div><OpenCase caseId={sel.case_id} onOpen={() => L.openCase(sel.case_id)} /></div>
              </div>
            )} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ substance check
type SRow = Ref & { listed: string; not_listed: string[]; spans: [number, number][] };
export function Substance() {
  const { t, title, L, onScope } = useFrame("ck_substance");
  const d = useRead<{ rows: SRow[] }>("/review/substance", L.scope);
  const notes = useRead<Notes>("/review/notes");
  const cols = useRefCols<SRow>();
  const sel = d.data?.rows.find((r) => r.case_id === L.get("sel"));
  const hc = notes.data?.substance_check;
  const cls = (k: string) => (t("cls_" + k) !== "cls_" + k ? t("cls_" + k) : k);
  return (
    <Frame group="grp_review" title={title} sentence={t("s_substance")} line={t("for_review")} features={["substance"]} scope={L.scope} onScope={onScope}
      howTo={[t("ck_for_station") + " " + t("sb_note") + (hc && Object.keys(hc).length ? " " + t("sb_check", { r: hc.real_difference ?? "", m: hc.misreading ?? "" }) : "")]}
      exportGroup="checks" exportDefault="substance">
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[{ key: "n", label: t("h_substance"), value: num(d.data.rows.length) }]} />
          <Split table={<DataTable rows={d.data.rows} rowKey={(r) => r.case_id} selected={L.get("sel")} onSelect={(r) => L.set({ sel: r.case_id }, true)} label={title}
            cols={[...cols, { key: "l", label: t("sb_listed"), render: (r) => cls(r.listed) }, { key: "x", label: t("sb_extra"), render: (r) => r.not_listed.map(cls).join(", ") }]} />}
            detail={!sel ? <DetailEmpty /> : (
              <div className="stack">
                <div className="h3">{t("c_crno")} {sel.cr_no} · {sel.station}</div>
                <Facts rows={[[t("sb_listed"), cls(sel.listed)], [t("sb_extra"), sel.not_listed.map(cls).join(", ")]]} />
                <Description caseId={sel.case_id} spans={sel.spans} />
                <div><OpenCase caseId={sel.case_id} onOpen={() => L.openCase(sel.case_id)} /></div>
              </div>
            )} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ shared coordinates
type Pt = { point_id: string; lat: number; lon: number; n_cases: number; kind: string | null; localities: string[]; first: string; last: string; cases: string[] };
export function Coords() {
  const { t, title, L, onScope } = useFrame("ck_coords");
  const { lang } = useApp();
  const heavy = L.get("allpts") !== "1";           // v2 default: only points with 5 or more cases
  const d = useRead<{ rows: Pt[]; cases: number }>("/review/shared-coordinates", { ...L.scope, heavy_only: heavy ? "true" : "false" });
  const sel = d.data?.rows.find((r) => r.point_id === L.get("sel"));
  const kind = (p: Pt) => (p.kind === null ? t("co_partial") : p.kind === "one_village" ? t("co_one") : t("co_several"));
  const vill = (p: Pt) => p.localities.slice(0, 6).map((x) => x.replace(/[A-Za-z]+/g, (w) => w[0].toUpperCase() + w.slice(1).toLowerCase())).join(" · ") + (p.localities.length > 6 ? " …" : "");
  return (
    <Frame group="grp_review" title={title} sentence={t("s_coords")} line={t("for_review")} features={["coords"]} scope={L.scope} onScope={onScope}
      howTo={[t("co_note")]} exportGroup="checks" exportDefault="shared_coordinates"
      filters={<Chip on={heavy} label={t("co_heavy")} onClick={() => L.set({ allpts: heavy ? "1" : null })} />}>
      {!d.data ? <Loading r={d} /> : (
        <>
          <Tiles tiles={[{ key: "p", label: t("t_co_points"), value: num(d.data.rows.length) }, { key: "c", label: t("t_co_cases"), value: num(d.data.cases) }]} />
          <Split table={<DataTable rows={d.data.rows} rowKey={(r) => r.point_id} selected={L.get("sel")} onSelect={(r) => L.set({ sel: r.point_id }, true)} label={title}
            cols={[{ key: "la", label: t("co_lat"), num: true, render: (p) => p.lat.toFixed(6) }, { key: "lo", label: t("co_lon"), num: true, render: (p) => p.lon.toFixed(6) },
              { key: "n", label: t("h_cases"), num: true, render: (p) => num(p.n_cases) }, { key: "k", label: t("co_kind"), render: kind },
              { key: "v", label: t("co_villages"), render: vill }, { key: "pe", label: t("co_period"), render: (p) => `${date(lang, p.first)} – ${date(lang, p.last)}` }]} />}
            detail={!sel ? <DetailEmpty /> : (
              <div className="stack">
                <Facts rows={[[t("co_lat"), sel.lat.toFixed(6)], [t("co_lon"), sel.lon.toFixed(6)], [t("co_kind"), kind(sel)], [t("co_villages"), vill(sel)]]} />
                <CaseRefList ids={sel.cases} heading={t("co_cases_at")} onOpen={(id) => L.openCase(id)} />
              </div>
            )} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ charging practice
type CRow = Ref & { charged: string; share_charged: number; usual: string[] };
type Scores = { shown?: boolean; core_model: number; core_baseline: number; core_recent_station: number; outside_dp_model: number; outside_dp_baseline: number };
export function Charging() {
  const { t, title, L, onScope } = useFrame("ck_charging");
  const d = useRead<{ rows: CRow[]; scored: number; threshold_pct: number; scores: Scores }>("/charging/unusual", L.scope);
  const cols = useRefCols<CRow>();
  const sel = d.data?.rows.find((r) => r.case_id === L.get("sel"));
  const sc = d.data?.scores;
  const note = d.data && sc?.shown ? t("cp_list_note2", { k: d.data.threshold_pct, a: pyF(sc.core_model), b: pyF(sc.core_baseline), r: pyF(sc.core_recent_station), c: pyF(sc.outside_dp_model), d: pyF(sc.outside_dp_baseline) }) : "";
  const share = (x: number) => `${pyRound(100 * x, 1)}`;
  return (
    <Frame group="grp_review" title={title} sentence={t("s_charging")} line={splitFirst(t("cp_list_note2", { k: "", a: "", b: "", r: "", c: "", d: "" }))[0]} features={["charging"]}
      scope={L.scope} onScope={onScope} howTo={[note]} exportGroup="checks" exportDefault="charged_differently">
      {!d.data ? <Loading r={d} /> : !sc?.shown ? <p className="note">{t("not_found")}</p> : (
        <>
          <Tiles tiles={[{ key: "n", label: t("t_cp_listed"), value: num(d.data.rows.length) }, { key: "m", label: t("t_cp_scored"), value: num(d.data.scored) }]} />
          <Split table={<DataTable rows={d.data.rows} rowKey={(r) => r.case_id} selected={L.get("sel")} onSelect={(r) => L.set({ sel: r.case_id }, true)} label={title}
            cols={[...cols, { key: "c", label: t("cp_charged"), render: (r) => r.charged }, { key: "u", label: t("cp_usual"), render: (r) => r.usual[0] },
              { key: "s", label: t("cp_share"), num: true, render: (r) => share(r.share_charged) }]} />}
            detail={!sel ? <DetailEmpty /> : (
              <div className="stack">
                <div className="h3">{t("c_crno")} {sel.cr_no} · {sel.station}</div>
                <Facts rows={[[t("cp_charged"), sel.charged], [t("cp_usual"), sel.usual.join("; ")], [t("cp_share"), share(sel.share_charged)]]} />
                <div><OpenCase caseId={sel.case_id} onOpen={() => L.openCase(sel.case_id, "sections")} /></div>
              </div>
            )} />
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ register health
type HR = Record<string, number | string | null> & { station_code: string; station: string; district: string };
export function Health() {
  const { t, title, L, onScope } = useFrame("ck_health");
  const { status } = useApp();
  const d = useRead<{ rows: HR[]; total: Record<string, number> }>("/review/register-health", L.scope);
  const qty = !!status?.features_on.includes("quantity");
  const nz = L.get("nz");
  const groups: [string, [string, string][]][] = [
    ["h_grp_arrests", [["cases", "h_cases"], ["pending_named", "h_pending_named"], ["pending_placeholder", "h_pending_ph"], ["pending_over_365", "h_pending_365"],
      ["no_accused", "h_no_accused"], ["no_accused_with_lead", "h_with_lead"]]],
    ["h_grp_checks", [...(qty ? [["quantity", "h_quantity"] as [string, string]] : []), ["substance", "h_substance"], ["shared_other_village", "h_shared"], ["heavy_points", "h_heavy"]]],
    ["h_grp_sections", [["section_spelling_ambiguous", "h_sec_amb"], ["section_not_in_index", "h_sec_idx"], ["rule_text_not_supplied", "h_rule"]]],
  ];
  return (
    <Frame group="grp_review" title={title} sentence={t("s_health")} line={t("for_review")} features={["health"]} scope={L.scope} onScope={onScope}
      howTo={[t("ck_health_note")]} exportGroup="checks" exportDefault="register_health">
      {!d.data ? <Loading r={d} /> : d.data.rows.length === 0 ? <p className="note">{t("not_found")}</p> : (() => {
        const tot = d.data.total;
        const rows = d.data.rows.filter((r) => !nz || Number(r[nz]) > 0);
        const tile = (k: string, lab: string) => ({ key: k, label: t(lab), value: num(tot[k]), active: nz === k, onClick: () => L.set({ nz: nz === k ? null : k }) });
        return (
          <>
            <Tiles tiles={[tile("cases", "h_cases"), tile("pending_named", "h_pending_named"), tile("no_accused", "h_no_accused"), ...(qty ? [tile("quantity", "h_quantity")] : [tile("substance", "h_substance")])]} />
            {groups.map(([g, cols]) => (
              <section key={g} className="stack" style={{ marginBottom: 18 }}>
                <div className="h3" style={{ marginBottom: 0 }}>{t(g)}</div>
                <div className="tablewrap">
                  <table className="t health" data-group={g}>
                    <thead><tr><th>{t("c_station")}</th><th>{t("c_district")}</th>{cols.map(([, lab]) => <th key={lab} className="num">{t(lab)}</th>)}</tr></thead>
                    <tbody>
                      {rows.map((r) => <tr key={r.station_code}><td>{r.station}</td><td>{r.district}</td>{cols.map(([k]) => <td key={k} className="num">{num(Number(r[k]))}</td>)}</tr>)}
                      {d.data!.rows.length > 1 && !nz && (
                        <tr className="total"><td>{t("h_total")}</td><td />{cols.map(([k]) => <td key={k} className="num">{k === "heavy_points" ? "" : num(tot[k])}</td>)}</tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </section>
            ))}
          </>
        );
      })()}
    </Frame>
  );
}
