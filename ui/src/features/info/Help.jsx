/**
 * @module   features/info/Help
 * @layer    ui
 * @stability stable
 *
 * Help (COPY_DECK B12; URL /help[/topic]): the place for explanations, so the working screens carry none. Topics: how a
 * review flows (the end-to-end chain, roles by level - from the role catalogue), glossary, grades with a real example
 * each and the materiality level, reading a source reference, the keyboard map with the single-key setting, what the
 * checks cover, language model and privacy, known limits, evaluator guide, about. A visible note says the Hindi text is
 * a draft awaiting official-language review. Open to signed-out visitors (GIGW). Data: GET /api/v2/help, /api/v2/roles.
 */
import { Alert, GradeTag, Link, SummaryList } from "../../app/components";
import KeyLegend from "../../app/components/KeyLegend";
import { t, useLang } from "../../app/i18n";
import { crore } from "../../app/format";
import { useSingleKeys } from "../../app/useKeys";
import { useJson } from "../../app/useJson";
import { useRoles } from "../../app/useRoles";
import "./strings";

const TOPICS = ["flow", "glossary", "grades", "source-reference", "shortcuts", "checks", "privacy", "limits", "evaluator-guide", "about"];
const GLOSSARY = [["Review", "One submission of one stage report as it moves through the review levels."], ["Observation", "A defect or gap in the submission, raised by the checks or by an officer, with a grade, a source and a decision."], ["Remark", "Text an officer adds to one observation. It is part of the review record."], ["Review record", "Every decision, remark, note and movement on a review, in order, with who, when and why. Entries cannot be edited or deleted."], ["Record check", "The automatic check that no entry in the review record has been altered since it was written."]];

/**
 * @param {{route: object, me?: object}} props `route.params.topic` selects the topic (default: how a review flows)
 * @returns {JSX.Element}
 */
export default function Help({ route }) {
  const lang = useLang();
  const topic = TOPICS.includes(route.params.topic) ? route.params.topic : "flow";
  const [help] = useJson(topic === "grades" || topic === "privacy" || topic === "about" ? "/api/v2/help" : null);
  const cat = useRoles();
  const [single, setSingle] = useSingleKeys();
  document.title = `${t("HLP-01")} - DPR Drishti`;

  return (
    <main id="main" className="container info view-enter" tabIndex={-1}>
      <h1>{t("HLP-01")}</h1>
      {lang === "hi" ? <Alert kind="secondary">{t("HLP-15")}</Alert> : null}
      <div className="row">
        <nav className="col-3" aria-label={t("HLP-02")}>
          <ul className="info__topics">
            {TOPICS.map(id => <li key={id}><Link to={`/help/${id}`} aria-current={id === topic ? "page" : undefined}>{t(`HLP-t-${id}`)}</Link></li>)}
          </ul>
        </nav>
        <section className="col-9 section stack" aria-labelledby="help-h">
          <h2 id="help-h">{t(`HLP-t-${topic}`)}</h2>
          {topic === "flow" ? (
            <>
              {cat ? (
                <SummaryList items={cat.levels.map(l => ({ key: l.n, label: lang === "hi" && l.hi ? l.hi : l.label, value: cat.roles.filter(r => r.level === l.n && ["officer", "external"].includes(r.kind)).map(r => (lang === "hi" && r.title_hi ? r.title_hi : r.title)).join("; ") }))} />
              ) : null}
            </>
          ) : topic === "glossary" ? (
            <SummaryList items={GLOSSARY.map(([k, v]) => ({ key: k, label: k, value: v }))} />
          ) : topic === "grades" ? (
            <>
              <p>{t("HLP-04")}</p>
              {help ? (
                <table className="table compact">
                  <thead><tr><th scope="col">{t("HLP-05g")}</th><th scope="col">{t("HLP-05d")}</th><th scope="col">{t("HLP-05e")}</th></tr></thead>
                  <tbody>
                    {help.grades.map(g => (
                      <tr key={g.grade}>
                        <td><GradeTag grade={g.grade} /></td><td>{g.definition}</td>
                        <td>{g.example ? <Link to={`/reviews/${g.example.review_id}/observations/${g.example.observation_id}`}>{g.example.observation_id}</Link> : "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : null}
              {help && help.materiality ? <p>{t("HLP-06", { pct: help.materiality.pct, cr: crore(help.materiality.materiality_cr) })}</p> : null}
            </>
          ) : topic === "source-reference" ? (
            <p>{t("HLP-07")}</p>
          ) : topic === "shortcuts" ? (
            <>
              <label className="cluster"><input type="checkbox" checked={single} onChange={e => setSingle(e.target.checked)} /> {t("HLP-08s")}: {single ? t("HLP-08on") : t("HLP-08off")}</label>
              <KeyLegend />
            </>
          ) : topic === "checks" ? (
            <p>{t("HLP-09")}</p>
          ) : topic === "privacy" ? (
            <p>{t("HLP-10", { state: help ? (help.ai && help.ai.state === "off" ? t("HLP-10off") : t("HLP-10on")) : "" })}</p>
          ) : topic === "limits" ? (
            <ul>{[0, 1, 2, 3, 4, 5, 6].map(i => <li key={i}>{t(`HLP-11-${i}`)}</li>)}</ul>
          ) : topic === "evaluator-guide" ? (
            <>
              <ol>{[1, 2, 3, 4, 5, 6].map(i => <li key={i}>{t(`HLP-12-${i}`)}</li>)}</ol>
              <p><Link to="/reviews">{t("INB-01")}</Link></p>
            </>
          ) : (
            <><p>{t("HLP-13", { v: help ? help.version : "" })}</p><p>{t("HLP-13p")}</p></>
          )}
        </section>
      </div>
    </main>
  );
}
