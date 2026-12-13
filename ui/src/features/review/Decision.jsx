/**
 * @module   features/review/Decision
 * @layer    ui
 * @stability stub
 *
 * STUB (owner: review-workspace agent). COPY_DECK B10 Decision page: GET /api/v2/reviews/<rid>/decision, PUT draft-note, POST movements / certificates.
 * Contract: default export receives `{ review, route, me, reload }` (see ui/src/README_V2.md). Replace the body; keep
 * the export and props.
 */
import { EmptyState } from "../../app/components";

export default function Decision({ review }) {
  return <EmptyState title="Decision">This section of {review.short_title} is being built.</EmptyState>;
}
