/**
 * @module   features/desk/Insights
 * @layer    ui
 * @stability stable
 *
 * The role-specific insights block of a desk (R-ROLE). Every insight is one labelled, sourced statement computed by
 * the server for this role (`desk.insights[]`, docs/API.md): its label, the statement, its status (computed from the
 * review record, a verified rule, or interpreted by Drishti) and its definition, shown on hover and under "More"
 * with the data it used and its basis. Nothing here is decorative: the server returns an insight only when its list
 * is not empty, so a role without insights shows no block. COPY_DECK DSK-01..DSK-07.
 */
import { Link, ObsLink } from "../../app/components";
import { t } from "../../app/i18n";
import { insightLink, statusOf } from "./model";

/**
 * One insight row.
 * @param {{insight: object}} props an entry of `desk.insights`
 */
function Insight({ insight }) {
  const src = insight.source || {};
  const to = insightLink(insight);
  const rid = (insight.review_ids || [])[0];
  const status = statusOf(insight);
  return (
    <li className="insight" title={src.definition || undefined}>
      <div className="insight__label">{insight.label}<span className={`insight__tag insight__tag--${status}`}>{t(`DSK-03${status}`)}</span></div>
      <p className="insight__text">
        {insight.text}{" "}
        {rid && insight.observation_ids && insight.observation_ids.length
          ? <span className="rv-ids">{insight.observation_ids.slice(0, 8).map(id => <ObsLink key={id} rid={rid} id={id} />)}</span> : null}
        {to ? <Link to={to} className="insight__open">{t("DSK-07")}</Link> : null}
      </p>
      {src.definition ? (
        <details className="insight__more">
          <summary>{t("DSK-02")}</summary>
          <dl className="insight__dl">
            <dt>{t("DSK-04")}</dt><dd>{src.definition}</dd>
            {src.data && src.data.length ? <><dt>{t("DSK-05")}</dt><dd>{src.data.join(", ")}</dd></> : null}
            {src.basis ? <><dt>{t("DSK-06")}</dt><dd>{src.basis}</dd></> : null}
          </dl>
        </details>
      ) : null}
    </li>
  );
}

/**
 * The insights block; renders nothing when the desk has none.
 * @param {{insights: object[]}} props `desk.insights`
 * @returns {(JSX.Element|null)}
 */
export default function Insights({ insights }) {
  if (!insights || !insights.length) return null;
  return (
    <section className="rv-section insights" aria-labelledby="dsk-insights">
      <div className="rv-section__h"><h2 id="dsk-insights">{t("DSK-01")}</h2></div>
      <ul className="insights__list">{insights.map(i => <Insight key={i.key} insight={i} />)}</ul>
    </section>
  );
}

