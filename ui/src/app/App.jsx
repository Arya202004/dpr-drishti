/**
 * @module   app/App
 * @layer    ui
 * @stability stable
 *
 * Application shell (NAVIGATION_IA 4): skip link, the Evaluator bar in evaluator sessions only (above the navbar,
 * mockup 14), navbar (app/Navbar), the sign-in expiry notice, the routed page, the shared source pane, the shortcut
 * legend and the toast region. Every screen is a lazily loaded chunk. Signed-out visitors see Sign in (Help stays
 * open). The inbox badge and the evaluator's stepper read the same cached desk (features/desk/useDesk), refreshed on
 * every route change and when the acting role changes.
 */
import { Suspense, lazy, useEffect } from "react";
import { Link, Modal, Skeleton, SourceProvider, ToastProvider } from "./components";
import KeyLegend from "./components/KeyLegend";
import { ExpiryAlert, Navbar } from "./Navbar";
import { t, useLang } from "./i18n";
import { navigate, useRoute } from "./router";
import { useSession } from "./session";
import { useKeys } from "./useKeys";
import { useScrollRegions } from "./scrollFocus";
import { readDesk } from "../features/desk/model";
import { useDesk } from "../features/desk/useDesk";

const SignIn = lazy(() => import("../pages/SignIn"));
const Desk = lazy(() => import("../features/desk/Desk"));
const Review = lazy(() => import("../pages/Review"));
const Receipt = lazy(() => import("../features/submission/Receipt"));
const EvaluatorBar = lazy(() => import("../features/evaluator/EvaluatorBar"));
const Standards = lazy(() => import("../features/info/Standards"));
const Help = lazy(() => import("../features/info/Help"));
const Admin = lazy(() => import("../features/info/Admin"));

const Fallback = () => <div className="container" aria-busy="true"><Skeleton h={28} w="40%" /><div style={{ height: 16 }} /><Skeleton h={200} /></div>;
const INBOX = readDesk({});

/** The application: signed-out screens, or the shell around the routed page. */
export default function App() {
  const { me, loading } = useSession();
  const route = useRoute();
  useLang();
  useEffect(() => {
    if (!me || loading) return;
    if (route.name === "home") navigate(me.role.actions.includes("administer") ? "/admin" : "/reviews", { replace: true });
  }, [me, loading, route.name]);

  if (loading && !me) return <Fallback />;
  if (!me) return <SignedOut page={route.name === "help" ? <><SignedOutBar /><Help route={route} /></> : <SignIn />} />;
  return <Shell me={me} route={route} />;
}

/**
 * The signed-out frame around a page. Exported so the build's server-side render (ui/ssr.mjs) produces exactly the tree
 * the browser builds, which is what lets the browser take the server-rendered entry screen over without a visible change.
 */
export function SignedOut({ page }) {
  return (
    <ToastProvider>
      <Suspense fallback={<Fallback />}>{page}</Suspense>
    </ToastProvider>
  );
}

/** Everything after sign-in. */
function Shell({ me, route }) {
  const { desk } = useDesk(INBOX, route.path);
  const keys = useKeys(route);
  useScrollRegions();
  const page = {
    reviews: <Desk />,
    review: <Review route={route} me={me} />,
    submission: <Receipt me={me} />,
    standards: <Standards />,
    help: <Help route={route} />,
    admin: <Admin me={me} />,
  }[route.name];
  return (
    <ToastProvider>
      <SourceProvider>
        <a className="skip-link" href="#main">{t("NAV-14")}</a>
        {me.evaluator ? <Suspense fallback={<div className="evb" aria-hidden="true" />}><EvaluatorBar me={me} flow={desk && desk.evaluator ? desk.evaluator.flow : null} /></Suspense> : null}
        <Navbar me={me} route={route} inbox={desk ? desk.counts.inbox : null} />
        <ExpiryAlert me={me} />
        <Suspense fallback={<Fallback />}>
          {page || (route.name === "home" ? <Fallback /> : <main id="main" className="container"><h1>{t("NAV-15")}</h1><p><Link to="/reviews">{t("NAV-02")}</Link></p></main>)}
        </Suspense>
        {keys.legend ? <Modal title={t("KEY-00")} onClose={keys.closeLegend} cancelLabel={t("NAV-16")}><KeyLegend scope={keys.legend} /></Modal> : null}
      </SourceProvider>
    </ToastProvider>
  );
}

/** Navbar of the signed-out Help page. */
function SignedOutBar() {
  return <header className="navbar"><Link to="/" className="navbar-brand"><img src="/favicon.svg" width="20" height="20" alt="" />{t("NAV-01")}</Link><div className="navbar-utility"><Link to="/">{t("SGN-02")}</Link></div></header>;
}
