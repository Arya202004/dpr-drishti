/**
 * @module   features/review/History
 * @layer    ui
 * @stability stub
 *
 * STUB (owner: review-workspace agent). COPY_DECK B9 History: GET /api/v2/reviews/<rid>/history (filters, record_check).
 * Contract: default export receives `{ review, route, me, reload }` (see ui/src/README_V2.md). Replace the body; keep
 * the export and props.
 */
import { EmptyState } from "../../app/components";

export default function History({ review }) {
  return <EmptyState title="History">This section of {review.short_title} is being built.</EmptyState>;
}
