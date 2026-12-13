/**
 * @module   app/App
 * @layer    ui
 * @stability stable
 *
 * Application shell (NAVIGATION_IA 4): skip link, navbar (Reviews with the inbox badge, Standards, Help,
 * Administration for the Administrator; search; language link; user menu), the evaluator banner in evaluator mode,
 * the routed page, the shared source pane and the toast region. Signed-out visitors see Sign in (Help stays open).
 */
import { Suspense, lazy, useEffect, useState } from "react";
import { api } from "./api";
import { Badge, Link, Modal, Skeleton, SourceProvider, ToastProvider, useToast } from "./components";
import { t, setLang, useLang } from "./i18n";
import { navigate, useRoute } from "./router";
import { actAs, signOut, refresh, useSession } from "./session";
import { reloadReview } from "./useReview";

const SignIn = lazy(() => import("../pages/SignIn"));
const Reviews = lazy(() => import("../pages/Reviews"));
const Review = lazy(() => import("../pages/Review"));
const StaticPages = () => import("../pages/Static");
const Standards = lazy(() => StaticPages().then(m => ({ default: m.Standards })));
const Help = lazy(() => StaticPages().then(m => ({ default: m.Help })));
const Admin = lazy(() => StaticPages().then(m => ({ default: m.Admin })));

const Fallback = () => <div className="container" aria-busy="true"><Skeleton h={28} w="40%" /><div style={{ height: 16 }} /><Skeleton h={200} /></div>;

export default function App() {
  const { me, loading } = useSession();
  const route = useRoute();
  useLang();
  useEffect(() => {
    if (!me || loading) return;
    if (route.name === "home") navigate(me.role.actions.includes("administer") ? "/admin" : "/reviews", { replace: true });
  }, [me, loading, route.name]);

  if (loading && !me) return <Fallback />;
  if (!me) {
    return (
      <ToastProvider>
        <Suspense fallback={<Fallback />}>{route.name === "help" ? <><SignedOutBar /><Help route={route} /></> : <SignIn />}</Suspense>
      </ToastProvider>
    );
  }
  const page = {
    reviews: <Reviews me={me} />,
    review: <Review route={route} me={me} />,
    standards: <Standards />,
    help: <Help route={route} />,
    admin: <Admin me={me} />,
  }[route.name];
  return (
    <ToastProvider>
      <SourceProvider>
        <a className="skip-link" href="#main">Skip to main content</a>
        <Navbar me={me} route={route} />
        {me.evaluator ? <EvaluatorBanner me={me} /> : null}
        <Suspense fallback={<Fallback />}>
          {page || (route.name === "home" ? <Fallback /> : <main id="main" className="container"><h1>Page not found</h1><p>This address does not match any page of DPR Drishti. <Link to="/reviews">Open Reviews</Link></p></main>)}
        </Suspense>
      </SourceProvider>
    </ToastProvider>
  );
}

function SignedOutBar() {
  return <header className="navbar"><Link to="/" className="navbar-brand"><img src="/favicon.svg" width="22" height="22" alt="" />{t("NAV-01")}</Link><div className="navbar-utility"><Link to="/">{t("SGN-02")}</Link></div></header>;
}

function Navbar({ me, route }) {
  const lang = useLang();
  const [inbox, setInbox] = useState(0);
  const [q, setQ] = useState(route.query.q || "");
  useEffect(() => { api.get("/api/v2/reviews?view=inbox").then(d => setInbox(d.counts.inbox)).catch(() => {}); }, [route.path, me.act_as]);
  const admin = me.role.actions.includes("administer");
  const items = [
    ["reviews", "/reviews", t("NAV-02"), inbox],
    ["standards", "/standards", t("NAV-04")],
    ["help", "/help", t("NAV-05")],
    ...(admin ? [["admin", "/admin", t("NAV-06")]] : []),
  ];
  const cur = route.name === "review" ? "reviews" : route.name;
  return (
    <header className="navbar">
      <Link to="/reviews" className="navbar-brand"><img src="/favicon.svg" width="22" height="22" alt="" />{t("NAV-01")}</Link>
      <nav aria-label="Main">
        <ul className="navbar-nav">
          {items.map(([id, to, label, n]) => (
            <li key={id} style={{ display: "flex" }}>
              <Link to={to} className="nav-link" aria-current={cur === id ? "page" : undefined}>
                {label}{n ? <Badge label={t("NAV-03", { n })}>{n}</Badge> : null}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      <div className="navbar-utility">
        <form role="search" className="navbar-search" onSubmit={e => { e.preventDefault(); navigate(`/reviews?view=all${q ? `&q=${encodeURIComponent(q)}` : ""}`); }}>
          <label className="visually-hidden" htmlFor="nav-search">{t("NAV-07")}</label>
          <input id="nav-search" className="form-control" type="search" placeholder={t("NAV-07p")} value={q} onChange={e => setQ(e.target.value)} />
        </form>
        <button type="button" className="btn btn-link" lang={lang === "en" ? "hi" : "en"} onClick={() => setLang(lang === "en" ? "hi" : "en")}>{t("NAV-08")}</button>
        <UserMenu me={me} />
      </div>
    </header>
  );
}

function UserMenu({ me }) {
  const who = me.evaluator ? `Evaluator - acting as ${me.role.title} - ${me.role.level_short || "reserved"}` : `${me.name}, ${me.role.title} - ${me.role.level_short || me.role.office}`;
  return (
    <details style={{ position: "relative" }}>
      <summary style={{ cursor: "pointer", listStyle: "none" }}><span className="visually-hidden">Signed in as </span>{who} <span aria-hidden="true">v</span></summary>
      <div className="section" style={{ position: "absolute", right: 0, top: 28, minWidth: 220, padding: "var(--s-2)", boxShadow: "var(--shadow-float)", zIndex: 50 }}>
        <button type="button" className="btn btn-link" onClick={() => signOut().then(() => navigate("/", { replace: true }))}>{t("NAV-12")}</button>
      </div>
    </details>
  );
}

function EvaluatorBanner({ me }) {
  const [cat, setCat] = useState(null);
  const [confirm, setConfirm] = useState(false);
  const toast = useToast();
  useEffect(() => { api.get("/api/v2/roles").then(setCat).catch(() => {}); }, []);
  const change = async role => {
    await actAs(role);
    if (me.sample_id) reloadReview(me.sample_id);
  };
  const reset = async () => {
    const r = await api.post("/api/v2/sample/reset");
    setConfirm(false);
    await refresh();
    toast("The sample review was reset.");
    navigate(`/reviews/${r.review_id}`, { replace: true });
  };
  return (
    <div className="evaluator-banner" role="region" aria-label="Evaluator mode">
      <span>{t("EVB-01")}</span>
      <label className="cluster">
        <span>{t("EVB-02")}</span>
        <select className="form-select" style={{ width: "auto" }} value={me.act_as || ""} onChange={e => change(e.target.value)}>
          {cat ? cat.levels.map(l => (
            <optgroup key={l.n} label={l.label}>
              {cat.roles.filter(r => r.level === l.n).map(r => <option key={r.id} value={r.id}>{r.title}</option>)}
            </optgroup>
          )) : null}
          {cat ? <optgroup label="Matters reserved to the Authority"><option value="chairman">Chairman, NHAI</option></optgroup> : null}
        </select>
      </label>
      <Link to="/help/evaluator-guide">{t("EVB-03")}</Link>
      <button type="button" className="btn btn-link" onClick={() => setConfirm(true)}>{t("EVB-04")}</button>
      {confirm ? (
        <Modal title="Reset the sample review?" onClose={() => setConfirm(false)} onConfirm={reset} confirmLabel="Reset the sample">
          Your decisions, remarks and notes on the sample will be removed. The sample returns to its state at receipt.
        </Modal>
      ) : null}
    </div>
  );
}
