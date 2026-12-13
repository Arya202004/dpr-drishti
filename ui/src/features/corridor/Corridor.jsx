/**
 * @module   features/corridor/Corridor
 * @layer    ui
 * @stability stub
 *
 * STUB (owner: corridor-register agent). COPY_DECK B7 Corridor: Line Diagram, Corridor Map, Road Preview, Sheet; GET /api/v2/reviews/<rid>/alignment and /register; shared selection ?sel=&ch=&view=.
 * Contract: default export receives `{ review, route, me, reload }` (see ui/src/README_V2.md). Replace the body; keep
 * the export and props.
 */
import { EmptyState } from "../../app/components";

export default function Corridor({ review }) {
  return <EmptyState title="Corridor">This section of {review.short_title} is being built.</EmptyState>;
}
