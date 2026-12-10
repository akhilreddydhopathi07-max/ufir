import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation, useSearchParams } from "react-router-dom";
import Login from "./Login";
import Shell from "./Shell";
import { ALL_ITEMS } from "./nav";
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
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Home />} />
        {ALL_ITEMS.filter((i) => i.stage > 1).map((i) => (
          <Route key={i.key} path={i.path + "/*"} element={<Soon item={i} />} />
        ))}
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Shell>
  );
}
