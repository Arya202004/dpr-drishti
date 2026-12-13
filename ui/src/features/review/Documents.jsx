/**
 * @module   features/review/Documents
 * @layer    ui
 * @stability stub
 *
 * STUB (owner: review-workspace agent). COPY_DECK B6 Documents and the page, cell and drawing viewers (/reviews/<rid>/documents/<doc_id>/p/<n>?hl=<ref_id>).
 * Contract: default export receives `{ review, route, me, reload }` (see ui/src/README_V2.md). Replace the body; keep
 * the export and props.
 */
import { EmptyState } from "../../app/components";

export default function Documents({ review }) {
  return <EmptyState title="Documents">This section of {review.short_title} is being built.</EmptyState>;
}
