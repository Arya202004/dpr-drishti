/**
 * @module   features/review/Overview
 * @layer    ui
 * @stability stub
 *
 * STUB (owner: review-workspace agent). COPY_DECK B3. Contract: default export receives
 * `{ review, route, me, reload }` where `review` is the GET /api/v2/reviews/<rid> bundle. Replace the body; keep the
 * export and props. This stub shows the project facts with their SourceRefs so R-SRC can be exercised end to end.
 */
import { SummaryList, NotSourced } from "../../app/components";

export default function Overview({ review }) {
  const facts = review.facts || [];
  return (
    <div className="row">
      <section className="col-7 section" aria-labelledby="ov-h">
        <h2 id="ov-h">{review.position.text}</h2>
        <p className="ink-2">
          {review.counts.decided} of {review.counts.observations} observations decided;{" "}
          {review.counts.critical_to_decide} Critical to decide. Screen pending: Overview (B3).
        </p>
      </section>
      <section className="col-5 section" aria-labelledby="facts-h">
        <h2 id="facts-h" style={{ fontSize: "var(--fs-16)" }}>Project facts as stated in the submission</h2>
        {facts.length ? <SummaryList items={facts.map(f => ({ key: f.key, label: f.label, value: f.value, refs: f.refs }))} /> : <NotSourced />}
      </section>
    </div>
  );
}
