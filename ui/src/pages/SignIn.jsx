/**
 * @module   pages/SignIn
 * @layer    ui
 * @stability stable
 *
 * The entry screen (FIRST_MINUTE 8; variant B2, mockups E-B2 and E-B2-m). Top to bottom: the product name and one line
 * of purpose; the sample's result in one sentence computed from the data, with one sourced example row; the single
 * primary action "Open the NH-753B review" ("No sign-in needed"); the level diagram, kept as the demonstration sign-in
 * (a role row signs in as that role and opens that level's own copy of the sample); the footer front door to the
 * guide, the documentation, the source code and the demo video. No name field: the name recorded for a demonstration
 * sign-in is "<role> (demonstration)". Every first click lands on a populated screen. On a narrow screen the levels are
 * an accordion with Level 1 open.
 *
 * Data: the boot data embedded in the page (app/boot: the summary and the role catalogue), else GET /api/v2/evaluator/summary
 * (public; counts, example row, submission links, version) and GET /api/v2/roles (levels, roles); POST /api/login via app/session.
 * The server renders this screen into the HTML from the same data (ui/ssr.mjs), and the browser takes it over without a
 * visible change. Links are real addresses (`/evaluate...`, `/guide`): a plain
 * click opens the visitor's own copy at once, no page load; a reader without scripts follows them to the server.
 */
import { useEffect, useState } from "react";
import { api } from "../app/api";
import { bootData } from "../app/boot";
import { Alert, Icon, Link, Skeleton } from "../app/components";
import { t, useLang, setLang } from "../app/i18n";
import { navigate } from "../app/router";
import { useNarrow } from "../app/useMedia";
import { enterEvaluator } from "../app/enter";
import { actAs, signIn } from "../app/session";
import { appPath, defaultName, landing, levelKey, levelOf, sampleName } from "./entry";
import { roleForLevel } from "../features/evaluator/model";
import "../features/desk/strings";

/** Roles that sign in from the diagram: the working roles of a level, listed in catalogue order. */
const inLevel = (cat, n) => cat.roles.filter(r => r.level === n && ["officer", "external"].includes(r.kind));
/** A translated sentence with `{name}` slots replaced by elements (the figures are set in bold). */
const rich = (text, slots) => text.split(/(\{\w+\})/).map((p, i) => (/^\{\w+\}$/.test(p) ? <span key={i}>{slots[p.slice(1, -1)]}</span> : p));

/**
 * The entry screen.
 * @returns {JSX.Element}
 */
export default function SignIn() {
  const lang = useLang();
  const narrow = useNarrow();
  const boot = bootData();
  const [cat, setCat] = useState(boot ? boot.roles : null);
  const [sum, setSum] = useState(boot ? boot.summary : null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { document.title = t("SGN-01b"); }, [lang]);
  useEffect(() => {
    if (!cat) api.get("/api/v2/roles").then(setCat).catch(() => setCat({ levels: [], roles: [] }));
    if (!sum) api.get("/api/v2/evaluator/summary").then(setSum).catch(() => setSum(null));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const run = async go => {
    setError(null);
    setBusy(true);
    try { navigate(await go(), { replace: true }); } catch (x) { setError(x.message); setBusy(false); }
  };
  /** Open the visitor's own copy at the screen an `/evaluate...` address names (a plain click; modified clicks keep the browser's behaviour). */
  const openSample = (e, url) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    run(async () => {
      const level = levelOf(url);
      const toOverview = appPath(url, "x").endsWith("/x/overview");
      // one round trip: sign-in, who I am, the Overview bundle and the Decision data (only when the first screen is the Overview)
      const r = await enterEvaluator({ prime: toOverview && !level ? "overview" : "none" });
      if (level) await actAs(roleForLevel(cat && cat.roles, level));
      return appPath(url, r.sample.review_id);
    });
  };
  const enterRole = r => run(async () => landing(await signIn(r.id, defaultName(r.title))));
  const other = cat ? cat.roles.filter(r => ["reserved", "admin"].includes(r.kind)) : [];
  const ex = sum && sum.critical_observations.find(o => o.id === sum.example_observation.id);
  const sub = sum && sum.submission;
  const roleName = r => (lang === "hi" && r.title_hi ? r.title_hi : r.title);
  const levelName = l => (lang === "hi" && l.hi ? l.hi.replace(/^.*?- /, "") : l.name);

  const roleList = l => (
    <ul className="flow__roles">
      {inLevel(cat, l.n).map(r => (
        <li key={r.id}>
          <button type="button" className="flow__role" disabled={busy} aria-label={t("SGN-11", { role: roleName(r), level: l.name })} onClick={() => enterRole(r)}>
            {roleName(r)}<Icon name="next" size={12} />
          </button>
        </li>
      ))}
    </ul>
  );

  return (
    <>
      <a className="skip-link" href="#main">{t("NAV-14")}</a>
      <header className="navbar">
        <Link to="/" className="navbar-brand"><img src="/favicon.svg" width="20" height="20" alt="" />{t("NAV-01")}</Link>
        <nav className="navbar-utility" aria-label={t("SGN-38")}>
          <a href="/guide">{t("SGN-29")}</a>
          <button type="button" className="btn btn-link" lang={lang === "en" ? "hi" : "en"} onClick={() => setLang(lang === "en" ? "hi" : "en")}>{t("NAV-08")}</button>
        </nav>
      </header>
      <main id="main" className="container signin" tabIndex={-1}>
        <h1 className="signin__title"><img className="signin__mark" src="/icon.svg" width="48" height="48" alt="" />{t("NAV-01")}</h1>
        <p className="signin__tag">{t("SGN-20")}</p>
        {error ? <Alert kind="danger">{error}</Alert> : null}
        <section className="signin__sample" aria-labelledby="sg-sample">
          <div className="signin__sample-main">
            <p className="signin__label" id="sg-sample">{t("SGN-21")}</p>
            {sum ? (
              <p className="signin__result">{rich(t("SGN-22"), { title: <strong>{sampleName(sum.sample.title)}</strong>, obs: <strong>{sum.counts.observations}</strong>, crit: <strong>{sum.counts.by_grade.Critical}</strong>, docs: <strong>{sum.counts.documents}</strong> })}</p>
            ) : <Skeleton h={26} w="70%" />}
            {ex ? (
              <p className="signin__example">
                <span className="signin__label">{t("SGN-23")}</span>
                <a href={ex.url} className="signin__obs" onClick={e => openSample(e, ex.url)}>{ex.id}</a>
                <span className="signin__ex-title">{ex.title}</span>
                {ex.sources.map(s => <a key={s.url} href={s.url} className="source-ref" onClick={e => openSample(e, s.url)}><Icon name="doc" size={12} />{s.label}</a>)}
              </p>
            ) : null}
          </div>
          <div className="signin__go">
            <a href="/evaluate" className="btn btn-primary btn-lg" aria-disabled={busy ? "true" : undefined} onClick={e => openSample(e, "/evaluate")}><Icon name="eye" size={16} /> {t("SGN-24")}</a>
            <span className="signin__help">{t("SGN-25")}</span>
          </div>
        </section>
        <section className="signin__levels" aria-labelledby="sg-levels">
          <div className="signin__head">
            <h2 id="sg-levels">{t("SGN-26")}</h2>
            <span className="signin__label">{t("SGN-12")}</span>
          </div>
          <ol className="flow" aria-label={t("SGN-13")}>
            <li className="flow__end"><Icon name="doc" size={26} /><span>{t("SGN-14")}</span></li>
            {cat && cat.levels.length ? cat.levels.map((l, i) => (
              <li key={l.n} className="flow__item">
                <Icon name="arrow" size={22} className="flow__arrow" />
                {narrow ? (
                  <details className="flow__level" open={i === 0}>
                    <summary className="flow__lh"><span className="flow__n" aria-hidden="true">{l.n}</span>{levelName(l)}</summary>
                    <a href={`/evaluate?as=${levelKey(l.n)}`} className="flow__open" aria-label={t("SGN-34", { n: l.n, level: l.name })} onClick={e => openSample(e, `/evaluate?as=${levelKey(l.n)}`)}>{t("SGN-35", { n: l.n })}<Icon name="next" size={12} /></a>
                    <p className="signin__label flow__as">{t("SGN-27")}</p>
                    {roleList(l)}
                  </details>
                ) : (
                  <section className="flow__level" aria-labelledby={`lv${l.n}`}>
                    <h3 id={`lv${l.n}`} className="flow__lh"><span className="flow__n" aria-hidden="true">{l.n}</span>{levelName(l)}</h3>
                    <p className="signin__label flow__as">{t("SGN-27")}</p>
                    {roleList(l)}
                  </section>
                )}
              </li>
            )) : [0, 1, 2, 3].map(i => <li key={i} className="flow__item"><Icon name="arrow" size={22} className="flow__arrow" /><Skeleton h={150} w={236} /></li>)}
            <li className="flow__item flow__end flow__end--ext"><Icon name="arrow" size={22} className="flow__arrow" /><span><Icon name="circle" size={26} /><br />{t("EVB-08")}</span></li>
          </ol>
          {other.length ? (
            <div className="signin__other">
              <span className="signin__label">{t("SGN-28")}</span>
              <ul aria-label={t("SGN-28")}>
                {other.map(r => <li key={r.id}><button type="button" className="btn btn-link" disabled={busy} aria-label={t("SGN-11d", { role: roleName(r) })} onClick={() => enterRole(r)}>{roleName(r)}</button></li>)}
              </ul>
            </div>
          ) : null}
        </section>
      </main>
      <footer className="signin__foot">
        <nav aria-label={t("SGN-33")}>
          <Link to="/help">{t("NAV-05")}</Link> · <Link to="/help/privacy">{t("SGN-16")}</Link> · <a href="/guide">{t("SGN-29")}</a> · <a href="/docs">{t("SGN-30")}</a>
          {sub ? <>{sub.repository ? <> · <a href={sub.repository} rel="noopener">{t("SGN-31")}</a></> : null}{sub.video ? <> · <a href={sub.video} rel="noopener">{t("SGN-32")}</a></> : null} · <span>{t("SGN-36", { v: sum.product.version })}</span></> : null}
        </nav>
        <p className="signin__credit">{t("SGN-39")}</p>
      </footer>
    </>
  );
}
