// Department forms: the I.D. liquor destruction proposal for one station and one period (v2's forms page). The per-case forms are on
// each case's Department forms tab. Previewing writes nothing; generating writes one audit entry.
import { useEffect, useState } from "react";
import type { Generated, Summary } from "../api";
import { date, num } from "../i18n";
import type { PlotStation } from "../Plot";
import { useApp } from "../state";
import { useRead } from "../ui";
import { FormDialog, type Preview } from "./CaseForms";
import CustomForms from "./CustomForms";
import { Frame, Loading, useListState } from "./ListKit";

const lastDay = (y: number, m: number) => new Date(Date.UTC(y, m, 0)).getUTCDate();

export default function Forms() {
  const { t, session, lang } = useApp();
  const title = t("nav_dept_forms");
  const L = useListState(title);
  const si = session?.role === "SI";
  const sts = useRead<{ stations: PlotStation[] }>("/stations");
  const list = (sts.data?.stations || []).slice().sort((a, b) => a.station.localeCompare(b.station));
  const code = si ? session?.jurisdiction || null : list.some((s) => s.code === L.get("station")) ? L.get("station") : list[0]?.code || null;
  const name = list.find((s) => s.code === code)?.station || code || "";
  // the period defaults to the latest month in the register for that station (an SI's reads are the own station already)
  const months = useRead<Summary>(code ? "/register/summary" : null, { group_by: "month", station: si ? null : code });
  const last = months.data?.rows.map((r) => r.key).sort().pop();
  const [y, m] = (last || "").split("-").map(Number);
  const start = L.get("from") || (last ? `${last}-01` : "");
  const end = L.get("to") || (last ? `${last}-${String(lastDay(y, m)).padStart(2, "0")}` : "");
  const bad = !!start && !!end && start > end;
  const params = { station: code, start, end };
  const pv = useRead<Preview & { n_rows?: number }>(code && start && end && !bad ? "/forms/destruction/preview" : null, params);
  const [open, setOpen] = useState(false);
  const [out, setOut] = useState<Generated | undefined>(undefined);
  useEffect(() => setOut(undefined), [code, start, end]);
  const total = pv.data?.fields?.find((f) => f.key === "total.litres")?.value;
  const cn = pv.data?.counts;
  // jury round: a second tab for the forms stations make themselves (custom forms); the first tab is unchanged
  const tab = L.get("tab") === "custom" ? "custom" : "station";
  const tabs = (
    <div className="seg" role="group" aria-label={t("j_cf_tabs")}>
      <button type="button" aria-pressed={tab === "station"} onClick={() => L.set({ tab: null, tpl: null })}>{t("j_cf_tab_dept")}</button>
      <button type="button" aria-pressed={tab === "custom"} onClick={() => L.set({ tab: "custom" })}>{t("j_cf_tab_custom")}</button>
    </div>
  );
  if (tab === "custom") {
    return (
      <Frame group="grp_case" title={title} sentence={t("j_cf_sentence")} line="" scope={L.scope} onScope={() => undefined} needsLists={false} noScope howTo={[t("j_cf_how")]} filters={tabs}>
        <CustomForms />
      </Frame>
    );
  }
  return (
    <Frame group="grp_case" title={title} sentence={t("s_forms")} line="" scope={L.scope} onScope={() => undefined} needsLists={false} noScope
      howTo={[]}
      filters={<>
        {tabs}
        {!si && (
          <label className="lbl">{t("station")}
            <select className="select" id="f-station" value={code || ""} onChange={(e) => L.set({ station: e.target.value, from: null, to: null })}>
              {list.map((s) => <option key={s.code} value={s.code}>{s.station}</option>)}
            </select>
          </label>
        )}
        {si && <span className="scope">{t("station")}: {name}</span>}
        <label className="lbl">{t("period_from")}<input className="input date" type="date" id="f-from" value={start} onChange={(e) => L.set({ from: e.target.value || null }, true)} /></label>
        <label className="lbl">{t("period_to")}<input className="input date" type="date" id="f-to" value={end} onChange={(e) => L.set({ to: e.target.value || null }, true)} /></label>
        {start && end && <b className="periodline" id="f-period">{t("period", { a: date(lang, start), b: date(lang, end) })}</b>}
      </>}>
      <div className="infonote">{t("forms_note")}</div>
      {bad && <div className="alert">{t("period_bad")}</div>}
      {!bad && !pv.data && <Loading r={pv} />}
      {pv.data && (pv.data.n_rows ? (
        <section className="card pad formcard" id="des-card" style={{ maxWidth: 760, marginBottom: 18 }}>
          <h2 className="h3">{t("form_destruction")} — {name}</h2>
          <b id="des-rows">{t("des_rows", { n: pv.data.n_rows, l: total ?? "" })}</b>
          <div className="fill" aria-hidden="true"><i style={{ width: cn && cn.fields ? `${(100 * cn.filled) / cn.fields}%` : "0%" }} /></div>
          <div className="note" id="des-fill">{cn ? t("prefilled", { a: cn.filled, n: cn.fields }) : ""}</div>
          <div><button type="button" className="btn primary" id="des-open" onClick={() => setOpen(true)}>{t("des_open")}</button></div>
          {out && <div className="ok" role="status">{t("generated_line", { n: out.seq === null ? "—" : num(out.seq) })}</div>}
        </section>
      ) : <p className="note" id="des-none">{t("des_none")}</p>)}
      {open && (
        <FormDialog title={() => `${t("form_destruction")} — ${name}`} previewPath="/forms/destruction/preview" generatePath="/forms/destruction" params={params} more={false}
          out={out} onOut={setOut} onClose={() => setOpen(false)}
          head={(p) => <b>{t("des_rows", { n: p.n_rows ?? 0, l: p.fields.find((f) => f.key === "total.litres")?.value ?? "" })}</b>} />
      )}
      <div className="infonote" id="case-forms-hint">{t("case_forms_hint")}</div>
    </Frame>
  );
}
