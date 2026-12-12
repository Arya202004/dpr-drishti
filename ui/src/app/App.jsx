/**
 * @module   app/App
 * @layer    ui
 * @stability stable
 *
 * Application shell: skip-link, global AI status banner, header, routed page (lazy-loaded chunks with a
 * skeleton fallback and page transition), toast region and officer heartbeat. Shows <Login/> when no
 * officer is signed in. Landmarks: header (banner), nav (primary), main#main, footer (contentinfo).
 *
 * Pages receive `{route}` (see pages/README.md). Add a route: extend ROUTES in router.js, add the lazy
 * import in PAGES below and a nav entry in Header.jsx.
 */
import { Suspense, lazy, useEffect } from "react";
import { api, useOfficer } from "./api";
import { useRoute } from "./router";
import { PageTransition } from "./motion";
import { Skeleton, ToastProvider, EmptyState, Button } from "./ui";
import Header from "./Header";
import Login from "./Login";
import AiStatusBanner from "./AiStatusBanner";

const PAGES = {
  home: lazy(() => import("../pages/Home")), review: lazy(() => import("../pages/Review")), library: lazy(() => import("../pages/Library")),
  report: lazy(() => import("../pages/Report")), approvals: lazy(() => import("../pages/Approvals")),
  standards: lazy(() => import("../pages/Standards")), history: lazy(() => import("../pages/History")),
};
const VIEW = { home: "Home", review: "DPR result", library: "Review Library", report: "Review report", approvals: "Dashboard", standards: "Rule template", history: "History" };

const Fallback = () => <div className="page" aria-busy="true"><Skeleton h={36} w="40%" /><div style={{ height: 16 }} /><Skeleton h={160} /></div>;

export default function App() {
  const me = useOfficer(); const route = useRoute(); const runId = route.params.runId || null;
  useEffect(() => {
    if (!me) return undefined;
    const beat = () => api.post("/api/heartbeat", { run: runId, view: VIEW[route.name] || route.name }).catch(() => {});
    beat(); const t = setInterval(beat, 5000); return () => clearInterval(t);
  }, [me, route.name, runId]);
  if (!me) return <ToastProvider><Login /></ToastProvider>;
  const Page = PAGES[route.name];
  return <ToastProvider>
    <a className="skip-link" href="#main" onClick={e => { e.preventDefault(); document.getElementById("main")?.focus(); }}>Skip to main content</a>
    <AiStatusBanner />
    <Header route={route.name} runId={runId} />
    <main id="main" tabIndex={-1}>
      <PageTransition routeKey={route.name + (runId || "")}>
        <Suspense fallback={<Fallback />}>
          {Page ? <Page route={route} /> : <div className="page"><EmptyState icon="search" title="Page not found" action={<Button href="#/">Go home</Button>} /></div>}
        </Suspense>
      </PageTransition>
    </main>
    <footer className="page no-print small muted" style={{ paddingTop: 0 }}>
      DPR Drishti assists the officer; it never approves. Every observation cites its evidence; “insufficient evidence” is a valid outcome.
    </footer>
  </ToastProvider>;
}
