// The sidebar. An item is hidden when its role may not use it or when its feature is switched off in src/insights/registry.py
// (read from /insights/status).
export type NavItem = { key: string; label: string; path: string; icon: string; features?: string[]; roles?: string[] };
export type NavGroup = { key: string; label: string; items: NavItem[] };

export const HOME: NavItem = { key: "home", label: "nav_home", path: "/", icon: "home" };

export const GROUPS: NavGroup[] = [
  { key: "case", label: "grp_case", items: [
    { key: "cases", label: "nav_cases", path: "/cases", icon: "folder" },
    { key: "forms", label: "nav_dept_forms", path: "/forms", icon: "doc" },
    { key: "ask", label: "nav_ask", path: "/ask", icon: "chat" },
    { key: "newfir", label: "nav_new_fir", path: "/new-fir", icon: "doc", features: ["new_fir"] },
    { key: "registered", label: "nav_registered", path: "/registered", icon: "list", features: ["new_fir"] },
  ] },
  { key: "review", label: "grp_review", items: [
    { key: "review_all", label: "j_nav_review_all", path: "/review", icon: "list", features: ["pending", "leads", "habitual", "quantity", "substance", "coords", "charging"] },
    { key: "pending", label: "ck_pending", path: "/review/pending-arrests", icon: "clock", features: ["pending"] },
    { key: "leads", label: "nav_no_accused", path: "/review/no-named-accused", icon: "userq", features: ["leads"] },
    { key: "habitual", label: "nav_repeat", path: "/review/repeat-accused", icon: "repeat", features: ["habitual"] },
    { key: "quantity", label: "ck_quantity", path: "/review/quantity", icon: "scale", features: ["quantity"] },
    { key: "substance", label: "ck_substance", path: "/review/substance", icon: "flask", features: ["substance"] },
    { key: "coords", label: "ck_coords", path: "/review/shared-coordinates", icon: "pin", features: ["coords"] },
    { key: "charging", label: "ck_charging", path: "/review/charging", icon: "book", features: ["charging"] },
    { key: "health", label: "ck_health", path: "/review/register-health", icon: "pulse", features: ["health"] },
  ] },
  { key: "patterns", label: "grp_patterns", items: [
    { key: "patterns_all", label: "j_nav_patterns_all", path: "/patterns", icon: "compass" },
    { key: "hotspots", label: "nav_hotspots", path: "/patterns/hotspots", icon: "target" },
    { key: "next", label: "pt_next", path: "/patterns/where-next", icon: "compass", features: ["forecast"] },
    { key: "belts", label: "pt_belts", path: "/patterns/belts", icon: "layers", features: ["belts"] },
    { key: "movement", label: "pt_movement", path: "/patterns/movement", icon: "route", features: ["movement"] },
    { key: "groups", label: "pt_groups", path: "/patterns/groups", icon: "group", features: ["groups"] },
    { key: "words", label: "pt_words", path: "/patterns/words", icon: "tag", features: ["brand", "hazard"] },
    { key: "units", label: "pt_units", path: "/patterns/units", icon: "badge", features: ["units"], roles: ["HQ"] },
    { key: "spikes", label: "pt_spikes", path: "/patterns/spikes", icon: "bell", features: ["spikes"] },
  ] },
  { key: "reports", label: "grp_reports", items: [
    { key: "scorecard", label: "rp_scorecard", path: "/reports/scorecard", icon: "card", features: ["scorecard"] },
    { key: "monthly", label: "rp_monthly", path: "/reports/monthly", icon: "calendar", features: ["monthly_report"] },
    { key: "digest", label: "rp_digest", path: "/reports/digest", icon: "list", features: ["digest"] },
    { key: "builder", label: "j_nav_builder", path: "/reports/builder", icon: "doc" },
  ] },
  { key: "trust", label: "grp_trust", items: [
    { key: "components", label: "nav_ai", path: "/trust/ai-components", icon: "chip", features: ["ai_components"] },
    { key: "audit", label: "nav_audit", path: "/trust/audit", icon: "shield" },
  ] },
];

/** Visible when the role may use it and at least one of its features is on. Until the switches are known, feature items stay hidden. */
export function visible(item: NavItem, role: string, featuresOn: string[] | null): boolean {
  if (item.roles && !item.roles.includes(role)) return false;
  if (!item.features) return true;
  return !!featuresOn && item.features.some((f) => featuresOn.includes(f));
}

export const ALL_ITEMS: NavItem[] = [HOME, ...GROUPS.flatMap((g) => g.items)];

/** The sidebar group a path belongs to (a case page belongs to Case work). */
export function groupOf(path: string): string | null {
  for (const g of GROUPS) if (g.items.some((i) => path === i.path || path.startsWith(i.path + "/"))) return g.key;
  return null;
}

/** v2 deep links: ?page=checks&sec=<key> and ?page=patterns&sec=<key> (and ?page=hotspots) go to the matching v3 page. */
export const V2_SECTIONS: Record<string, Record<string, string>> = {
  checks: { health: "/review/register-health", pending: "/review/pending-arrests", leads: "/review/no-named-accused", habitual: "/review/repeat-accused",
    quantity: "/review/quantity", substance: "/review/substance", coords: "/review/shared-coordinates", charging: "/review/charging" },
  patterns: { next: "/patterns/where-next", belts: "/patterns/belts", movement: "/patterns/movement", groups: "/patterns/groups", words: "/patterns/words",
    units: "/patterns/units", spikes: "/patterns/spikes" },
  reports: { scorecard: "/reports/scorecard", monthly: "/reports/monthly", digest: "/reports/digest" },
};
