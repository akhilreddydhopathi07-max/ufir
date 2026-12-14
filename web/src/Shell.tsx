import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { get } from "./api";
import AskWidget from "./AskWidget";
import { Icon, Logo } from "./Icon";
import { roleLabel } from "./i18n";
import { LangSwitch, StoreBadge, ThemeSwitch } from "./Login";
import { GROUPS, HOME, groupOf, visible, type NavItem } from "./nav";
import { useApp } from "./state";

/** "All 14 stations" for HQ, "<district> district" for a district officer, the station's name for an SI: as v2 shows it. */
export function useScope(): { role: string; scope: string; line: string } {
  const { session, me, stations, lang, t } = useApp();
  const role = roleLabel(lang, session?.role || "");
  let scope = "";
  if (session?.role === "HQ") scope = me ? t("all_stations", { n: me.stations.length }) : "";
  else if (session?.role === "SI") scope = stations.find((s) => s.code === session.jurisdiction)?.station || session.jurisdiction || "";
  else if (session?.role === "DS") scope = t("district_sfx", { d: session.jurisdiction || "" });
  else scope = me?.jurisdiction || session?.jurisdiction || "";
  return { role, scope, line: scope ? `${role} · ${scope}` : role };
}

function Item({ item }: { item: NavItem }) {
  const { t } = useApp();
  const label = t(item.label);
  const ref = useRef<HTMLAnchorElement>(null);
  const loc = useLocation();
  useEffect(() => {
    const el = ref.current;
    if (el && el.classList.contains("active") && el.scrollIntoView) el.scrollIntoView({ block: "nearest" });
  }, [loc.pathname]);
  return (
    <NavLink ref={ref} to={item.path} end={item.path === "/" || item.path === "/review" || item.path === "/patterns"} className={({ isActive }) => "navitem" + (isActive ? " active" : "")} title={label}>
      <Icon name={item.icon} />
      <span>{label}</span>
    </NavLink>
  );
}

function Profile() {
  const { session, signOut, t } = useApp();
  const { line, role, scope } = useScope();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", close); };
  }, [open]);
  if (!session) return null;
  return (
    <div className="profile" ref={ref}>
      <button type="button" aria-haspopup="true" aria-expanded={open} title={`${t("profile")}: ${session.title}`} onClick={() => setOpen(!open)}>
        <span className="avatar"><Icon name="user" /></span>
        <span className="who"><b>{role}</b><span>{scope}</span></span>
      </button>
      {open && (
        <div className="card menu fade">
          <b>{session.title}</b>
          <span className="note">{line}</span>
          <button type="button" className="btn" onClick={signOut}><Icon name="signout" /> {t("sign_out")}</button>
        </div>
      )}
    </div>
  );
}

export default function Shell({ children }: { children: ReactNode }) {
  const { t, session, status, store } = useApp();
  const nav = useNavigate();
  const [min, setMin] = useState(() => { try { return window.localStorage.getItem("ufir.sidebar") === "min"; } catch { return false; } });
  const [q, setQ] = useState("");
  const loc = useLocation();
  // Sidebar groups: open or closed per browser; the group holding the current page opens when you arrive on it.
  const [open, setOpen] = useState<Set<string>>(() => { try { return new Set(JSON.parse(window.localStorage.getItem("ufir.groups") || "[]")); } catch { return new Set(); } });
  const keep = (n: Set<string>) => { setOpen(n); try { window.localStorage.setItem("ufir.groups", JSON.stringify([...n])); } catch { /* not kept */ } };
  const toggle = (k: string) => { const n = new Set(open); if (n.has(k)) n.delete(k); else n.add(k); keep(n); };
  const cur = groupOf(loc.pathname);
  // Arriving in another group opens that group and closes the others; within a group, your own toggles stand (and are kept per browser).
  useEffect(() => { if (cur && !(open.size === 1 && open.has(cur))) keep(new Set([cur])); }, [cur]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (loc.pathname === "/cases") setQ(new URLSearchParams(loc.search).get("q") || ""); }, [loc.pathname, loc.search]);
  const role = session?.role || "";
  const on = status ? status.features_on : null;
  // jury round: on a phone-width screen the sidebar always shows as icons (the same "min" layout the pin button gives), so the page keeps its width
  const [narrow, setNarrow] = useState(() => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(max-width: 760px)").matches);
  useEffect(() => {
    if (!window.matchMedia) return;
    const m = window.matchMedia("(max-width: 760px)");
    const f = () => setNarrow(m.matches);
    m.addEventListener("change", f);
    return () => m.removeEventListener("change", f);
  }, []);
  const mini = min || narrow;
  const pin = (m: boolean) => { setMin(m); try { window.localStorage.setItem("ufir.sidebar", m ? "min" : "pinned"); } catch { /* not kept */ } };
  // The search box finds a register case by Cr. No. or case ID; with the New FIR switch on it also finds a provisional number
  // (within the officer's stations) and opens that case's life-cycle page. A read only: nothing is logged.
  const search = async (e: FormEvent) => {
    e.preventDefault();
    const s = q.trim();
    if (!s) return;
    if (on && on.includes("new_fir")) {
      try {
        const r = await get<{ cases: { case_id: string; prov_no: string }[] }>("/intake/cases", session);
        const hit = r.cases.find((c) => c.prov_no.toLowerCase() === s.toLowerCase());
        if (hit) { nav("/registered/" + encodeURIComponent(hit.case_id)); return; }
      } catch { /* fall through to the register search */ }
    }
    nav("/cases?q=" + encodeURIComponent(s));
  };
  const reg = store?.kind === "register";
  return (
    <div className={"shell" + (mini ? " min" : "") + (narrow ? " narrow" : "")}>
      <a className="skip" href="#content">{t("skip")}</a>
      <header className="header">
        <Link to="/" className="brand">
          <Logo />
          <span><b>u-FIR</b><span>{t("app_sub")}</span></span>
        </Link>
        <form className="search" role="search" onSubmit={search}>
          <Icon name="search" />
          <label className="sr" htmlFor="q">{t("search_ph")}</label>
          <input id="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("search_ph")} autoComplete="off" />
        </form>
        <div className="header-tools">
          <StoreBadge />
          <LangSwitch />
          <ThemeSwitch />
          <Profile />
        </div>
      </header>
      <aside className="sidebar card" aria-label={t("sidebar")}>
        <div className="navtop"><Item item={HOME} /></div>
        <nav aria-label={t("menu")}>
          {GROUPS.map((g) => {
            const items = g.items.filter((i) => visible(i, role, on));
            if (!items.length) return null;
            const isOpen = mini || open.has(g.key);
            const id = "grp-" + g.key;
            return (
              <div key={g.key} className={"navgroup" + (isOpen ? " open" : "")}>
                <button type="button" className="group" aria-expanded={isOpen} aria-controls={id} onClick={() => toggle(g.key)} title={t(g.label)}>
                  <span>{t(g.label)}</span><Icon name="down" size={18} />
                </button>
                <div id={id} role="group" aria-label={t(g.label)} hidden={!isOpen}>{items.map((i) => <Item key={i.key} item={i} />)}</div>
              </div>
            );
          })}
        </nav>
        <div className="pinrow">
          <button type="button" className="navitem" onClick={() => pin(!min)} title={t(min ? "pin" : "unpin")} aria-label={t(min ? "pin" : "unpin")}>
            <Icon name="pinbar" />
            <span>{t(min ? "pin" : "unpin")}</span>
          </button>
        </div>
      </aside>
      <div className="main">
        <main className="content" id="content">{children}</main>
        <AskWidget />
        <footer className="footer" id="page-footer">{t(loc.pathname === "/new-fir" ? "nf_footer_new" : loc.pathname === "/registered" || loc.pathname.startsWith("/registered/") ? "nf_footer_reg" : reg ? "register_footer" : "synthetic_footer")}</footer>
      </div>
    </div>
  );
}

export function PageHead({ crumbs, title, sentence, crumbLinks }: { crumbs: string[]; title: string; sentence: string; crumbLinks?: (string | null)[] }) {
  const { t } = useApp();
  const { line } = useScope();
  return (
    <div className="page-band">
      <nav className="crumbs" aria-label="Breadcrumb">
        {crumbs.map((c, i) => (
          <span key={i} style={{ display: "inline-flex", gap: 8, alignItems: "center" }}>
            {i > 0 && <Icon name="chevron" size={16} />}
            {i < crumbs.length - 1 && (i === 0 || (crumbLinks && crumbLinks[i])) ? <Link to={(crumbLinks && crumbLinks[i]) || "/"}>{c}</Link> : <span aria-current={i === crumbs.length - 1 ? "page" : undefined}>{c}</span>}
          </span>
        ))}
      </nav>
      <div className="page-head">
        <div>
          <h1>{title}</h1>
          <p>{sentence}</p>
        </div>
        <span className="scope" title={t("scope")}><Icon name="badge" size={20} /> {line}</span>
      </div>
    </div>
  );
}
