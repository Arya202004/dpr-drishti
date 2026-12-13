/**
 * @module   features/review/Overview
 * @layer    ui
 * @stability stable
 *
 * Review > Overview (COPY_DECK B3; mockup 03 with variant O4). Question: "What must I do at my level, and is this ready
 * to go forward?" Reading order: 1 readiness headline with the first blocking reason, 2 the one primary ("Decide Critical
 * observations"), 3 task list - its first row "Decide Critical" is opened into the Critical observations still to decide,
 * each with its title and page references (O4) - 4 counts by grade and decision, 5 project facts (each with its source), 6 coverage
 * counts, 7 observations along the corridor.
 *
 * Role lens (review.lens, server/lens.py): `first` decides the lead block - "tasks" for the level holding the review,
 * "brief" for the Appraisal desk (B3.6: open Critical and Major, who decided what, certificates), "facts" for roles
 * that only read or remark. Lens insights (referred to you, dismissed earlier, awaiting countersignature) are shown
 * under the headline with their observation ids.
 *
 * Data in: `review` bundle; Decision page checklist (GET .../decision, cached by review version); role catalogue
 * (certificates). Rows: OVR-01..OVR-74 (strings.js).
 */
import { Fragment, useMemo } from "react";
import { GradeMark, Icon, Link, NotSourced, ObsLink, SourceRefs } from "../../app/components";
import { t, useLang } from "../../app/i18n";
import { chainageShort } from "../../app/format";
import { GRADES } from "../../app/grades";
import { navigate } from "../../app/router";
import { blockerText, distinctRefs, gradeStatusTable, observationsUrl as listUrl, readiness, shortLabel } from "./model";
import { useDecisionPage } from "./useReviewData";
import Brief from "./Brief";

const ACTION_WORDS = { forward: "forward", put_up: "put up", recommend: "record the recommendation", record_outcome: "record the outcome", record_certificate: "submit the report", reserved_decision: "record the decision" };

/**
 * The Critical observations still to decide, in id order (O4: the first task row "Decide Critical" opens into them, each with its
 * page references). The ids are the review's own (`counts.critical_to_decide_ids`), never a fixed list.
 */
const criticalRows = review => {
  const ids = new Set(review.counts.critical_to_decide_ids || []);
  return review.observations.filter(o => ids.has(o.id)).sort((a, b) => a.id.localeCompare(b.id, "en", { numeric: true }));
};

/**
 * Overview tab of a review.
 * @param {{review: object, me: object}} props  `review` is the GET /api/v2/reviews/<rid> bundle (with `lens`)
 * @returns {JSX.Element}
 */
export default function Overview({ review, me }) {
  useLang();
  const lens = review.lens || { first: "facts", mode: "read", insights: [] };
  const table = useMemo(() => gradeStatusTable(review.observations), [review.observations]);
  return (
    <div className="ov rv-root rv-quiet">
      <div>
        {lens.first === "brief" ? <Brief review={review} /> : null}
        {lens.first === "tasks" ? <Readiness review={review} lens={lens} me={me} /> : <Status review={review} lens={lens} />}
        {lens.id === "structures" ? <StructureStates review={review} /> : null}
        <Counts review={review} table={table} />
        <Corridor review={review} />
      </div>
      <div className="ov__side">
        <Facts review={review} />
        <Coverage review={review} />
      </div>
    </div>
  );
}

function Insights({ review, lens }) {
  if (!lens.insights || !lens.insights.length) return null;
  return (
    <ul className="ov__insights" aria-label="Points for your level">
      {lens.insights.map(i => (
        <li key={i.key}>{i.text} <span className="rv-ids">{i.ids.slice(0, 8).map(id => <ObsLink key={id} rid={review.id} id={id} />)}</span></li>
      ))}
    </ul>
  );
}

/** B3.1 readiness sentence, primary and task list for the level that holds the review. */
function Readiness({ review, lens, me }) {
  const { data } = useDecisionPage(review);
  const c = review.counts;
  const blocker = data ? readiness(review, data).blocker : null; // the same function the Decision page uses: the two headlines cannot disagree
  const words = data ? ACTION_WORDS[data.action] || data.label.toLowerCase() : "";
  const critIds = c.critical_to_decide_ids || [];
  const deciding = lens.mode === "decide" || lens.mode === "propose";
  const others = c.to_decide - c.critical_to_decide;
  const tasks = [];
  if (deciding) {
    tasks.push({ id: "crit", label: t("OVR-04"), n: c.critical_to_decide, done: !c.critical_to_decide, to: listUrl(review, { grade: ["Critical"], status: ["to_decide"] }), rows: criticalRows(review) });
    tasks.push({ id: "rest", label: t("OVR-05"), n: others, done: !others, to: listUrl(review, { grade: ["Major", "Minor", "Advisory"], status: ["to_decide"] }) });
  }
  (data ? data.checklist : []).filter(r => !["critical_decided", "others_undecided"].includes(r.id) && !(r.id === "record_check" && r.done))
    .forEach(r => tasks.push({ id: r.id, label: shortLabel(r.label), title: r.label, done: r.done, to: `/reviews/${review.id}/decision#${r.id}` }));

  return (
    <section className="rv-section" aria-labelledby="ov-head">
      <p className="rv-lbl">{review.position.level_label}</p>
      <h2 id="ov-head" className="ov__head">
        {!data ? " " : blocker ? (
          <>
            {t("OVR-01", { action: words })}{" "}
            <span className={blocker.id === "critical_decided" ? "ov__crit" : undefined}>
              {blocker.id === "critical_decided" ? <Icon name="critical" size={14} /> : null}
              <span style={{ color: "var(--ink)" }}>{blockerText(blocker)}</span>
            </span>
          </>
        ) : t("OVR-02", { action: words })}
      </h2>
      <p className="ov__sub">
        {blocker && blocker.observations ? <><span className="rv-ids">{blocker.observations.map(id => <ObsLink key={id} rid={review.id} id={id} />)}</span><span className="rv-sep" aria-hidden="true">·</span></> : null}
        {deciding ? <span>{t("OVR-01b", { d: c.decided, n: c.observations })}</span> : null}
      </p>
      <Insights review={review} lens={lens} />
      {deciding && critIds.length ? (
        <button type="button" className="btn btn-primary ov__primary" onClick={() => navigate(listUrl(review, { grade: ["Critical"], status: ["to_decide"] }, critIds[0]))}>
          {t("OVR-04p")}
        </button>
      ) : null}
      <table className="rv-table flush ov__tasks">
        <caption className="visually-hidden">{t("OVR-03", { level: review.position.level_label })}{me ? ` (${me.role.title})` : ""}</caption>
        <tbody>
          {tasks.map(k => (
            <Fragment key={k.id}>
              <tr>
                <td><Link to={k.to} title={k.title}>{k.label}</Link></td>
                <td className="num">{k.n ? <strong><em>{k.n}</em></strong> : null}</td>
                <td><span className={`rv-state rv-state--${k.done ? "done" : "todo"}`}>{k.done ? t("OVR-10c") : t("OVR-10i")}</span></td>
              </tr>
              {(k.rows || []).map(o => (
                <tr key={o.id} className="ov__critrow">
                  <td colSpan={3}>
                    <div className="ov__crit-row">
                      <ObsLink rid={review.id} id={o.id} />
                      <span className="ov__crit-title">{o.title}</span>
                      <span className="ov__crit-src"><SourceRefs refs={distinctRefs(o.refs)} max={2} compact /></span>
                    </div>
                  </td>
                </tr>
              ))}
            </Fragment>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Lead block for roles that do not hold the review: where it is and what has been decided. */
function Status({ review, lens }) {
  const c = review.counts;
  return (
    <section className="rv-section" aria-labelledby="ov-status">
      <p className="rv-lbl">{review.position.level_label}</p>
      <h2 id="ov-status" className="ov__head">{review.position.text}</h2>
      {lens.mode === "decide" || lens.mode === "propose" ? <p className="ov__sub">{t("OVR-01b", { d: c.decided, n: c.observations })}</p> : null}
      <Insights review={review} lens={lens} />
    </section>
  );
}

/** Domain Expert lead: how the structures compare between documents (the review's own counts, each with its register link). */
function StructureStates({ review }) {
  const s = review.counts.structure_states || {};
  const rows = [["ALL_AGREE", "OVR-75a"], ["CH_DIFFERS", "OVR-75b"], ["TYPE_DIFFERS", "OVR-75c"], ["ONE_SOURCE", "OVR-75d"], ["EXISTING_ONLY", "OVR-75e"], ["NOT_COMPARABLE", "OVR-75f"]];
  return (
    <section className="rv-section" aria-labelledby="ov-struct">
      <div className="rv-section__h"><h2 id="ov-struct">{t("OVR-75")}</h2><span className="rv-meta">{t("OVR-75n", { n: review.counts.structures })}</span>
        <span style={{ marginLeft: "auto" }}><Link to={`/reviews/${review.id}/register`}>{t("OVR-75r")}</Link></span></div>
      <table className="rv-table flush">
        <caption className="visually-hidden">{t("OVR-75")}</caption>
        <tbody>{rows.map(([k, id]) => <tr key={k}><td>{t(id)}</td><td className="num">{s[k] || 0}</td></tr>)}</tbody>
      </table>
    </section>
  );
}

/** Shown with the corridor strip when few observations sit at one chainage: where the documents disagree about structures. */
function StructureDiffs({ review }) {
  const n = review.counts.structures_differ || 0; // one definition, made on the server (reviews.DIFF_STATES), the same number the Corridor shows
  if (!n) return null;
  return <p className="ov__sub"><Link to={`/reviews/${review.id}/register`}>{t("OVR-76", { n, total: review.counts.structures })}</Link></p>;
}

/** B3.2 counts table by grade and decision; each non-zero cell opens the filtered list. */
function Counts({ review, table }) {
  const cols = [["to_decide", "OVR-22t"], ["accepted", "OVR-22a"], ["dismissed", "OVR-22d"], ["referred", "OVR-22f"]];
  const cell = (grade, st, n) => (n ? <Link to={listUrl(review, { grade: grade ? [grade] : [], status: [st] })}>{n}</Link> : <span className="rv-meta">0</span>);
  return (
    <section className="rv-section" aria-labelledby="ov-counts">
      <div className="rv-section__h"><h2 id="ov-counts">{t("OVR-20")}</h2><span className="rv-meta">{t("OVR-21", { at: review.record_check.checked_at })}</span></div>
      <table className="rv-table flush ov__counts">
        <caption className="visually-hidden">{t("OVR-20")}</caption>
        <thead><tr><th>{t("OVR-22g")}</th>{cols.map(([k, id]) => <th key={k} className="num">{t(id)}</th>)}<th className="num">{t("OVR-22n")}</th></tr></thead>
        <tbody>
          {GRADES.map(g => (
            <tr key={g}><td><GradeMark grade={g} /></td>{cols.map(([k]) => <td key={k} className="num">{cell(g, k, table.rows[g][k])}</td>)}<td className="num"><strong>{table.rows[g].total}</strong></td></tr>
          ))}
          <tr className="total"><td>{t("OVR-22n")}</td>{cols.map(([k]) => <td key={k} className="num">{cell(null, k, table.total[k])}</td>)}<td className="num">{table.total.total}</td></tr>
        </tbody>
      </table>
      <p className="ov__note">{t("OVR-24", { stage: review.graded_for })}</p>
    </section>
  );
}

/**
 * B3.5 observations along the corridor (observation track only). Positions are the server's `o.chainage` - the one
 * field the list, the detail and the Corridor also read - so every screen gives the same placed and not-placed count.
 */
function Corridor({ review }) {
  const placed = review.observations.filter(o => o.chainage);
  const total = review.counts.observations;
  const span = review.extent_m;
  const pos = m => `${((m - span[0]) / (span[1] - span[0])) * 100}%`;
  return (
    <section className="rv-section" aria-labelledby="ov-corr">
      <div className="rv-section__h">
        <h2 id="ov-corr">{t("OVR-60")}</h2>
        <span className="rv-meta">{placed.length ? t("OVR-61", { n: placed.length, total, m: total - placed.length }) : t("OVR-61z", { total })}</span>
        <span style={{ marginLeft: "auto" }}><Link to={`/reviews/${review.id}/corridor`}>{t("OVR-64")}</Link></span>
      </div>
      {placed.length < 5 ? <StructureDiffs review={review} /> : null}
      {placed.length && span ? (
        <>
          <div className="ov__track" role="list" aria-label="Observations by design chainage">
            {placed.map(o => (
              <button key={o.id} type="button" role="listitem" className="ov__pin" style={{ left: pos(o.chainage.design_m) }} title={`${o.chainage.label} (${o.chainage.basis})`}
                onClick={() => navigate(`/reviews/${review.id}/observations/${o.id}`)} aria-label={`${o.id}, ${o.grade.display}, at ${o.chainage.label}`}>
                <span>{o.id}</span><GradeMark grade={o.grade.display} bare />
              </button>
            ))}
          </div>
          <div className="ov__ticks" aria-hidden="true"><span>{chainageShort(span[0])}</span><span>design km</span><span>{chainageShort(span[1])}</span></div>
        </>
      ) : null}
    </section>
  );
}

/** B3.3 project facts as stated in the submission, each followed by its source (R-SRC). */
function Facts({ review }) {
  const facts = review.facts || [];
  return (
    <section className="rv-section ov__facts" aria-labelledby="ov-facts">
      <div className="rv-section__h"><h2 id="ov-facts">{t("OVR-30")}</h2><span className="rv-meta">{t("OVR-30s")}</span></div>
      {facts.length ? (
        <dl>
          {facts.map(f => (
            <div key={f.key} style={{ display: "contents" }}>
              <dt>{f.label}</dt>
              <dd>{f.value}{f.refs && f.refs.length ? <SourceRefs refs={f.refs} /> : <NotSourced />}</dd>
            </div>
          ))}
        </dl>
      ) : <NotSourced />}
    </section>
  );
}

/** B3.4 coverage: what was checked without an observation and what was not checked. */
function Coverage({ review }) {
  const lists = [["OVR-52", review.checked_and_ok || []], ["OVR-53", review.not_checked || []]];
  return (
    <section className="rv-section ov__cov" aria-labelledby="ov-cov">
      <div className="rv-section__h"><h2 id="ov-cov">{t("OVR-50")}</h2></div>
      {lists.map(([id, rows]) => (
        <details key={id}>
          <summary><span>{t(id)}</span><strong>{rows.length}</strong></summary>
          <ol>{rows.map(r => <li key={r.id}>{r.text}</li>)}</ol>
        </details>
      ))}
    </section>
  );
}
