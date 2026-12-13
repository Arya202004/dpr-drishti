/**
 * @module   features/desk/AppraisalHome
 * @layer    ui
 * @stability stable
 *
 * The Appraisal desk home (COPY_DECK B2.10, B3.6; mockup 12): under the one-row inbox table the brief of that review -
 * a headline of the Critical and Major observations that stand, the open list, who decided what and the certificates
 * on file - with the role's one primary action ("Record recommendation") and "Print record". The brief is the same
 * component as the Overview at Level 4 (features/review/Brief); data is the review bundle, read once and cached.
 * The primary label comes from the bundle (`permissions.primary`), so a committee member who only reads gets no button.
 */
import { Icon } from "../../app/components";
import { t } from "../../app/i18n";
import { navigate } from "../../app/router";
import { useReview } from "../../app/useReview";
import ExportButton from "../export/ExportButton";
import Brief from "../review/Brief";
import { briefStates } from "../review/model";
import { briefHeadline } from "./model";

/**
 * @param {{reviewId: string}} props the review shown in the first row of the desk
 * @returns {(JSX.Element|null)}
 */
export default function AppraisalHome({ reviewId }) {
  const { review } = useReview(reviewId);
  if (!review) return <div className="desk__brief" aria-busy="true"><span className="skeleton" style={{ height: 240 }} /></div>;
  const headline = briefHeadline(briefStates(review.observations)).map(c => t(c.id, { what: c.what })).join("; ");
  const prim = review.permissions.primary;
  const lead = (
    <div className="desk__brief-head">
      <div>
        <div className="rv-lbl">{t("DSK-32")}</div>
        <h2 id="ov-brief" className="desk__headline"><Icon name="critical" size={18} /> {headline}</h2>
      </div>
      <div className="desk__brief-actions">
        {prim ? <button type="button" className="btn btn-primary" onClick={() => navigate(`/reviews/${review.id}/decision`)}>{prim.label}</button> : null}
        <ExportButton rid={review.id} artefact="decision-record" label={t("DSK-31")} />
      </div>
    </div>
  );
  return <Brief review={review} lead={lead} />;
}
