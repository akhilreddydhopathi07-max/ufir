// Every read goes to the u-FIR API with the signed-in demo user's three headers, exactly as the API already expects
// (src/api/main.py: X-Role, X-Jurisdiction, X-User). Role scope is applied by the service, never here.
export type Session = { user_id: string; title: string; role: "HQ" | "DS" | "CI" | "SI"; jurisdiction: string | null };
export type DemoUser = Session;
export type Store = { kind: "register" | "synthetic"; label: string };
export type Station = { code: string; station: string; district: string | null };
export type Restricted = { restricted: true; district?: string | null; message: string; message_te?: string };

export class ApiError extends Error {
  status: number;
  body: unknown;
  constructor(status: number, body: unknown) {
    super(`API ${status}`);
    this.status = status;
    this.body = body;
  }
  get restricted(): Restricted | null {
    const b = this.body as Restricted | null;
    return this.status === 403 && b && b.restricted ? b : null;
  }
}

function headers(s: Session | null): Record<string, string> {
  if (!s) return {};
  const h: Record<string, string> = { "X-Role": s.role, "X-User": s.user_id };
  if (s.jurisdiction) h["X-Jurisdiction"] = s.jurisdiction;
  return h;
}

export async function get<T>(path: string, s: Session | null, params?: Record<string, string | null | undefined>): Promise<T> {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params || {})) if (v) q.set(k, v);
  const url = path + (q.toString() ? "?" + q.toString() : "");
  const r = await fetch(url, { headers: headers(s) });
  let body: unknown = null;
  try {
    body = await r.json();
  } catch {
    body = null;
  }
  if (!r.ok) throw new ApiError(r.status, body);
  return body as T;
}

export type SummaryRow = { key: string; cases: number; litres: number; kgs: number; vehicles: number; arrested: number; to_be_arrested: number; first: string; last: string };
export type Summary = { group_by: string; rows: SummaryRow[]; total: Omit<SummaryRow, "key" | "first" | "last">; stations_in_scope: number };
export type Status = { ok: boolean; reason?: string | null; as_of?: string | null; features_on: string[] };
export type Me = { user_id: string; role: string; jurisdiction: string; stations: string[]; district: string | null };

export type Generated = { url: string; filename: string; seq: number | null; layout: string | null; forms: number | null; rows: number | null };

/** A logged action (a generated form or case file). One POST writes exactly one audit entry in the service; never called on page load. */
export async function post(path: string, s: Session | null, params?: Record<string, string | number | null | undefined>): Promise<Generated> {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params || {})) if (v !== null && v !== undefined && v !== "") q.set(k, String(v));
  const r = await fetch(path + (q.toString() ? "?" + q.toString() : ""), { method: "POST", headers: headers(s) });
  if (!r.ok) {
    let body: unknown = null;
    try { body = await r.json(); } catch { body = null; }
    throw new ApiError(r.status, body);
  }
  const blob = await r.blob();
  const cd = r.headers.get("Content-Disposition") || "";
  const m = /filename="([^"]+)"/.exec(cd);
  const n = (h: string) => (r.headers.get(h) ? Number(r.headers.get(h)) : null);
  return { url: URL.createObjectURL(blob), filename: m ? m[1] : "download", seq: n("X-Audit-Seq"), layout: r.headers.get("X-Layout"), forms: n("X-Forms"), rows: n("X-Rows") };
}

export type CaseRow = { case_id: string; station: string; district: string; cr_no: string; fir_date: string; station_code: string; n_accused: number | null; vehicle: boolean; nature: string | null };

/** New FIR flow: a JSON action or read-with-body (POST). The service decides what is logged. */
export async function postJson<T>(path: string, s: Session | null, body: unknown): Promise<T> {
  const r = await fetch(path, { method: "POST", headers: { ...headers(s), "Content-Type": "application/json" }, body: JSON.stringify(body) });
  let out: unknown = null;
  try { out = await r.json(); } catch { out = null; }
  if (!r.ok) throw new ApiError(r.status, out);
  return out as T;
}

/** New FIR flow: the chosen file as the raw request body, its name in a header. The server reads it and does not store it. */
export async function postFile<T>(path: string, s: Session | null, file: File): Promise<T> {
  const r = await fetch(path, { method: "POST", headers: { ...headers(s), "X-File-Name": encodeURIComponent(file.name), "Content-Type": "application/octet-stream" }, body: file });
  let out: unknown = null;
  try { out = await r.json(); } catch { out = null; }
  if (!r.ok) throw new ApiError(r.status, out);
  return out as T;
}

/** Jury round: a logged action whose request is JSON and whose answer is a file (a custom form, a built report). One audit entry. */
export async function postJsonFile(path: string, s: Session | null, body: unknown, params?: Record<string, string | null | undefined>): Promise<Generated> {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params || {})) if (v) q.set(k, v);
  const r = await fetch(path + (q.toString() ? "?" + q.toString() : ""), { method: "POST", headers: { ...headers(s), "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) {
    let b: unknown = null;
    try { b = await r.json(); } catch { b = null; }
    throw new ApiError(r.status, b);
  }
  const blob = await r.blob();
  const m = /filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "");
  const n = (h: string) => (r.headers.get(h) ? Number(r.headers.get(h)) : null);
  return { url: URL.createObjectURL(blob), filename: m ? m[1] : "download.docx", seq: n("X-Audit-Seq"), layout: r.headers.get("X-Layout"), forms: null, rows: null };
}

/** Jury round: JSON request with a method other than POST (PUT to change, DELETE to remove a custom form). */
export async function sendJson<T>(method: "PUT" | "DELETE", path: string, s: Session | null, body?: unknown): Promise<T> {
  const r = await fetch(path, { method, headers: { ...headers(s), "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  let out: unknown = null;
  try { out = await r.json(); } catch { out = null; }
  if (!r.ok) throw new ApiError(r.status, out);
  return out as T;
}
