// English / Telugu strings. base.json is generated from src/ui/i18n.py (tools/export_i18n.py); v3.json holds only new strings;
// jury.json holds only the strings new in the jury round (keys start with "j_").
import base from "./strings/base.json";
import jury from "./strings/jury.json";
import v3 from "./strings/v3.json";

export type Lang = "en" | "te";
type Pair = string[];
const TABLES = base as unknown as Record<string, Record<string, Pair>>;
const V3 = v3 as unknown as Record<string, Pair>;
const JURY = jury as unknown as Record<string, Pair>;

export function tr(lang: Lang, key: string, vars?: Record<string, string | number>): string {
  const pair = JURY[key] || V3[key] || TABLES.V2[key] || TABLES.T[key];
  let s = pair ? pair[lang === "te" ? 1 : 0] : key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
  return s;
}

export function roleLabel(lang: Lang, role: string): string {
  const p = TABLES.ROLE_LABEL[role];
  return p ? p[lang === "te" ? 1 : 0] : role;
}

const NUM = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
/** Whole numbers with thousands separators, rounded as v2 rounds them (Python's format: an exact half goes to the even number). */
export function num(n: number | null | undefined): string {
  const x = n || 0;
  let r = Math.round(x);
  if (Math.abs(x % 1) === 0.5 && r % 2 !== 0) r -= 1;
  return NUM.format(r);
}

const MONTHS: Record<Lang, string[]> = {
  en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  te: ["జన", "ఫిబ్ర", "మార్చి", "ఏప్రి", "మే", "జూన్", "జూలై", "ఆగ", "సెప్టెం", "అక్టో", "నవం", "డిసెం"],
};
/** "2026-09" -> "Sep 2026"; "2026-09-03" -> "3 Sep 2026". */
export function date(lang: Lang, iso: string | null | undefined): string {
  if (!iso) return "";
  const [y, m, d] = iso.split("-");
  const mon = MONTHS[lang][Number(m) - 1] || m;
  return d ? `${Number(d)} ${mon} ${y}` : `${mon} ${y}`;
}
