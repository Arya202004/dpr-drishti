/**
 * @module   app/enter
 * @layer    ui
 * @stability stable
 *
 * Opening the sample in one round trip (PERFORMANCE plan item 7). `POST /api/v2/enter` signs the visitor in as the
 * evaluator and answers with what the first screen reads - who they are, the Overview bundle of their copy and the Decision
 * page data - which this module hands to the caches that would otherwise each make a request after the sign-in
 * (login, then /me, then the bundle, then the decision data: four sequential round trips).
 *
 *   enterEvaluator({prime})  -> the login answer ({token, sample:{review_id}, ...}); prime "overview" (default) or "none"
 */
import { api, visitorId } from "./api";
import { adopt } from "./session";
import { primeReview } from "./useReview";
import { primeDecision } from "../features/review/useReviewData";

/**
 * Sign in as the evaluator and prime the session, the Overview bundle and the Decision data.
 * @param {{prime?: "overview"|"none"}} [opts] `none` when the first screen is not the Overview (only the sign-in is wanted)
 * @returns {Promise<object>} the login answer
 */
export async function enterEvaluator({ prime = "overview" } = {}) {
  const r = await api.post("/api/v2/enter", { visitor: visitorId(), prime });
  adopt(r.login.token, r.me);
  if (r.review) primeReview(r.review);
  if (r.review && r.decision) primeDecision(r.review, r.decision);
  return r.login;
}
