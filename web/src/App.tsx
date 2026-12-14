import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation, useSearchParams } from "react-router-dom";
import Login from "./Login";
import Shell from "./Shell";
import { V2_SECTIONS } from "./nav";
import Case from "./pages/Case";
import Cases from "./pages/Cases";
import Home from "./pages/Home";
import Metric from "./pages/Metric";
import PatternsAll from "./pages/PatternsAll";
import ReportBuilder from "./pages/ReportBuilder";
import ReviewAll from "./pages/ReviewAll";
import Ask from "./pages/Ask";
import Forms from "./pages/Forms";
import { Digest, Monthly, Scorecard } from "./pages/Reports";
import { Belts, Groups, Hotspots, Movement, Spikes, Units, WhereNext, WordsPage } from "./pages/Patterns";
import { Charging, Coords, Health, NoAccused, Pending, Quantity, Repeat, Substance } from "./pages/Review";
import { NotFound } from "./pages/Soon";
import { AiComponents, AuditLog } from "./pages/Trust";
import { NewFir, Registered } from "./pages/NewFir";
import RegisteredCase from "./pages/RegisteredCase";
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
  // v2 links: ?page=checks&sec=pending, ?page=patterns&sec=belts, ?page=hotspots
  const page = qp.get("page");
  if (loc.pathname === "/" && (page === "ask" || qp.get("ask")) ) {
    const keep = new URLSearchParams();
    for (const k of ["lang", "user", "ask"]) if (qp.get(k)) keep.set(k, qp.get(k) as string);
    return <Navigate to={{ pathname: "/ask", search: keep.toString() }} replace />;
  }
  if (loc.pathname === "/" && page === "forms") return <Navigate to="/forms" replace />;
  if (loc.pathname === "/" && page === "components") return <Navigate to="/trust/ai-components" replace />;
  if (loc.pathname === "/" && page === "audit") return <Navigate to="/trust/audit" replace />;
  if (loc.pathname === "/" && page && (page in V2_SECTIONS || page === "hotspots")) {
    const map = V2_SECTIONS[page] || {};
    const to = page === "hotspots" ? "/patterns/hotspots" : map[qp.get("sec") || ""] || Object.values(map)[0];
    const keep = new URLSearchParams();
    for (const k of ["lang", "user"]) if (qp.get(k)) keep.set(k, qp.get(k) as string);
    return <Navigate to={{ pathname: to, search: keep.toString() }} replace />;
  }
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/metrics/:measure" element={<Metric />} />
        <Route path="/review" element={<ReviewAll />} />
        <Route path="/patterns" element={<PatternsAll />} />
        <Route path="/reports/builder" element={<ReportBuilder />} />
        <Route path="/cases" element={<Cases />} />
        <Route path="/cases/:caseId" element={<Case />} />
        <Route path="/review/pending-arrests" element={<Pending />} />
        <Route path="/review/no-named-accused" element={<NoAccused />} />
        <Route path="/review/repeat-accused" element={<Repeat />} />
        <Route path="/review/quantity" element={<Quantity />} />
        <Route path="/review/substance" element={<Substance />} />
        <Route path="/review/shared-coordinates" element={<Coords />} />
        <Route path="/review/charging" element={<Charging />} />
        <Route path="/review/register-health" element={<Health />} />
        <Route path="/patterns/hotspots" element={<Hotspots />} />
        <Route path="/patterns/where-next" element={<WhereNext />} />
        <Route path="/patterns/belts" element={<Belts />} />
        <Route path="/patterns/movement" element={<Movement />} />
        <Route path="/patterns/groups" element={<Groups />} />
        <Route path="/patterns/words" element={<WordsPage />} />
        <Route path="/patterns/units" element={<Units />} />
        <Route path="/patterns/spikes" element={<Spikes />} />
        <Route path="/forms" element={<Forms />} />
        <Route path="/ask" element={<Ask />} />
        <Route path="/new-fir" element={<NewFir />} />
        <Route path="/registered" element={<Registered />} />
        <Route path="/registered/:caseId" element={<RegisteredCase />} />
        <Route path="/reports/scorecard" element={<Scorecard />} />
        <Route path="/reports/monthly" element={<Monthly />} />
        <Route path="/reports/digest" element={<Digest />} />
        <Route path="/trust/ai-components" element={<AiComponents />} />
        <Route path="/trust/audit" element={<AuditLog />} />
        <Route path="/trust/audit-log" element={<Navigate to="/trust/audit" replace />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Shell>
  );
}
