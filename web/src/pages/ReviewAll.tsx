// Every review item in one list: pending arrests, no named accused, repeat accused, quantity, substance, shared coordinates and
// charging practice, one row per case and check, each linked to its case number. It reads the same scoped endpoints as the eight
// list pages (which stay as they are, for the full detail of one check) and writes nothing.
import { useMemo } from "react";
import { Link } from "react-router-dom";
import { Icon } from "../Icon";
import { date, num } from "../i18n";
import { useApp } from "../state";
import { OffenceChip, useRead, type Loaded } from "../ui";
import { DataTable, DetailEmpty, Facts, Frame, OpenCase, Split, useCaseRefs, useListState, type Col, type Ref } from "./ListKit";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Kind = { key: string; feature: string; label: string; hue: string; icon: string; path: string };
export const KINDS: Kind[] = [
  { key: "pending", feature: "pending", label: "ck_pending", hue: "c5", icon: "clock", path: "/review/pending-arrests" },
  { key: "leads", feature: "leads", label: "nav_no_accused", hue: "c3", icon: "userq", path: "/review/no-named-accused" },
  { key: "repeat", feature: "habitual", label: "nav_repeat", hue: "c4", icon: "repeat", path: "/review/repeat-accused" },
  { key: "quantity", feature: "quantity", label: "ck_quantity", hue: "c1", icon: "scale", path: "/review/quantity" },
  { key: "substance", feature: "substance", label: "ck_substance", hue: "c8", icon: "flask", path: "/review/substance" },
  { key: "coords", feature: "coords", label: "ck_coords", hue: "c2", icon: "pin", path: "/review/shared-coordinates" },
  { key: "charging", feature: "charging", label: "ck_charging", hue: "c7", icon: "book", path: "/review/charging" },
];
type Item = { id: string; kind: string; case_id: string; ref: Ref | null; detail: string };
const n2 = (x: number) => new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(x || 0);

export default function ReviewAll() {
  const { t, lang, status } = useApp();
  const title = t("j_review_title");
  const L = useListState(title);
  const on = (f: string) => !!status?.ok && status.features_on.includes(f);
  const sc = L.scope;
  const reads: Record<string, Loaded<any>> = {
    pending: useRead<any>(on("pending") ? "/review/pending-arrests" : null, sc),
    leads: useRead<any>(on("leads") ? "/review/no-accused" : null, sc),
    repeat: useRead<any>(on("habitual") ? "/review/repeat-accused" : null, sc),
    quantity: useRead<any>(on("quantity") ? "/review/quantity" : null, sc),
    substance: useRead<any>(on("substance") ? "/review/substance" : null, sc),
    coords: useRead<any>(on("coords") ? "/review/shared-coordinates" : null, { ...sc, heavy_only: "true" }),
    charging: useRead<any>(on("charging") ? "/charging/unusual" : null, sc),
  };
  const health = useRead<any>(on("health") ? "/review/register-health" : null, sc);
  const kinds = KINDS.filter((k) => on(k.feature));
  // repeat accused and shared coordinates name cases by ID only: their Cr. No., date and station come from /case-refs
  const extraIds = useMemo(() => {
    const s = new Set<string>();
    for (const r of reads.repeat.data?.rows || []) for (const c of r.cases) s.add(c);
    for (const p of reads.coords.data?.rows || []) for (const c of p.cases) s.add(c);
    return [...s];
  }, [reads.repeat.data, reads.coords.data]);
  const { refs } = useCaseRefs(extraIds.length ? extraIds : null);
  const refOf = useMemo(() => new Map((refs || []).map((r) => [r.case_id, r])), [refs]);

  const items: Item[] = useMemo(() => {
    const out: Item[] = [];
    const add = (kind: string, ref: Ref | null, case_id: string, detail: string) => out.push({ id: kind + ":" + case_id + ":" + out.length, kind, case_id, ref, detail });
    for (const r of reads.pending.data?.rows || []) add("pending", r, r.case_id, t("j_rv_pending", { d: num(r.age_days), n: num(r.n_named), p: num(r.n_placeholder) }));
    for (const r of reads.leads.data?.rows || []) add("leads", r, r.case_id, r.n_leads ? t("j_rv_leads", { n: num(r.n_leads) }) : t("j_rv_noleads"));
    for (const p of reads.repeat.data?.rows || []) for (const c of p.cases) add("repeat", refOf.get(c) || null, c, t("j_rv_repeat", { p: p.name, n: num(p.cases_in_span) }));
    for (const r of reads.quantity.data?.rows || []) add("quantity", r, r.case_id, t("j_rv_quantity", { a: n2(r.implied_l), b: n2(r.recorded_l) }) + (r.count_as_litres ? " · " + t("qt_count") : ""));
    for (const r of reads.substance.data?.rows || []) add("substance", r, r.case_id, t("j_rv_substance", { a: r.not_listed.join(", "), b: r.listed }));
    for (const p of reads.coords.data?.rows || []) for (const c of p.cases) add("coords", refOf.get(c) || null, c, t("j_rv_coords", { n: num(p.n_cases - 1), v: (p.localities || []).slice(0, 2).join(", ") }));
    for (const r of reads.charging.data?.rows || []) add("charging", r, r.case_id, t("j_rv_charging", { a: r.charged, b: r.usual?.[0] || "—" }));
    return refs ? out.filter((x) => x.ref) : out;                // a case the service left out of /case-refs is outside the caller's scope
  }, [reads.pending.data, reads.leads.data, reads.repeat.data, reads.quantity.data, reads.substance.data, reads.coords.data, reads.charging.data, refOf, refs, t]);  // eslint-disable-line react-hooks/exhaustive-deps

  const perCase = useMemo(() => { const m = new Map<string, number>(); for (const x of items) m.set(x.case_id, (m.get(x.case_id) || 0) + 1); return m; }, [items]);
  const picked = (L.get("types") || "").split(",").filter((k) => kinds.some((x) => x.key === k));
  const q = (L.get("q") || "").trim().toLowerCase();
  const multi = L.get("only") === "1";
  const rows = items
    .filter((x) => (!picked.length || picked.includes(x.kind)) && (!multi || (perCase.get(x.case_id) || 0) > 1)
      && (!q || x.case_id.toLowerCase().includes(q) || (x.ref?.cr_no || "").toLowerCase().includes(q) || (x.ref?.station || "").toLowerCase().includes(q)))
    .sort((a, b) => ((b.ref?.date || "") < (a.ref?.date || "") ? -1 : (b.ref?.date || "") > (a.ref?.date || "") ? 1 : a.kind.localeCompare(b.kind)));
  const count = (k: string) => items.filter((x) => x.kind === k).length;
  const toggle = (k: string) => { const s = new Set(picked); if (s.has(k)) s.delete(k); else s.add(k); L.set({ types: [...s].join(",") || null }); };
  const kindOf = (k: string) => KINDS.find((x) => x.key === k) as Kind;
  const sel = rows.find((x) => x.id === L.get("sel")) || items.find((x) => x.id === L.get("sel"));
  const loading = kinds.some((k) => !reads[k.key].data && !reads[k.key].failed && !reads[k.key].restricted && !reads[k.key].off);
  const multiCases = [...perCase.values()].filter((n) => n > 1).length;

  const cols: Col<Item>[] = [
    { key: "cr", label: `${t("c_crno")} · ${t("c_offence")}`, render: (x) => <><span className="crno">{x.ref?.cr_no || "…"}</span><span className="under">{x.case_id}</span>{x.ref && <OffenceChip o={x.ref.nature} />}</> },
    { key: "d", label: t("c_date"), nowrap: true, render: (x) => (x.ref ? date(lang, x.ref.date) : "") },
    { key: "s", label: t("c_station"), render: (x) => x.ref?.station || "" },
    { key: "k", label: t("j_check"), render: (x) => { const k = kindOf(x.kind); return <span className={"ktag " + k.hue}><Icon name={k.icon} size={16} /> {t(k.label)}</span>; } },
    { key: "w", label: t("j_what"), render: (x) => <>{x.detail}{(perCase.get(x.case_id) || 0) > 1 && <span className="under">{t("j_rv_more", { n: (perCase.get(x.case_id) || 1) - 1 })}</span>}</> },
  ];
  return (
    <Frame group="grp_review" title={title} sentence={t("j_review_sentence")} line={t("for_review")} scope={sc} onScope={(d, s) => L.set({ district: d, station: s })}
      howTo={[t("j_review_how1"), t("j_review_how2")]} exportGroup="checks"
      filters={<>
        <label className="sr" htmlFor="rv-q">{t("find_case")}</label>
        <input id="rv-q" className="input" type="search" value={L.get("q") || ""} placeholder={t("find_case")} onChange={(e) => L.set({ q: e.target.value || null })} autoComplete="off" />
        <button type="button" className="chip" aria-pressed={multi} onClick={() => L.set({ only: multi ? null : "1" })}>{t("j_rv_multi", { n: num(multiCases) })}</button>
      </>}>
      <div className="typechips" role="group" aria-label={t("j_check")}>
        <button type="button" className="tchip c7" aria-pressed={!picked.length} onClick={() => L.set({ types: null })}>{t("j_all_checks")} <b>{num(items.length)}</b></button>
        {kinds.map((k) => <button key={k.key} type="button" className={"tchip " + k.hue} aria-pressed={picked.includes(k.key)} onClick={() => toggle(k.key)}>
          <Icon name={k.icon} size={18} /> {t(k.label)} <b>{reads[k.key].data ? num(count(k.key)) : "…"}</b></button>)}
      </div>
      {items.length > 0 && (
        <div className="stackbar" role="img" aria-label={kinds.map((k) => `${t(k.label)} ${count(k.key)}`).join(", ")}>
          {kinds.map((k) => count(k.key) ? <i key={k.key} className={k.hue} style={{ width: `${(100 * count(k.key)) / items.length}%` }} title={`${t(k.label)}: ${count(k.key)}`} /> : null)}
        </div>
      )}
      {health.data?.total && (
        <div className="statline">
          <Link to="/review/register-health" className="stat c6" style={{ textDecoration: "none", color: "inherit" }}><Icon name="pulse" size={18} /> <span>{t("ck_health")}</span><b>{num(health.data.rows.length)} {t("j_stations")}</b></Link>
          <span className="stat c1"><span>{t("j_cases_flagged")}</span><b>{num(perCase.size)}</b></span>
          <span className="stat c4"><span>{t("j_multi_cases")}</span><b>{num(multiCases)}</b></span>
        </div>
      )}
      {loading && <p className="note" role="status">{t("j_loading_lists")}</p>}
      <Split table={<DataTable rows={rows} cols={cols} rowKey={(x) => x.id} selected={L.get("sel")} onSelect={(x) => L.set({ sel: x.id }, true)} label={title} />}
        detail={!sel ? <DetailEmpty /> : (
          <div className="stack">
            <div className="h3">{t("c_crno")} {sel.ref?.cr_no || sel.case_id}{sel.ref ? ` · ${sel.ref.station}` : ""}</div>
            {sel.ref && <Facts rows={[[t("c_date"), date(lang, sel.ref.date)], [t("c_offence"), <OffenceChip o={sel.ref.nature} />], [t("c_district"), sel.ref.district]]} />}
            <div className="h3" style={{ marginBottom: 0 }}>{t("j_checks_on_case")}</div>
            <ul className="stack" style={{ gap: 8, paddingLeft: 0, listStyle: "none", margin: 0 }}>
              {items.filter((x) => x.case_id === sel.case_id).map((x) => { const k = kindOf(x.kind); return (
                <li key={x.id} className="stack" style={{ gap: 4 }}>
                  <span><span className={"ktag " + k.hue}><Icon name={k.icon} size={16} /> {t(k.label)}</span></span>
                  <span>{x.detail}</span>
                  <Link to={k.path + "?" + new URLSearchParams({ ...(sc.station ? { station: sc.station } : {}), ...(sc.district ? { district: sc.district } : {}) }).toString()}>{t("j_open_list_of", { l: t(k.label) })} →</Link>
                </li>); })}
            </ul>
            <div><OpenCase caseId={sel.case_id} onOpen={() => L.openCase(sel.case_id)} /></div>
          </div>
        )} />
    </Frame>
  );
}
