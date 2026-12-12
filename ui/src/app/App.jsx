/**
 * @module   app/App
 * @layer    ui
 * @stability stable
 *
 * Application shell: skip-link, header, routed page (lazy-loaded chunks with a skeleton fallback and page
 * transition), footer with About / Ethics / Privacy / API links, toast region and officer heartbeat. Shows
 * <Welcome/> (one-screen evaluator cards + officer sign-in) when no officer is signed in. A stored token is
 * validated against GET /api/me on load. On every route change the document title is updated (the Review page adds
 * the run and tab). Landmarks: header (banner), nav (primary), main#main, footer (contentinfo).
 *
 * Pages receive `{route}` (see pages/README.md). Add a route: extend ROUTES in router.js, add the lazy
 * import in PAGES below and a nav entry in Header.jsx.
 */
import { Suspense, lazy, useEffect } from "react";
import { api, getToken, useOfficer } from "./api";
import { useRoute } from "./router";
import { PageTransition } from "./motion";
import { Skeleton, ToastProvider, EmptyState, Button } from "./ui";
import Header from "./Header";
import Welcome from "./Welcome";
import SiteFooter from "./SiteFooter";

const PAGES = {
  home: lazy(() => import("../pages/Home")), review: lazy(() => import("../pages/Review")), library: lazy(() => import("../pages/Library")),
  report: lazy(() => import("../pages/Report")), approvals: lazy(() => import("../pages/Approvals")),
  standards: lazy(() => import("../pages/Standards")), history: lazy(() => import("../pages/History")), about: lazy(() => import("../pages/About")),
};
const VIEW = { home: "Home", review: "DPR result", library: "Review Library", report: "Review report", approvals: "Dashboard", standards: "Rule template", history: "History", about: "About" };
const TITLE = { home: "Home", review: "Review", library: "Library", report: "Report", approvals: "Approvals", standards: "Standards", history: "History", about: "About and trust", notfound: "Page not found" };

const Fallback = () => <div className="page" aria-busy="true"><Skeleton h={36} w="40%" /><div style={{ height: 16 }} /><Skeleton h={160} /></div>;

export default function App() {
  const me = useOfficer(); const route = useRoute(); const runId = route.params.runId || null;
  useEffect(() => {
    if (!me) return undefined;
    // Presence is a courtesy, not a feature: every 20 s, and never from a hidden tab, so an idle browser costs the server nothing.
    const beat = () => { if (!document.hidden) api.post("/api/heartbeat", { run: runId, view: VIEW[route.name] || route.name }).catch(() => {}); };
    beat(); const t = setInterval(beat, 20000); return () => clearInterval(t);
  }, [me, route.name, runId]);
  useEffect(() => { if (me && getToken()) api.get("/api/me").catch(() => {}); }, [me?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (route.name !== "review") document.title = `${me ? TITLE[route.name] || "DPR Drishti" : "Sign in"} - DPR Drishti`;
  }, [route.name, me]);
  if (!me) return <ToastProvider><Welcome /></ToastProvider>;
  const Page = PAGES[route.name];
  return <ToastProvider>
    <a className="skip-link" href="#main" onClick={e => { e.preventDefault(); document.getElementById("main")?.focus(); }}>Skip to main content</a>
    <Header route={route.name} runId={runId} />
    <main id="main" tabIndex={-1}>
      <PageTransition routeKey={route.name + (runId || "")}>
        <Suspense fallback={<Fallback />}>
          {Page ? <Page route={route} /> : <div className="page"><EmptyState icon="search" title="Page not found" action={<Button href="#/">Go home</Button>}>This address does not match any page of DPR Drishti. Use the menu above or go back to the home screen.</EmptyState></div>}
        </Suspense>
      </PageTransition>
    </main>
    <SiteFooter />
  </ToastProvider>;
}
