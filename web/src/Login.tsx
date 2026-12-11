import { useMemo, useState } from "react";
import type { DemoUser } from "./api";
import { Icon, Logo } from "./Icon";
import { useApp } from "./state";

export function StoreBadge() {
  const { store, t } = useApp();
  if (!store) return null;
  const reg = store.kind === "register";
  return <span className={"badge" + (reg ? "" : " synth")}>{t(reg ? "badge_test" : "badge_synth")}</span>;
}

export function LangSwitch() {
  const { lang, setLang, t } = useApp();
  return (
    <div className="seg" role="group" aria-label={t("language")}>
      <button type="button" aria-pressed={lang === "en"} onClick={() => setLang("en")} lang="en">English</button>
      <button type="button" aria-pressed={lang === "te"} onClick={() => setLang("te")} lang="te">తెలుగు</button>
    </div>
  );
}

export function ThemeSwitch() {
  const { theme, setTheme, t } = useApp();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button type="button" className="iconbtn" onClick={() => setTheme(next)} aria-label={t(next === "dark" ? "theme_dark" : "theme_light")} title={t(next === "dark" ? "theme_dark" : "theme_light")}>
      <Icon name={next === "dark" ? "moon" : "sun"} />
    </button>
  );
}

const ROLE_KEY: Record<string, string> = { HQ: "role_hq", DS: "role_ds", CI: "role_ci", SI: "role_si" };
const PICK_KEY: Record<string, string> = { DS: "pick_district", CI: "pick_circle", SI: "pick_station" };

function Account({ role, list }: { role: string; list: DemoUser[] }) {
  const { t, signIn } = useApp();
  const [id, setId] = useState(list[0].user_id);
  const chosen = list.find((u) => u.user_id === id) || list[0];
  const sel = "acct-" + role;
  return (
    <div className="account">
      <div className="role">{t(ROLE_KEY[role] || role)}</div>
      <label htmlFor={sel}>
        {t(PICK_KEY[role] || "pick_station")}
        <select id={sel} className="select" value={id} onChange={(e) => setId(e.target.value)}>
          {list.map((u) => <option key={u.user_id} value={u.user_id}>{u.title}</option>)}
        </select>
      </label>
      <button type="button" className="btn primary" onClick={() => signIn(chosen)}>{t("sign_in_btn")}</button>
    </div>
  );
}

export default function Login() {
  const { t, lang, users, bootError, signIn } = useApp();
  const byRole = useMemo(() => {
    const m: Record<string, DemoUser[]> = {};
    for (const u of users) (m[u.role] = m[u.role] || []).push(u);
    return m;
  }, [users]);
  const hq = (byRole.HQ || [])[0];
  return (
    <div className="login">
      <section className="login-brand" aria-label="u-FIR">
        <Logo size={72} />
        <div className="gov">{t("gov")}</div>
        <h1>u-FIR</h1>
        <div className="dept">{t("app_sub")}</div>
        <p className="line">{t("brand_line")}</p>
        <StoreBadge />
        {/* back to the landing page (served at /, outside the app), in the same language */}
        <a className="btn about" id="about-link" href={"/?lang=" + lang}>{t("about_ufir")}</a>
      </section>
      <main className="login-main">
        <div className="login-tools"><LangSwitch /><ThemeSwitch /></div>
        <div className="card login-card fade">
          <h2>{t("login_title")}</h2>
          <p className="note">{t("login_demo")}</p>
          {bootError && <div className="alert" role="alert">{t("login_failed")}</div>}
          {hq && (
            <div className="quick">
              <button type="button" className="btn primary big" onClick={() => signIn(hq)}>
                {t("quick_as", { r: t("role_hq") })} <Icon name="arrow" />
              </button>
              <span className="note">{hq.title}</span>
            </div>
          )}
          {users.length > 0 && (
            <details className="accounts" open>
              <summary>{t("demo_accounts")}</summary>
              <div className="account-grid">
                {["DS", "CI", "SI"].filter((r) => byRole[r]).map((r) => <Account key={r} role={r} list={byRole[r]} />)}
              </div>
            </details>
          )}
        </div>
      </main>
    </div>
  );
}
