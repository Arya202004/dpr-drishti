/**
 * @module   app/Navbar
 * @layer    ui
 * @stability stable
 *
 * Navbar (COPY_DECK B0.1; mockup 02): brand, Reviews with the inbox badge (NAV-03, the only notification, B16),
 * Standards, Help, Administration (Administrator only), search, language link and the user menu. Below 768 px the
 * navigation, search, language and user menu collapse behind one "Menu" button (M3). The user menu holds who is
 * signed in (and, for an evaluator, the role acted as), the single-key shortcut switch (NAV-10), the print language
 * (NAV-11), "Reset the sample" for evaluators and Sign out. `ExpiryAlert` is the non-modal "sign-in ends" notice (NTF-03).
 */
import { useEffect, useState } from "react";
import { api, getToken } from "./api";
import { Badge, Link, Modal, useToast } from "./components";
import { expiryOf, isEnding } from "./expiry";
import { setLang, t, translatedHere, useLang } from "./i18n";
import { navigate } from "./router";
import { actAs, refresh, signIn, signOut } from "./session";
import { usePrintLang, useSingleKeys } from "./useKeys";

/**
 * @param {{me: object, route: object, inbox: (number|null)}} props `inbox` = reviews with the caller (badge)
 */
export function Navbar({ me, route, inbox }) {
  const lang = useLang();
  const [q, setQ] = useState(route.query.q || "");
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [route.path]);
  const admin = me.role.actions.includes("administer");
  const items = [
    ["reviews", "/reviews", t("NAV-02"), inbox],
    ["standards", "/standards", t("NAV-04")],
    ["help", "/help", t("NAV-05")],
    ...(admin ? [["admin", "/admin", t("NAV-06")]] : []),
  ];
  const cur = route.name === "review" || route.name === "submission" ? "reviews" : route.name;
  return (
    <header className="navbar">
      <Link to="/reviews" className="navbar-brand"><img src="/favicon.svg" width="20" height="20" alt="" />{t("NAV-01")}</Link>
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
          {translatedHere() ? <button type="button" className="btn btn-link" lang={lang === "en" ? "hi" : "en"} onClick={() => setLang(lang === "en" ? "hi" : "en")}>{t("NAV-08")}</button> : null}
          <UserMenu me={me} />
        </div>
      </div>
    </header>
  );
}

/** User menu: who is signed in, shortcut and print-language settings, Reset the sample (evaluator), Sign out. */
function UserMenu({ me }) {
  const [single, setSingle] = useSingleKeys();
  const [printLang, setPrintLang] = usePrintLang();
  const [confirm, setConfirm] = useState(false);
  const toast = useToast();
  const who = me.evaluator ? `${t("EVB-05")} - ${me.role.title}` : `${me.name}, ${me.role.title} - ${me.role.level_short || me.role.office}`;
  const reset = async () => {
    const r = await api.post("/api/v2/sample/reset");
    setConfirm(false);
    await refresh();
    toast(t("EVB-12"));
    navigate(`/reviews/${r.review_id}`, { replace: true });
  };
  return (
    <details className="user-menu">
      <summary><span className="visually-hidden">Signed in as </span>{who} <span aria-hidden="true">v</span></summary>
      <div className="section user-menu__panel">
        <button type="button" className="btn btn-link" onClick={() => setSingle(!single)}>{t("NAV-10", { state: single ? t("HLP-08on") : t("HLP-08off") })}</button>
        <button type="button" className="btn btn-link" onClick={() => setPrintLang(printLang === "en" ? "hi" : "en")}>{t("NAV-11", { lang: printLang === "en" ? "English" : "हिन्दी" })}</button>
        {me.evaluator ? <button type="button" className="btn btn-link" onClick={() => setConfirm(true)}>{t("EVB-04")}</button> : null}
        <button type="button" className="btn btn-link" onClick={() => signOut().then(() => navigate("/", { replace: true }))}>{t("NAV-12")}</button>
      </div>
      {confirm ? <Modal title={t("EVB-10")} onClose={() => setConfirm(false)} onConfirm={reset} confirmLabel={t("EVB-04")}>{t("EVB-11")}</Modal> : null}
    </details>
  );
}

/** NTF-03: a non-modal alert ten minutes before the sign-in ends, with "Stay signed in" (signs in again as the same role). */
export function ExpiryAlert({ me }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const i = setInterval(() => setNow(Date.now()), 30000); return () => clearInterval(i); }, []);
  const exp = expiryOf(getToken());
  if (!isEnding(exp, now)) return null;
  const at = new Intl.DateTimeFormat("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }).format(exp * 1000);
  return (
    <div className="alert alert-warning expiry" role="status">
      <span>{t("NTF-03", { time: at })}</span>
      <button type="button" className="btn btn-link" onClick={() => (me.evaluator ? actAs(me.act_as) : signIn(me.role.id, me.name)).catch(() => navigate("/", { replace: true }))}>{t("NTF-03s")}</button>
    </div>
  );
}
