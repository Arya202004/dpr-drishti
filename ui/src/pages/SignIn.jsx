/**
 * @module   pages/SignIn
 * @layer    ui
 * @stability stable
 *
 * Sign-in as the level diagram (COPY_DECK B1; mockup 01): Submission received, the four review levels as boxes
 * listing their roles, Sanction (external). Each role row is the sign-in as that role (a demonstration sign-in: no
 * password is checked, SGN-08), so the page teaches the end-to-end flow by structure and needs no prose. One field
 * (Name, recorded with every decision) and "Explore as evaluator" (own copy of the NH-753B sample, Q-17).
 * Data: GET /api/v2/roles (levels, roles); POST /api/login via app/session.
 */
import { useEffect, useRef, useState } from "react";
import { api } from "../app/api";
import { Alert, Icon, Link, Skeleton } from "../app/components";
import { t, useLang, setLang } from "../app/i18n";
import { navigate } from "../app/router";
import { signIn, signInEvaluator } from "../app/session";
import "../features/desk/strings";

/** Roles that sign in from the diagram: the working roles of a level, listed in catalogue order. */
const inLevel = (cat, n) => cat.roles.filter(r => r.level === n && ["officer", "external"].includes(r.kind));

/**
 * The sign-in screen.
 * @returns {JSX.Element}
 */
export default function SignIn() {
  const lang = useLang();
  const [cat, setCat] = useState(null);
  const [name, setName] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const field = useRef(null);
  useEffect(() => { document.title = `${t("SGN-02")} - DPR Drishti`; }, [lang]);
  useEffect(() => { api.get("/api/v2/roles").then(setCat).catch(() => setCat({ levels: [], roles: [] })); }, []);

  const enter = async (go, needsName) => {
    if (needsName && !name.trim()) { setError({ name: t("ERR-01") }); field.current && field.current.focus(); return; }
    setError(null);
    setBusy(true);
    try { await go(); navigate("/reviews", { replace: true }); }
    catch (x) { setError({ form: x.message }); setBusy(false); }
  };
  const other = cat ? cat.roles.filter(r => ["reserved", "admin"].includes(r.kind)) : [];

  return (
    <>
      <header className="navbar">
        <span className="navbar-brand"><img src="/favicon.svg" width="22" height="22" alt="" />{t("NAV-01")}</span>
        <div className="navbar-utility">
          <button type="button" className="btn btn-link" lang={lang === "en" ? "hi" : "en"} onClick={() => setLang(lang === "en" ? "hi" : "en")}>{t("NAV-08")}</button>
        </div>
      </header>
      <main id="main" className="container signin" tabIndex={-1}>
        <div className="signin__head">
          <h1>{t("SGN-02")}</h1>
          <span className="signin__label">{t("SGN-12")}</span>
        </div>
        {error && error.form ? <Alert kind="danger">{error.form}</Alert> : null}
        <div className="signin__field">
          <label className="form-label" htmlFor="sg-name">{t("SGN-03")}</label>
          <input id="sg-name" ref={field} className="form-control" value={name} onChange={e => setName(e.target.value)} autoComplete="name" placeholder={t("SGN-03e")}
            aria-invalid={error && error.name ? "true" : undefined} aria-describedby={error && error.name ? "sg-name-e" : undefined} />
          {error && error.name ? <div className="invalid-feedback" id="sg-name-e">{error.name}</div> : null}
        </div>
        <ol className="flow" aria-label={t("SGN-13")}>
          <li className="flow__end"><Icon name="doc" size={26} /><span>{t("SGN-14")}</span></li>
          {cat ? cat.levels.map(l => (
            <li key={l.n} className="flow__item">
              <Icon name="arrow" size={22} className="flow__arrow" />
              <section className="flow__level" aria-labelledby={`lv${l.n}`}>
                <h2 id={`lv${l.n}`} className="flow__lh"><span className="flow__n" aria-hidden="true">{l.n}</span>{lang === "hi" && l.hi ? l.hi.replace(/^.*?- /, "") : l.name}</h2>
                <ul className="flow__roles">
                  {inLevel(cat, l.n).map(r => (
                    <li key={r.id}>
                      <button type="button" className="flow__role" disabled={busy} aria-label={t("SGN-11", { role: r.title, level: l.name })} onClick={() => enter(() => signIn(r.id, name.trim()), true)}>
                        {r.title}<Icon name="next" size={12} />
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            </li>
          )) : [0, 1, 2, 3].map(i => <li key={i} className="flow__item"><Icon name="arrow" size={22} className="flow__arrow" /><Skeleton h={150} w={236} /></li>)}
          <li className="flow__item flow__end flow__end--ext"><Icon name="arrow" size={22} className="flow__arrow" /><span><Icon name="circle" size={26} /><br />{t("EVB-08")}</span></li>
        </ol>
        {other.length ? (
          <ul className="signin__other" aria-label={t("EVB-09")}>
            {other.map(r => <li key={r.id}><button type="button" className="btn btn-link" disabled={busy} onClick={() => enter(() => signIn(r.id, name.trim()), true)}>{r.title}</button></li>)}
          </ul>
        ) : null}
        <div className="signin__eval">
          <button type="button" className="btn btn-secondary btn-lg" disabled={busy} onClick={() => enter(signInEvaluator, false)}><Icon name="eye" size={16} /> {t("SGN-09")}</button>
          <span className="muted">{t("SGN-15")}</span>
        </div>
      </main>
      <footer className="signin__foot"><Link to="/help">{t("NAV-05")}</Link> · <Link to="/help/privacy">{t("SGN-16")}</Link> · {t("SGN-17")}</footer>
    </>
  );
}
