import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { get, type DemoUser, type Me, type Session, type Station, type Status, type Store } from "./api";
import { tr, type Lang } from "./i18n";

type Theme = "light" | "dark";
type Ctx = {
  lang: Lang; setLang: (l: Lang) => void; t: (k: string, v?: Record<string, string | number>) => string;
  theme: Theme; setTheme: (t: Theme) => void;
  store: Store | null; users: DemoUser[]; bootError: boolean;
  session: Session | null; signIn: (u: DemoUser) => void; signOut: () => void;
  me: Me | null; stations: Station[]; status: Status | null;
};
const C = createContext<Ctx>(null as unknown as Ctx);
export const useApp = () => useContext(C);

// Light per-viewer conveniences only (language, theme, the demo sign-in for this tab). Never data.
function load<T>(area: "local" | "session", key: string, fallback: T): T {
  try {
    const v = (area === "local" ? window.localStorage : window.sessionStorage).getItem(key);
    return v ? (JSON.parse(v) as T) : fallback;
  } catch {
    return fallback;
  }
}
function save(area: "local" | "session", key: string, value: unknown) {
  try {
    const s = area === "local" ? window.localStorage : window.sessionStorage;
    if (value === null) s.removeItem(key);
    else s.setItem(key, JSON.stringify(value));
  } catch {
    /* storage unavailable: the choice lasts for this page only */
  }
}

export function AppProvider({ children }: { children: ReactNode }) {
  const urlLang = new URLSearchParams(window.location.search).get("lang");
  const [lang, setLangS] = useState<Lang>(urlLang === "te" || urlLang === "en" ? urlLang : load<Lang>("local", "ufir.lang", "en"));
  const [theme, setThemeS] = useState<Theme>(load<Theme>("local", "ufir.theme", "light"));
  const [session, setSession] = useState<Session | null>(load<Session | null>("session", "ufir.session", null));
  const [store, setStore] = useState<Store | null>(null);
  const [users, setUsers] = useState<DemoUser[]>([]);
  const [bootError, setBootError] = useState(false);
  const [me, setMe] = useState<Me | null>(null);
  const [stations, setStations] = useState<Station[]>([]);
  const [status, setStatus] = useState<Status | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    get<{ store: Store; users: DemoUser[] }>("/session/demo-users", null)
      .then((r) => {
        setStore(r.store);
        setUsers(r.users);
        // a sign-in kept from another store (or a user id that no longer exists) is dropped
        setSession((s) => (s && r.users.some((u) => u.user_id === s.user_id && u.role === s.role && u.jurisdiction === s.jurisdiction) ? s : null));
      })
      .catch(() => setBootError(true));
  }, []);

  useEffect(() => {
    setMe(null); setStations([]); setStatus(null);
    if (!session) return;
    let live = true;
    get<Me>("/me", session).then((r) => live && setMe(r)).catch(() => undefined);
    get<{ stations: Station[] }>("/reports/scorecard", session).then((r) => live && setStations(r.stations)).catch(() => undefined);
    get<Status>("/insights/status", session).then((r) => live && setStatus(r)).catch(() => undefined);
    return () => { live = false; };
  }, [session]);

  const setLang = useCallback((l: Lang) => { setLangS(l); save("local", "ufir.lang", l); }, []);
  const setTheme = useCallback((x: Theme) => { setThemeS(x); save("local", "ufir.theme", x); }, []);
  const signIn = useCallback((u: DemoUser) => { setSession(u); save("session", "ufir.session", u); }, []);
  const signOut = useCallback(() => { setSession(null); save("session", "ufir.session", null); }, []);
  const t = useCallback((k: string, v?: Record<string, string | number>) => tr(lang, k, v), [lang]);

  const value = useMemo(() => ({ lang, setLang, t, theme, setTheme, store, users, bootError, session, signIn, signOut, me, stations, status }),
    [lang, setLang, t, theme, setTheme, store, users, bootError, session, signIn, signOut, me, stations, status]);
  return <C.Provider value={value}>{children}</C.Provider>;
}
