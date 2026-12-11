import { useState, type ReactNode } from "react";
import { post, type Generated } from "../api";
import { num } from "../i18n";
import { useApp } from "../state";
import { Dialog, RestrictedBox, splitFirst, useRead } from "../ui";

type Field = { key: string; label: string; value: string | null; source: string | null; status: "filled" | "blank" | "never" };
export type Preview = { title: string; fields: Field[]; notes?: string[]; counts: { fields: number; filled: number; blank: number; never: number }; error?: string };
type FormRef = { form: string; accused: { index: number; name: string }[] | null };
type Ckl = { rows: { form: string; accused_index: number | null; accused: string | null; applies: boolean; why_not: string; counts: Preview["counts"] | null; generated_seq: number | null }[]; case_file_seq?: number | null };

const P16 = ["fir", "chargesheet", "vehicle"];             // the first three forms; the rest are the six further forms (P20)
const WHY: Record<string, string> = { "needs a seized vehicle": "ckl_why_vehicle", "needs an accused listed as arrested": "ckl_why_arrest", "needs a named accused": "ckl_why_named",
  "needs an accused listed as to be arrested": "ckl_why_toarrest", "prepared per station and month, not per case": "ckl_why_station" };

function useTitle() {
  const { t } = useApp();
  return (form: string, fallback?: string) => (t("form_" + form) !== "form_" + form ? t("form_" + form) : fallback || form);
}

function FormCard({ caseId, f, onPreview }: { caseId: string; f: FormRef; onPreview: (form: string, idx: number | null) => void }) {
  const { t } = useApp();
  const title = useTitle();
  const [idx, setIdx] = useState<number | null>(f.accused && f.accused.length ? f.accused[0].index : null);
  const pv = useRead<Preview>(`/cases/${encodeURIComponent(caseId)}/forms/${f.form}/preview`, { accused: idx });   // a preview writes nothing
  const cn = pv.data?.counts;
  const sel = `acc-${f.form}`;
  return (
    <div className="card pad formcard" data-form={f.form}>
      <h3>{title(f.form, pv.data?.title)}</h3>
      {f.accused && f.accused.length > 0 && (
        <label htmlFor={sel} className="note">{t("f20_accused")}{" "}
          <select id={sel} className="select" value={idx ?? ""} onChange={(e) => setIdx(Number(e.target.value))}>
            {f.accused.map((a) => <option key={a.index} value={a.index}>A-{a.index} {a.name}</option>)}
          </select>
        </label>
      )}
      <div className="fill" aria-hidden="true"><i style={{ width: cn && cn.fields ? `${(100 * cn.filled) / cn.fields}%` : "0%" }} /></div>
      <div className="note">{cn ? t("prefilled", { a: cn.filled, n: cn.fields }) : pv.restricted ? "" : t("loading")}</div>
      {pv.restricted && <RestrictedBox r={pv.restricted} />}
      <div style={{ marginTop: "auto" }}><button type="button" className="btn primary" disabled={!cn} onClick={() => onPreview(f.form, idx)}>{t("preview")}</button></div>
    </div>
  );
}

/** A form's preview (every field, its value or "to be filled by officer" or "never pre-filled", its source), Generate (one audit entry) and Download.
 *  Used by a case's Department forms and by the destruction proposal; opening it writes nothing. */
export function FormDialog({ title, previewPath, params, generatePath, more, out, onOut, onClose, head }: {
  title: (fallback?: string) => string; previewPath: string; params: Record<string, string | number | null>; generatePath: string; more: boolean;
  out: Generated | undefined; onOut: (g: Generated) => void; onClose: () => void; head?: (p: Preview & { n_rows?: number }) => ReactNode;
}) {
  const { t, session } = useApp();
  const pv = useRead<Preview & { n_rows?: number }>(previewPath, params);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(false);
  const generate = async () => {                           // the one logged action here: one POST, one audit entry
    setBusy(true); setErr(false);
    try { onOut(await post(generatePath, session, params)); } catch { setErr(true); }
    setBusy(false);
  };
  const cn = pv.data?.counts;
  const pill = (f: Field) => (f.status === "blank" ? t("blank") : more && f.label.includes("officer writes this") ? t("never_officer") : t("never"));
  return (
    <Dialog title={title(pv.data?.title)} onClose={onClose} wide>
      {pv.restricted && <RestrictedBox r={pv.restricted} />}
      {!pv.data && !pv.restricted && <p className="note">{pv.failed || pv.off ? t("not_found") : t("loading")}</p>}
      {pv.data && cn && (
        <>
          {head && head(pv.data)}
          <p className="note">{t("form_counts", { n: cn.fields, a: cn.filled, b: cn.blank, c: cn.never })} · {t("src_hover")}</p>
          {more && (pv.data.notes || []).map((n, i) => <p key={i} className="note">{n}</p>)}
          <div className="rowbtns">
            <button type="button" className="btn primary" id="btn-generate" disabled={busy} onClick={generate}>{busy ? t("working") : t("generate")}</button>
            {out && <a className="btn" id="btn-download" href={out.url} download={out.filename}>{t("download")}</a>}
          </div>
          {err && <div className="alert" role="alert">{t("gen_failed")}</div>}
          {out && <div className="ok" id="gen-line" role="status">{t("generated_line", { n: out.seq === null ? "—" : num(out.seq) })} {t(out.layout === "department" ? "layout_dept" : "layout_rebuilt")}</div>}
          <div className="tablewrap inner" tabIndex={0}>
            <table className="t">
              <thead><tr><th>{t("f_field")}</th><th>{t("f_value")}</th><th>{t("f_source")}</th></tr></thead>
              <tbody>
                {pv.data.fields.map((f) => (
                  <tr key={f.key}>
                    <td>{f.label}</td>
                    <td style={{ overflowWrap: "anywhere" }}>{f.status === "filled" ? <span title={f.source || ""}>{f.value}</span> : <span className="pill">{pill(f)}</span>}</td>
                    <td>{f.source || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Dialog>
  );
}

function PreviewDialog({ caseId, form, idx, out, onOut, onClose }: { caseId: string; form: string; idx: number | null; out: Generated | undefined; onOut: (g: Generated) => void; onClose: () => void }) {
  const title = useTitle();
  const id = encodeURIComponent(caseId);
  return <FormDialog title={(fb) => title(form, fb)} previewPath={`/cases/${id}/forms/${form}/preview`} generatePath={`/cases/${id}/forms/${form}`}
    params={{ accused: idx }} more={!P16.includes(form)} out={out} onOut={onOut} onClose={onClose} />;
}

export default function CaseForms({ caseId }: { caseId: string }) {
  const { t, session, status } = useApp();
  const title = useTitle();
  const on = (f: string) => !!status && status.features_on.includes(f);
  const forms = useRead<{ forms: FormRef[] }>(`/cases/${encodeURIComponent(caseId)}/forms`);
  const [open, setOpen] = useState<{ form: string; idx: number | null } | null>(null);
  const [outs, setOuts] = useState<Record<string, Generated>>({});
  const [zip, setZip] = useState<Generated | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(false);
  const nonce = Object.keys(outs).length + (zip ? 1 : 0);    // the checklist is read again after something is generated
  const ckl = useRead<Ckl>(on("checklist") ? `/cases/${encodeURIComponent(caseId)}/checklist` : null, { _: nonce });
  const caseFile = async () => {                           // one POST, ONE audit entry for the batch
    setBusy(true); setErr(false);
    try { setZip(await post(`/cases/${encodeURIComponent(caseId)}/case-file`, session)); } catch { setErr(true); }
    setBusy(false);
  };
  if (forms.restricted) return <RestrictedBox r={forms.restricted} />;
  if (!forms.data) return <p className="note">{forms.failed ? t("load_failed") : t("loading")}</p>;
  const first = forms.data.forms.filter((f) => P16.includes(f.form));
  const more = forms.data.forms.filter((f) => !P16.includes(f.form));
  const rows = ckl.data?.rows || [];
  const gen = (r: Ckl["rows"][number]) => (r.generated_seq ? num(r.generated_seq) : ckl.data?.case_file_seq && r.applies ? t("ckl_in_file", { s: num(ckl.data.case_file_seq) }) : "");
  const key = open ? `${open.form}|${open.idx}` : "";
  return (
    <div>
      <p className="note" style={{ marginBottom: 12 }}>{t("forms_note")}</p>
      {first.length === 0 && <p className="note">{t("no_forms")}</p>}
      <div className="formgrid">{first.map((f) => <FormCard key={f.form} caseId={caseId} f={f} onPreview={(form, idx) => setOpen({ form, idx })} />)}</div>
      {more.length > 0 && (
        <>
          <hr className="divider" />
          <div className="h3">{t("f20_head")}</div>
          <p className="note" style={{ marginBottom: 12 }}>{splitFirst(t("f20_note2"))[0]}</p>
          <div className="formgrid">{more.map((f) => <FormCard key={f.form} caseId={caseId} f={f} onPreview={(form, idx) => setOpen({ form, idx })} />)}</div>
          {splitFirst(t("f20_note2"))[1] && (
            <details className="read"><summary>{t("how_to_read")}</summary><p style={{ marginTop: 8 }}>{splitFirst(t("f20_note2"))[1]}</p></details>
          )}
        </>
      )}
      {on("case_file") && (
        <>
          <hr className="divider" />
          <div className="h3">{t("cf_head")}</div>
          <p className="note" style={{ marginBottom: 12 }}>{t("cf_note")}</p>
          <div className="rowbtns">
            <button type="button" className="btn" id="btn-casefile" disabled={busy} onClick={caseFile}>{busy ? t("working") : t("cf_make")}</button>
            {zip && <a className="btn" href={zip.url} download={zip.filename}>{t("cf_download")}</a>}
          </div>
          {err && <div className="alert" role="alert" style={{ marginTop: 10 }}>{t("gen_failed")}</div>}
          {zip && <div className="ok" id="cf-line" role="status" style={{ marginTop: 10 }}>{t("cf_done", { n: zip.forms === null ? "—" : num(zip.forms), s: zip.seq === null ? "—" : num(zip.seq) })}</div>}
        </>
      )}
      {on("checklist") && rows.length > 0 && (
        <>
          <hr className="divider" />
          <div className="h3">{t("ckl_head")}</div>
          <p className="note" style={{ marginBottom: 12 }}>{t("ckl_note")}</p>
          <div className="tablewrap" tabIndex={0}>
            <table className="t" id="checklist">
              <thead><tr><th>{t("ckl_doc")}</th><th>{t("ckl_applies")}</th><th className="num">{t("ckl_filled")}</th><th className="num">{t("ckl_officer")}</th><th className="num">{t("ckl_never")}</th><th>{t("ckl_gen")}</th></tr></thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    <td>{title(r.form)}{r.accused ? ` — A-${r.accused_index} ${r.accused}` : ""}</td>
                    <td>{r.applies ? t("yes") : <>{t("ckl_no")}{WHY[r.why_not] && <span className="under">{t(WHY[r.why_not])}</span>}</>}</td>
                    <td className="num">{r.counts ? num(r.counts.filled) : ""}</td><td className="num">{r.counts ? num(r.counts.blank) : ""}</td><td className="num">{r.counts ? num(r.counts.never) : ""}</td>
                    <td>{gen(r)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {open && <PreviewDialog caseId={caseId} form={open.form} idx={open.idx} out={outs[key]} onOut={(g) => setOuts((o) => ({ ...o, [key]: g }))} onClose={() => setOpen(null)} />}
    </div>
  );
}
