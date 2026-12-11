import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { Icon, Logo } from "./Icon";
import { roleLabel } from "./i18n";
import { LangSwitch, StoreBadge, ThemeSwitch } from "./Login";
import { GROUPS, HOME, visible, type NavItem } from "./nav";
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
    <NavLink ref={ref} to={item.path} end={item.path === "/"} className={({ isActive }) => "navitem" + (isActive ? " active" : "")} title={label}>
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
      <button type="button" aria-haspopup="true" aria-expanded={open} aria-label={`${t("profile")}: ${session.title}`} title={session.title} onClick={() => setOpen(!open)}>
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
  useEffect(() => { if (loc.pathname === "/cases") setQ(new URLSearchParams(loc.search).get("q") || ""); }, [loc.pathname, loc.search]);
  const role = session?.role || "";
  const on = status ? status.features_on : null;
  const pin = (m: boolean) => { setMin(m); try { window.localStorage.setItem("ufir.sidebar", m ? "min" : "pinned"); } catch { /* not kept */ } };
  const search = (e: FormEvent) => { e.preventDefault(); if (q.trim()) nav("/cases?q=" + encodeURIComponent(q.trim())); };
  const reg = store?.kind === "register";
  return (
    <div className={"shell" + (min ? " min" : "")}>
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
      <aside className="sidebar card">
        <nav aria-label={t("menu")}>
          <Item item={HOME} />
          {GROUPS.map((g) => {
            const items = g.items.filter((i) => visible(i, role, on));
            if (!items.length) return null;
            return (
              <div key={g.key} role="group" aria-label={t(g.label)}>
                <div className="group">{t(g.label)}</div>
                {items.map((i) => <Item key={i.key} item={i} />)}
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
        <footer className="footer">{t(reg ? "register_footer" : "synthetic_footer")}</footer>
      </div>
    </div>
  );
}

export function PageHead({ crumbs, title, sentence, crumbLinks }: { crumbs: string[]; title: string; sentence: string; crumbLinks?: (string | null)[] }) {
  const { t } = useApp();
  const { line } = useScope();
  return (
    <>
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
    </>
  );
}
