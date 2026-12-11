// New FIR (switch: new_fir): one guided flow from an uploaded FIR to a registered case and its life cycle. Every result comes from
// the API live; nothing here knows the sample file. Viewing writes nothing; each action writes one entry in the intake store's own log.
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError, get, postFile, postJson } from "../api";
import { date, num } from "../i18n";
import { useApp } from "../state";
import { RestrictedBox, useRead } from "../ui";
import { Frame, Loading, useListState } from "./ListKit";

type Fact = { id: string; field: string; value: Record<string, any>; normalized: Record<string, any>; confidence: number; status: string; rule: string; start: number; end: number; read: string };
type Extracted = { draft_id: string; text: string; facts: Fact[]; language: string; kind: string; ocr: boolean; audit_seq: number };
type Cand = { source: string; candidate_id: string; name: string; as_written: string; relation_name: string | null; village: string | null; score: number; strength: string; reasons: string[]; cases: number; stations: string[]; prov_no: string | null };
type Matches = { persons: { index: number; name: string; candidates: Cand[] }[]; things: { kind: string; value: string; synthetic_cases: number }[]; thresholds: { strong: number; likely: number }; synthetic_available: boolean };
type Officer = { user_id: string; title: string };
type StRow = { station_code: string; station: string; district: string; cases?: number; in_your_limits?: boolean; officers: Officer[] };
type Suggest = { place: string; candidates: StRow[]; suggested: StRow | null; own: StRow | null; total: number; transfer: boolean; store: string };
type Assigned = { station_code: string; station: string; io_id: string; io_title: string; by_title: string; at: string; transfer: boolean; audit_seq: number };
type Stage = { stage: string; done: boolean; next: boolean; by_title?: string; at?: string };
type IntakeCase = { case_id: string; prov_no: string; station: string; district: string; place: string; io_title: string; transfer: boolean; transfer_from: string | null; registered_at: string; facts: Record<string, any>; decisions: any[]; stages: Stage[]; audit_seq?: number };
type Status = { ocr: boolean; text_types: string[]; image_types: string[]; stages: string[]; synthetic_available: boolean };

// The parts of each fact the officer may correct.
const EDIT: Record<string, string[]> = { person: ["name_as_written", "relation_name", "age", "village"], place: ["name"], section: ["raw"], seizure: ["item", "quantity", "unit"],
  date: ["iso"], vehicle: ["as_written"], phone: ["as_written"], station: ["name"], district: ["name"], cr_no: ["cr_no"] };
const STEPS = ["nf_s1", "nf_s2", "nf_s3", "nf_s4", "nf_s5"];

export function Badge() {
  const { t } = useApp();
  return <span className="badge synth nf-badge">{t("nf_badge")}</span>;
}

/** The log keeps UTC; these screens show India time (IST, UTC+5:30). */
function when(lang: "en" | "te", ts?: string | null) {
  if (!ts) return "";
  const d = new Date(new Date(ts).getTime() + 330 * 60000).toISOString();
  return `${date(lang, d.slice(0, 10))}, ${d.slice(11, 16)} IST`;
}
const OCR_NUMBERS = ["cr_no", "date", "seizure", "vehicle", "phone", "section"];
const ADD_KINDS: Record<string, { field: string; value: Record<string, any> }> = {
  accused: { field: "person", value: { role: "accused", relation_type: "unknown" } }, witness: { field: "person", value: { role: "witness", relation_type: "unknown" } },
  place: { field: "place", value: { role: "offence_location" } }, section: { field: "section", value: {} }, seizure: { field: "seizure", value: {} },
  vehicle: { field: "vehicle", value: {} }, phone: { field: "phone", value: {} }, cr_no: { field: "cr_no", value: {} }, date: { field: "date", value: { event_type: "fir" } },
};

function errText(e: unknown, fallback: string): string {
  const b = e instanceof ApiError ? (e.body as { detail?: string } | null) : null;
  return b && typeof b.detail === "string" ? b.detail : fallback;
}

export function NewFir() {
  const { t, lang, session } = useApp();
  const title = t("nav_new_fir");
  const L = useListState(title);
  const nav = useNavigate();
  const st = useRead<Status>("/intake/status");
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [file, setFile] = useState<{ name: string; url: string | null } | null>(null);
  const [ex, setEx] = useState<Extracted | null>(null);
  const [edits, setEdits] = useState<Record<string, Record<string, string>>>({});
  const [gone, setGone] = useState<Record<string, boolean>>({});
  const [editing, setEditing] = useState<string | null>(null);
  const [added, setAdded] = useState<Fact[]>([]);
  const [addKind, setAddKind] = useState("accused");
  const [addVals, setAddVals] = useState<Record<string, string>>({});
  const [adding, setAdding] = useState(false);
  const [hot, setHot] = useState<string | null>(null);
  const [m, setM] = useState<Matches | null>(null);
  const [dec, setDec] = useState<Record<string, { decision: string; seq: number }>>({});
  const [sg, setSg] = useState<Suggest | null>(null);
  const [stn, setStn] = useState("");
  const [io, setIo] = useState("");
  const [asg, setAsg] = useState<Assigned | null>(null);

  const val = (f: Fact, k: string): string => {
    const e = edits[f.id]?.[k];
    if (e !== undefined) return e;
    const v = k === "iso" ? f.normalized?.iso : f.value[k];
    return v === null || v === undefined ? "" : String(v);
  };
  const facts = [...(ex?.facts || []), ...added].filter((f) => !gone[f.id]);
  const isAdded = (f: Fact) => f.rule === "added_by_officer";
  const addFact = () => {
    const k = ADD_KINDS[addKind];
    const keys = EDIT[k.field] || [];
    if (!keys.some((x) => (addVals[x] || "").trim())) return;
    const value: Record<string, any> = { ...k.value };
    for (const x of keys) if (x !== "iso") value[x] = (addVals[x] || "").trim() || null;
    if (addKind === "accused") value.accused_index = facts.filter((f) => f.field === "person" && f.value.role === "accused").length + 1;
    setAdded([...added, { id: `A${added.length + 1}`, field: k.field, value, normalized: k.field === "date" ? { iso: (addVals.iso || "").trim() } : {}, confidence: 1, status: "auto_accepted", rule: "added_by_officer", start: 0, end: 0, read: "" }]);
    setAddVals({}); setAdding(false);
  };
  const accepted = useMemo(() => {
    const by = (k: string) => facts.filter((f) => f.field === k);
    const persons = by("person");
    const acc = persons.filter((f) => f.value.role === "accused").map((f) => ({ name: val(f, "name_as_written"), relation_name: val(f, "relation_name") || null, relation_type: f.value.relation_type,
      age: val(f, "age") || null, village: val(f, "village") || null, accused_index: f.value.accused_index, alias: f.value.alias }));
    const place = by("place").find((f) => f.value.role === "offence_location");
    return {
      accused: acc, place: place ? val(place, "name") : "", cr_no: by("cr_no")[0] ? val(by("cr_no")[0], "cr_no") : "", date: by("date")[0] ? val(by("date")[0], "iso") : "",
      station_as_written: by("station")[0] ? val(by("station")[0], "name") : "",
      sections: by("section").map((f) => ({ raw: val(f, "raw"), act: f.normalized?.act || null, section: f.normalized?.section || null })),
      seizures: by("seizure").map((f) => ({ item: val(f, "item"), quantity: val(f, "quantity"), unit: val(f, "unit") })),
      vehicles: by("vehicle").map((f) => val(f, "as_written")), phones: by("phone").map((f) => val(f, "as_written")),
      others: persons.filter((f) => f.value.role !== "accused").map((f) => ({ name: val(f, "name_as_written"), role: f.value.role })),
      corrected: Object.keys(edits).length, removed: Object.keys(gone).filter((k) => gone[k]).length, added: added.filter((f) => !gone[f.id]).length, language: ex?.language,
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ex, edits, gone, added]);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true); setErr("");
    try { await fn(); } catch (e) { setErr(errText(e, t("load_failed"))); }
    setBusy(false);
  };
  const upload = (f: File) => run(async () => {
    const isImg = /\.(png|jpe?g|tiff?|bmp)$/i.test(f.name);
    const d = await postFile<Extracted>("/intake/extract", session, f);
    setFile({ name: f.name, url: isImg ? URL.createObjectURL(f) : null });
    setEx(d); setEdits({}); setGone({}); setAdded([]); setAdding(false); setM(null); setDec({}); setSg(null); setAsg(null); setStep(1);
  });
  const toMatch = () => run(async () => {
    setM(await postJson<Matches>("/intake/match", session, { persons: accepted.accused, vehicles: accepted.vehicles, phones: accepted.phones }));
    setStep(2);
  });
  const decide = (pi: number, c: Cand, decision: string) => run(async () => {
    const r = await postJson<{ audit_seq: number }>("/intake/decision", session, { draft_id: ex?.draft_id, person_index: pi, source: c.source, candidate_id: c.candidate_id, decision, score: c.score });
    setDec({ ...dec, [`${pi}|${c.source}|${c.candidate_id}`]: { decision, seq: r.audit_seq } });
  });
  const toStation = () => run(async () => {
    const s = await get<Suggest>("/intake/station", session, { place: accepted.place });
    setSg(s);
    const first = s.suggested || s.own;
    setStn(first?.station_code || ""); setIo(first?.officers[0]?.user_id || "");
    setStep(3);
  });
  const choices: StRow[] = sg ? [...sg.candidates, ...(sg.own && !sg.candidates.some((c) => c.station_code === sg.own?.station_code) ? [sg.own] : [])] : [];
  const cur = choices.find((c) => c.station_code === stn);
  const assign = () => run(async () => {
    setAsg(await postJson<Assigned>("/intake/assign", session, { draft_id: ex?.draft_id, station_code: stn, io_id: io, place: accepted.place }));
  });
  const register = () => run(async () => {
    const r = await postJson<{ case_id: string; in_your_limits: boolean; prov_no: string; audit_seq: number }>("/intake/register", session, { draft_id: ex?.draft_id, facts: accepted });
    if (r.in_your_limits) nav("/registered/" + encodeURIComponent(r.case_id), { state: { seq: r.audit_seq } });
    else { setErr(t("nf_transferred", { n: r.prov_no })); setEx(null); setStep(0); }
  });

  // the text with each fact highlighted (overlapping spans: the first one wins)
  const parts = useMemo(() => {
    if (!ex) return [];
    const out: (string | Fact)[] = [];
    let at = 0;
    for (const f of [...facts].sort((a, b) => a.start - b.start)) {
      let from = f.start;
      while (from < f.end && /\s/.test(ex.text[from])) from += 1;            // a span may begin on the line break before it
      if (from < at || f.end <= from || isAdded(f)) continue;
      if (from > at) out.push(ex.text.slice(at, from));
      out.push({ ...f, start: from }); at = f.end;
    }
    out.push(ex.text.slice(at));
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ex, gone, added]);
  const show = (f: Fact): string => {
    if (f.field === "person") return [val(f, "name_as_written"), val(f, "relation_name") && `${f.value.relation_type && f.value.relation_type !== "unknown" ? f.value.relation_type : t("nf_rel")} ${val(f, "relation_name")}`, val(f, "age") && `${val(f, "age")} ${t("nf_years")}`, val(f, "village")].filter(Boolean).join(" · ");
    if (f.field === "seizure") return `${val(f, "quantity")} ${val(f, "unit")} · ${val(f, "item")}`;
    if (f.field === "section") return f.normalized?.act && !edits[f.id] ? `${f.normalized.section} — ${f.normalized.act}` : val(f, "raw");
    if (f.field === "date") return `${date(lang, val(f, "iso"))}${f.normalized?.time ? ", " + f.normalized.time : ""} (${f.value.event_type})`;
    if (f.field === "event") return String(f.value.event_type);
    return (EDIT[f.field] || []).map((k) => val(f, k)).filter(Boolean).join(" · ");
  };
  const label = (f: Fact) => f.field === "person" ? `${t("nf_f_person")}: ${t("nf_role_" + f.value.role) !== "nf_role_" + f.value.role ? t("nf_role_" + f.value.role) : f.value.role}${f.value.accused_index ? " A-" + f.value.accused_index : ""}`
    : f.field === "place" ? `${t("nf_f_place")}: ${t(f.value.role === "offence_location" ? "nf_place_offence" : "nf_place_res")}` : t("nf_f_" + f.field) !== "nf_f_" + f.field ? t("nf_f_" + f.field) : f.field;

  return (
    <Frame group="grp_case" title={title} sentence={t("s_new_fir")} line="" features={["new_fir"]} scope={L.scope} onScope={() => undefined} noScope needsLists={false}
      howTo={[t("nf_how_1"), t("nf_how_2"), t("nf_thresholds", { a: (m?.thresholds.strong ?? 0.95).toFixed(2), b: (m?.thresholds.likely ?? 0.9).toFixed(2) }), t("nf_how_3"), t("nf_names_note"), t("nf_stage_note")]}>
      <div style={{ marginBottom: 12 }}><Badge /></div>
      <ol className="stepper" aria-label={title}>
        {STEPS.map((s, i) => <li key={s} className={i === step ? "on" : i < step ? "done" : ""} aria-current={i === step ? "step" : undefined}><span className="n">{i < step ? "✓" : i + 1}</span>{t(s)}</li>)}
      </ol>
      {err && <div className="alert" role="alert" id="nf-err">{err}</div>}
      {!st.data ? <Loading r={st} /> : (
        <>
          {step === 0 && (
            <section className="card nfcard" id="nf-step1">
              <h2 className="h3">{t("nf_s1")}</h2>
              <p>{t("nf_up_text", { types: st.data.text_types.join(", ") })}</p>
              <label className="btn primary filebtn" htmlFor="nf-file">{busy ? t("working") : t("nf_choose")}</label>
              <input id="nf-file" className="sr" type="file" accept={[...st.data.text_types, ...st.data.image_types].join(",")} disabled={busy}
                onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) upload(f); }} />
              {st.data.ocr
                ? <p className="note" id="nf-ocr-on">{t("nf_ocr_on", { types: st.data.image_types.join(", ") })}</p>
                : <p className="infonote" id="nf-ocr-off" style={{ marginTop: 14 }}>{t("nf_ocr_off")}</p>}
              <p className="note">{t("nf_not_stored")}</p>
            </section>
          )}
          {step === 1 && ex && (
            <section id="nf-step2">
              {ex.ocr && <div className="alert" id="nf-ocr-label" style={{ marginBottom: 12 }}>{t("nf_ocr_label")}</div>}
              {ex.ocr && <div className="alert" id="nf-ocr-check" style={{ marginBottom: 12 }}>▲ {t("nf_ocr_check")}</div>}
              <p className="note" id="nf-ex-line">{t("nf_ex_line", { n: num(ex.facts.length), l: t("nf_lang_" + ex.language) !== "nf_lang_" + ex.language ? t("nf_lang_" + ex.language) : ex.language, s: num(ex.audit_seq) })}</p>
              <div className={ex.ocr && file?.url ? "grid-2 pair" : ""}>
                {ex.ocr && file?.url && <div><div className="h3">{t("nf_image")}</div><img src={file.url} alt={t("nf_image")} className="nf-scan" /></div>}
                <div>
                  <div className="h3">{ex.ocr ? t("nf_ocr_text") : t("nf_text")}</div>
                  <div className="doc nf-doc" id="nf-text" tabIndex={0}>{parts.map((p, i) => typeof p === "string" ? p : <mark key={i} className={hot === p.id ? "hot" : ""} title={label(p)}>{ex.text.slice(p.start, p.end)}</mark>)}</div>
                </div>
              </div>
              <div>
                <div>
                  <div className="h3">{t("nf_facts", { n: num(facts.length) })}</div>
                  <div className="tablewrap inner nf-facts" tabIndex={0}>
                    <table className="t" id="nf-facts" aria-label={t("nf_s2")}>
                      <thead><tr><th>{t("nf_c_fact")}</th><th>{t("nf_c_value")}</th><th>{t("nf_c_read")}</th><th className="num">{t("nf_c_conf")}</th><th><span className="sr">{t("nf_correct")}</span></th></tr></thead>
                      <tbody>
                        {facts.map((f) => (
                          <tr key={f.id} onMouseEnter={() => setHot(f.id)} onMouseLeave={() => setHot(null)} data-field={f.field}>
                            <td>{label(f)}</td>
                            <td>
                              {editing === f.id ? (EDIT[f.field] || []).map((k) => (
                                <label key={k} className="nf-edit">{t("nf_k_" + k)}<input className="input" value={val(f, k)} onChange={(e) => setEdits({ ...edits, [f.id]: { ...(edits[f.id] || {}), [k]: e.target.value } })} /></label>
                              )) : <>{show(f)}{edits[f.id] && <span className="tag" style={{ marginLeft: 8 }}>{t("nf_corrected")}</span>}</>}
                              {(f.status !== "auto_accepted" || (ex.ocr && !isAdded(f) && (OCR_NUMBERS.includes(f.field) || (f.field === "person" && f.value.age)))) && <div className="note nf-check">▲ {t("nf_check_one")}</div>}
                            </td>
                            <td className="note">{isAdded(f) ? t("nf_added_by") : f.rule === "register_section_reader" ? <>“{f.read.length > 60 ? f.read.slice(0, 60) + "…" : f.read}” · {t("nf_reg_reader")}</> : <>“{f.read.length > 60 ? f.read.slice(0, 60) + "…" : f.read}”</>}</td>
                            <td className="num">{isAdded(f) ? "—" : f.confidence.toFixed(2)}</td>
                            <td className="nowrap">
                              {EDIT[f.field] && <button type="button" className="btn small" onClick={() => setEditing(editing === f.id ? null : f.id)}>{editing === f.id ? t("nf_done") : t("nf_correct")}</button>}{" "}
                              <button type="button" className="btn small" onClick={() => setGone({ ...gone, [f.id]: true })} title={t("nf_remove_tip")}>{t("nf_remove")}</button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
              <div className="card nfcard" id="nf-add">
                {!adding ? <button type="button" className="btn" id="nf-add-btn" onClick={() => setAdding(true)}>＋ {t("nf_add")}</button> : (
                  <div className="filters" style={{ alignItems: "flex-end" }}>
                    <label className="lbl">{t("nf_add_kind")}<select className="select" id="nf-add-kind" value={addKind} onChange={(e) => { setAddKind(e.target.value); setAddVals({}); }}>
                      {Object.keys(ADD_KINDS).map((k) => <option key={k} value={k}>{t("nf_add_" + k)}</option>)}</select></label>
                    {(EDIT[ADD_KINDS[addKind].field] || []).map((k) => <label key={k} className="lbl">{t("nf_k_" + k)}<input className="input nf-add-in" data-k={k} value={addVals[k] || ""} onChange={(e) => setAddVals({ ...addVals, [k]: e.target.value })} /></label>)}
                    <button type="button" className="btn primary" id="nf-add-ok" onClick={addFact}>{t("nf_add")}</button>
                    <button type="button" className="btn" onClick={() => { setAdding(false); setAddVals({}); }}>{t("close")}</button>
                  </div>
                )}
                <p className="note" style={{ marginTop: 8 }}>{t("nf_add_note")}</p>
              </div>
              <p className="note">{t("nf_no_case_yet")}</p>
              <div className="nf-actions"><button type="button" className="btn" onClick={() => setStep(0)}>‹ {t("nf_back")}</button>
                <button type="button" className="btn primary" id="nf-next2" disabled={busy || accepted.accused.length === 0} onClick={toMatch}>{t("nf_to3")} ›</button></div>
            </section>
          )}
          {step === 2 && m && (
            <section id="nf-step3">
              <div className="infonote" id="nf-names-note">{t("nf_names_note")}</div>
              {!m.synthetic_available && <div className="alert">{t("nf_no_synth")}</div>}
              {m.persons.map((p) => (
                <div key={p.index} className="card nfcard" data-person={p.index}>
                  <h2 className="h3">{accepted.accused[p.index]?.accused_index ? `A-${accepted.accused[p.index].accused_index} · ` : ""}{p.name}</h2>
                  {p.candidates.length === 0 ? <p className="note nf-none">{t("nf_no_cand")}</p> : p.candidates.map((c) => {
                    const k = `${p.index}|${c.source}|${c.candidate_id}`;
                    return (
                      <div key={k} className="nf-cand" data-strength={c.strength}>
                        <div>
                          <b>{c.name}</b>{c.as_written !== c.name && <span className="note"> · {t("nf_written", { w: c.as_written })}</span>}
                          <div>
                            <span className={"stchip " + (c.strength === "strong" ? "shown" : c.strength === "likely" ? "plain_count" : "")}><span className="ic" aria-hidden="true">{c.strength === "strong" ? "●" : c.strength === "likely" ? "◐" : "○"}</span>{t("nf_str_" + c.strength)}</span>{" "}
                            <span className="tag">{t(c.source === "intake" ? "nf_src_intake" : "nf_src_synth")}</span>
                          </div>
                          <div className="note">{c.reasons.map((r) => r.startsWith("name:") ? t("nf_r_name", { n: r.slice(5) }) : t("nf_r_" + r)).join(" · ")}</div>
                          <div className="note">{c.source === "intake" ? c.prov_no : t("nf_cases_at", { n: num(c.cases), s: c.stations.join(", ") })}</div>
                        </div>
                        <div>
                          <div className="seg" role="group" aria-label={t("nf_decide")}>
                            {["same_person", "different_people", "unsure"].map((d) => <button key={d} type="button" aria-pressed={dec[k]?.decision === d} disabled={busy} onClick={() => decide(p.index, c, d)}>{t("nf_d_" + d)}</button>)}
                          </div>
                          {dec[k] && <div className="note nf-logged">{t("nf_logged", { n: num(dec[k].seq) })}</div>}
                        </div>
                      </div>
                    );
                  })}
                </div>
              ))}
              {m.things.length > 0 && <div className="card nfcard" id="nf-things"><h2 className="h3">{t("nf_things")}</h2>
                {m.things.map((x, i) => <p key={i}>{t(x.kind === "vehicle" ? "nf_f_vehicle" : "nf_f_phone")} <b>{x.value}</b>: {x.synthetic_cases ? t("nf_thing_hit", { n: num(x.synthetic_cases) }) : t("nf_thing_none")}</p>)}</div>}
              <div className="nf-actions"><button type="button" className="btn" onClick={() => setStep(1)}>‹ {t("nf_back")}</button>
                <button type="button" className="btn primary" id="nf-next3" disabled={busy} onClick={toStation}>{t("nf_to4")} ›</button></div>
            </section>
          )}
          {step === 3 && sg && (
            <section className="card nfcard" id="nf-step4">
              <h2 className="h3">{t("nf_s4")}</h2>
              <p id="nf-suggest">{sg.suggested
                ? t("nf_suggest", { p: sg.place, s: sg.suggested.station, n: num(sg.suggested.cases || 0), store: sg.store })
                : t("nf_suggest_none", { p: sg.place || "—", store: sg.store })}</p>
              {sg.candidates.length > 1 && <p className="note">{sg.candidates.map((c) => `${c.station}: ${num(c.cases || 0)}`).join(" · ")}</p>}
              {cur && cur.in_your_limits === false && <div className="alert" id="nf-transfer">▲ {t("nf_transfer")}</div>}
              <div className="filters">
                <label className="lbl">{t("station")}<select className="select" id="nf-station" value={stn} disabled={!!asg} onChange={(e) => { setStn(e.target.value); setIo(choices.find((c) => c.station_code === e.target.value)?.officers[0]?.user_id || ""); }}>
                  {choices.map((c) => <option key={c.station_code} value={c.station_code}>{c.station} — {c.district}</option>)}</select></label>
                <label className="lbl">{t("nf_io")}<select className="select" id="nf-io" value={io} disabled={!!asg} onChange={(e) => setIo(e.target.value)}>
                  {(cur?.officers || []).map((o) => <option key={o.user_id} value={o.user_id}>{o.title}</option>)}</select></label>
                <button type="button" className="btn primary" id="nf-assign" style={{ alignSelf: "flex-end" }} disabled={busy || !stn || !io || !!asg} onClick={assign}>{t("nf_assign")}</button>
              </div>
              {choices.length === 0 && <div className="alert">{t("nf_no_station")}</div>}
              {asg && <p id="nf-assigned"><b>✓ {t("nf_assigned", { io: asg.io_title, by: asg.by_title, at: when(lang, asg.at) })}</b> <span className="note">{t("nf_logged", { n: num(asg.audit_seq) })}</span></p>}
              <div className="nf-actions"><button type="button" className="btn" onClick={() => setStep(2)}>‹ {t("nf_back")}</button>
                <button type="button" className="btn primary" id="nf-next4" disabled={!asg} onClick={() => setStep(4)}>{t("nf_to5")} ›</button></div>
            </section>
          )}
          {step === 4 && asg && (
            <section className="card nfcard" id="nf-step5">
              <h2 className="h3">{t("nf_s5")}</h2>
              <dl className="nf-sum">
                <dt>{t("station")}</dt><dd>{asg.station}{asg.transfer ? ` — ${t("nf_transfer")}` : ""}</dd>
                <dt>{t("nf_io")}</dt><dd>{asg.io_title}</dd>
                <dt>{t("nf_place_offence")}</dt><dd>{accepted.place || "—"}</dd>
                <dt>{t("nf_role_accused")}</dt><dd>{accepted.accused.map((a) => a.name).join("; ") || "—"}</dd>
                <dt>{t("nf_f_section")}</dt><dd>{accepted.sections.map((s) => s.section ? `${s.section} — ${s.act}` : s.raw).join("; ") || "—"}</dd>
                <dt>{t("nf_f_seizure")}</dt><dd>{accepted.seizures.map((s) => `${s.quantity} ${s.unit} ${s.item}`).join("; ") || "—"}</dd>
                <dt>{t("nf_decisions")}</dt><dd>{num(Object.keys(dec).length)}</dd>
              </dl>
              <p className="note">{t("nf_reg_note")}</p>
              <div className="nf-actions"><button type="button" className="btn" onClick={() => setStep(3)}>‹ {t("nf_back")}</button>
                <button type="button" className="btn primary" id="nf-register" disabled={busy} onClick={register}>{busy ? t("working") : t("nf_register")}</button></div>
            </section>
          )}
        </>
      )}
    </Frame>
  );
}

// ------------------------------------------------------------------------------------------------ registered through u-FIR
type ListRow = { case_id: string; prov_no: string; station: string; district: string; place: string; io_title: string; registered_at: string; accused: number; offence: string | null; next_stage: string | null; last_stage: string; transfer: boolean };

export function Registered() {
  const { t, lang } = useApp();
  const title = t("nav_registered");
  const L = useListState(title);
  const d = useRead<{ cases: ListRow[]; elsewhere: number }>("/intake/cases");
  return (
    <Frame group="grp_case" title={title} sentence={t("s_registered")} line="" features={["new_fir"]} scope={L.scope} onScope={() => undefined} noScope needsLists={false} howTo={[t("nf_how_3"), t("nf_stage_note")]}>
      <div style={{ marginBottom: 12 }}><Badge /></div>
      {!d.data ? <Loading r={d} /> : d.data.cases.length === 0 ? <p className="note rows-none" id="rg-none">{t("rg_none")} <Link to="/new-fir">{t("nav_new_fir")}</Link></p> : (
        <div className="tablewrap" tabIndex={0}>
          <table className="t" id="rg-table" aria-label={title}>
            <thead><tr><th>{t("rg_no")}</th><th>{t("rg_registered")}</th><th>{t("station")}</th><th>{t("nf_place_offence")}</th><th className="num">{t("nf_role_accused")}</th><th>{t("nf_io")}</th><th>{t("rg_stage")}</th><th>{t("rg_next")}</th></tr></thead>
            <tbody>
              {d.data.cases.map((c) => (
                <tr key={c.case_id}>
                  <td><Link className="caselink" to={"/registered/" + encodeURIComponent(c.case_id)}>{c.prov_no}</Link></td><td className="nowrap">{when(lang, c.registered_at)}</td><td>{c.station}</td><td>{c.place}</td>
                  <td className="num">{num(c.accused)}</td><td>{c.io_title}</td><td>{t("nf_st_" + c.last_stage)}</td><td>{c.next_stage ? t("nf_st_" + c.next_stage) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Frame>
  );
}

export function RegisteredCase() {
  const { t, lang, session } = useApp();
  const { caseId = "" } = useParams();
  const title = t("nav_registered");
  const L = useListState(title);
  const [tick, setTick] = useState(0);
  const [busy, setBusy] = useState(false);
  const [seq, setSeq] = useState<number | null>(null);
  const [err, setErr] = useState("");
  const d = useRead<IntakeCase>("/intake/cases/" + encodeURIComponent(caseId), { v: tick });
  const c = d.data;
  const mark = async (stage: string) => {
    setBusy(true); setErr("");
    try { const r = await postJson<IntakeCase>(`/intake/cases/${encodeURIComponent(caseId)}/stage`, session, { stage }); setSeq(r.audit_seq || null); setTick(tick + 1); }
    catch (e) { setErr(errText(e, t("load_failed"))); }
    setBusy(false);
  };
  return (
    <Frame group="grp_case" title={c ? `${title}: ${c.prov_no}` : title} sentence={t("s_registered_case")} line="" features={["new_fir"]} scope={L.scope} onScope={() => undefined} noScope needsLists={false} howTo={[t("nf_stage_note"), t("nf_how_3")]}>
      <div style={{ marginBottom: 12 }}><Badge /> <Link to="/registered" className="backlink" style={{ marginLeft: 12 }}>‹ {t("nav_registered")}</Link></div>
      {d.restricted ? <RestrictedBox r={d.restricted} /> : d.notFound ? <div className="alert" role="alert">{t("not_found")}</div> : !c ? <Loading r={d} /> : (
        <>
          {err && <div className="alert" role="alert">{err}</div>}
          <div className="card nfcard" id="rc-sum">
            <dl className="nf-sum">
              <dt>{t("rg_no")}</dt><dd><b>{c.prov_no}</b> <span className="note">({t("rg_prov")})</span></dd>
              <dt>{t("station")}</dt><dd>{c.station} — {c.district}{c.transfer ? ` · ${t("nf_transfer")}` : ""}</dd>
              <dt>{t("nf_place_offence")}</dt><dd>{c.place || "—"}</dd>
              <dt>{t("nf_role_accused")}</dt><dd>{(c.facts.accused || []).map((a: any) => `${a.accused_index ? "A-" + a.accused_index + " " : ""}${a.name}${a.relation_name ? `, ${a.relation_type && a.relation_type !== "unknown" ? a.relation_type : t("nf_rel")} ${a.relation_name}` : ""}`).join("; ") || "—"}</dd>
              <dt>{t("nf_f_section")}</dt><dd>{(c.facts.sections || []).map((s: any) => s.section ? `${s.section} — ${s.act}` : s.raw).join("; ") || "—"}</dd>
              <dt>{t("nf_f_seizure")}</dt><dd>{(c.facts.seizures || []).map((s: any) => `${s.quantity} ${s.unit} ${s.item}`).join("; ") || "—"}</dd>
              <dt>{t("nf_io")}</dt><dd>{c.io_title}</dd>
              <dt>{t("nf_decisions")}</dt><dd>{num(c.decisions.length)}{c.decisions.length ? ": " + c.decisions.map((x: any) => t("nf_d_" + x.decision)).join(", ") : ""}</dd>
            </dl>
          </div>
          <div className="infonote" id="rc-stage-note">{t("nf_stage_note")}</div>
          <ol className="timeline" id="rc-timeline">
            {c.stages.map((s) => (
              <li key={s.stage} className={s.done ? "done" : s.next ? "next" : ""} data-stage={s.stage}>
                <span className="dot" aria-hidden="true">{s.done ? "✓" : s.next ? "▶" : "○"}</span>
                <div>
                  <b>{t("nf_st_" + s.stage)}</b>{" "}
                  {s.done ? <span className="note">{t("rc_done_by", { by: s.by_title || "", at: when(lang, s.at) })}</span> : s.next ? <span className="tag prim">{t("rc_next")}</span> : <span className="note">{t("rc_pending")}</span>}
                  {s.next && <div style={{ marginTop: 8 }}><button type="button" className="btn primary" id="rc-mark" disabled={busy} onClick={() => mark(s.stage)}>{t("rc_mark", { s: t("nf_st_" + s.stage) })}</button></div>}
                </div>
              </li>
            ))}
          </ol>
          {seq && <p className="note" id="rc-logged">{t("nf_logged", { n: num(seq) })}</p>}
          <p className="note">{t("rc_nothing_auto")}</p>
        </>
      )}
    </Frame>
  );
}
