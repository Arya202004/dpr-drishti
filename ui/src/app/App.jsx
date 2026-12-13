/**
 * @module   app/App
 * @layer    ui
 * @stability stable
 *
 * Application shell (NAVIGATION_IA 4): skip link, the evaluator bar in evaluator mode (above the navbar, mockup 14),
 * navbar (Reviews with the inbox badge, Standards, Help, Administration for the Administrator; search; language
 * link; user menu; collapsed behind "Menu" below 768 px), the routed page, the shared source pane and the toast
 * region. Signed-out visitors see Sign in (Help stays open).
 */
import { Suspense, lazy, useEffect, useState } from "react";
import { api } from "./api";
import { Badge, Icon, Link, Modal, Skeleton, SourceProvider, ToastProvider, useToast } from "./components";
import { t, setLang, useLang } from "./i18n";
import { navigate, useRoute } from "./router";
import { actAs, signOut, refresh, useContextKey, useSession } from "./session";
import { useRoles } from "./useRoles";

const SignIn = lazy(() => import("../pages/SignIn"));
const Reviews = lazy(() => import("../pages/Reviews"));
const Review = lazy(() => import("../pages/Review"));
const StaticPages = () => import("../pages/Static");
const Standards = lazy(() => StaticPages().then(m => ({ default: m.Standards })));
const Help = lazy(() => StaticPages().then(m => ({ default: m.Help })));
const Admin = lazy(() => StaticPages().then(m => ({ default: m.Admin })));

const Fallback = () => <div className="container" aria-busy="true"><Skeleton h={28} w="40%" /><div style={{ height: 16 }} /><Skeleton h={200} /></div>;

/** The application: signed-out screens, or the shell around the routed page. */
export default function App() {
  const { me, loading } = useSession();
  const route = useRoute();
  const inbox = useInbox(me ? route.path : null);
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
        {me.evaluator ? <EvaluatorBar me={me} inbox={inbox} /> : null}
        <Navbar me={me} route={route} inbox={inbox} />
        <Suspense fallback={<Fallback />}>
          {page || (route.name === "home" ? <Fallback /> : <main id="main" className="container"><h1>Page not found</h1><p>This address does not match any page of DPR Drishti. <Link to="/reviews">Open Reviews</Link></p></main>)}
        </Suspense>
      </SourceProvider>
    </ToastProvider>
  );
}

/** Navbar of the signed-out Help page. */
function SignedOutBar() {
  return <header className="navbar"><Link to="/" className="navbar-brand"><img src="/favicon.svg" width="22" height="22" alt="" />{t("NAV-01")}</Link><div className="navbar-utility"><Link to="/">{t("SGN-02")}</Link></div></header>;
}

/**
 * One inbox read shared by the navbar badge and the evaluator bar (where the sample file is); refetched on every
 * route change and whenever the acting role changes.
 * @returns {object|null} GET /api/v2/reviews?view=inbox
 */
function useInbox(path) {
  const ctx = useContextKey();
  const [inbox, setInbox] = useState(null);
  useEffect(() => {
    if (!path) return undefined;
    let live = true;
    api.get("/api/v2/reviews?view=inbox").then(d => live && setInbox(d)).catch(() => {});
    return () => { live = false; };
  }, [path, ctx]);
  return inbox;
}

/**
 * Navbar (COPY_DECK B0.1). Below 768 px the navigation, search, language and user menu collapse behind one "Menu"
 * button (M3), so the page never scrolls sideways.
 */
function Navbar({ me, route, inbox }) {
  const lang = useLang();
  const [q, setQ] = useState(route.query.q || "");
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [route.path]);
  const n = inbox ? inbox.counts.inbox : 0;
  const admin = me.role.actions.includes("administer");
  const items = [
    ["reviews", "/reviews", t("NAV-02"), n],
    ["standards", "/standards", t("NAV-04")],
    ["help", "/help", t("NAV-05")],
    ...(admin ? [["admin", "/admin", t("NAV-06")]] : []),
  ];
  const cur = route.name === "review" ? "reviews" : route.name;
  return (
    <header className="navbar">
      <Link to="/reviews" className="navbar-brand"><img src="/favicon.svg" width="22" height="22" alt="" />{t("NAV-01")}</Link>
      <button type="button" className="btn btn-link navbar-toggle" aria-expanded={open} aria-controls="navbar-collapse" onClick={() => setOpen(!open)}>{t("NAV-13")}</button>
      <div id="navbar-collapse" className={`navbar-collapse${open ? " is-open" : ""}`}>
        <nav aria-label="Main">
          <ul className="navbar-nav">
            {items.map(([id, to, label, k]) => (
              <li key={id} style={{ display: "flex" }}>
                <Link to={to} className="nav-link" aria-current={cur === id ? "page" : undefined}>
                  {label}{k ? <Badge label={t("NAV-03", { n: k })}>{k}</Badge> : null}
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
      </div>
    </header>
  );
}

/** User menu: who is signed in (and, for an evaluator, the role acted as) and Sign out. */
function UserMenu({ me }) {
  const who = me.evaluator ? `${t("EVB-05")} - ${me.role.title}` : `${me.name}, ${me.role.title} - ${me.role.level_short || me.role.office}`;
  return (
    <details className="user-menu">
      <summary><span className="visually-hidden">Signed in as </span>{who} <span aria-hidden="true">v</span></summary>
      <div className="section user-menu__panel">
        <button type="button" className="btn btn-link" onClick={() => signOut().then(() => navigate("/", { replace: true }))}>{t("NAV-12")}</button>
      </div>
    </details>
  );
}

/**
 * Evaluator bar (R-EVAL, mockup 14): a compact stepper of the review chain - received, the four levels, sanction
 * (external) - marking where the sample file is now, with the "Act as" choice inside the acting role's level, the
 * guide and "Reset the sample". No sentences. Switching the role clears every data cache (app/session context key),
 * so the screen below re-reads its lens, gate and permissions.
 */
function EvaluatorBar({ me, inbox }) {
  const cat = useRoles();
  const [confirm, setConfirm] = useState(false);
  const toast = useToast();
  const file = inbox ? inbox.items.find(r => r.id === me.sample_id) : null;
  const at = file ? file.level : null;
  const reset = async () => {
    const r = await api.post("/api/v2/sample/reset");
    setConfirm(false);
    await refresh();
    toast(t("EVB-12"));
    navigate(`/reviews/${r.review_id}`, { replace: true });
  };
  const select = cat ? (
    <select className="form-select evb__select" aria-label={t("EVB-02")} value={me.act_as || ""} onChange={e => actAs(e.target.value)}>
      {cat.levels.map(l => (
        <optgroup key={l.n} label={l.label}>
          {cat.roles.filter(r => r.level === l.n).map(r => <option key={r.id} value={r.id}>{r.title}</option>)}
        </optgroup>
      ))}
      <optgroup label={t("EVB-09")}>{cat.roles.filter(r => r.kind === "reserved").map(r => <option key={r.id} value={r.id}>{r.title}</option>)}</optgroup>
    </select>
  ) : null;
  const steps = cat ? cat.levels : [];
  return (
    <div className="evb" role="region" aria-label={t("EVB-05")}>
      <span className="evb__tag">{t("EVB-05")}</span>
      <ol className="evb__steps" aria-label={t("EVB-06")}>
        <li className="evb__step evb__step--done"><Icon name="check" size={12} /><span className="evb__l">{t("EVB-07")}</span></li>
        {steps.map(l => {
          const state = at == null ? "" : l.n < at ? " evb__step--done" : l.n === at ? " evb__step--now" : "";
          return (
            <li key={l.n} className={`evb__step${state}`} aria-current={l.n === at ? "step" : undefined}>
              <span className="evb__n" aria-hidden="true">{l.n}</span><span className="evb__l">{l.name}</span>
              {me.role.level === l.n ? select : null}
            </li>
          );
        })}
        <li className="evb__step evb__step--ext"><span className="evb__l">{t("EVB-08")}</span></li>
        {me.role.level ? null : <li className="evb__step">{select}</li>}
      </ol>
      <span className="evb__links">
        <Link to="/help/evaluator-guide">{t("EVB-03")}</Link>
        <button type="button" className="btn btn-link" onClick={() => setConfirm(true)}>{t("EVB-04")}</button>
      </span>
      {confirm ? (
        <Modal title={t("EVB-10")} onClose={() => setConfirm(false)} onConfirm={reset} confirmLabel={t("EVB-04")}>{t("EVB-11")}</Modal>
      ) : null}
    </div>
  );
}
