import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation, useSearchParams } from "react-router-dom";
import Login from "./Login";
import Shell from "./Shell";
import { ALL_ITEMS } from "./nav";
import Case from "./pages/Case";
import Cases from "./pages/Cases";
import Home from "./pages/Home";
import { NotFound, Soon } from "./pages/Soon";
import { useApp } from "./state";

export default function App() {
  const { session, users, signIn } = useApp();
  const loc = useLocation();
  const [qp] = useSearchParams();

  // The same deep link as v1 and v2: ?user=<demo user id> signs in as that demo user (there are no passwords).
  const want = qp.get("user");
  useEffect(() => {
    const u = want && users.find((x) => x.user_id === want);
    if (u && (!session || session.user_id !== u.user_id)) signIn(u);
  }, [want, users, session, signIn]);

  if (!session) {
    if (loc.pathname !== "/login") return <Navigate to={{ pathname: "/login", search: loc.search }} replace state={{ from: loc.pathname + loc.search }} />;
    return <Login />;
  }
  if (loc.pathname === "/login") return <Navigate to={(loc.state as { from?: string } | null)?.from || "/"} replace />;
  // v1 / v2 style links: ?case=<case id>&tab=<tab> opens the case page; ?page=cases the list
  const qCase = qp.get("case");
  if (qCase && !loc.pathname.startsWith("/cases/")) {
    const keep = new URLSearchParams();
    for (const k of ["tab", "lang", "user"]) if (qp.get(k)) keep.set(k, qp.get(k) as string);
    return <Navigate to={{ pathname: "/cases/" + encodeURIComponent(qCase), search: keep.toString() }} replace />;
  }
  if (loc.pathname === "/" && (qp.get("page") === "cases" || qp.get("page") === "case")) return <Navigate to="/cases" replace />;
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/cases" element={<Cases />} />
        <Route path="/cases/:caseId" element={<Case />} />
        {ALL_ITEMS.filter((i) => i.stage > 2).map((i) => (
          <Route key={i.key} path={i.path + "/*"} element={<Soon item={i} />} />
        ))}
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Shell>
  );
}
