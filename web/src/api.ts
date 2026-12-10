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
