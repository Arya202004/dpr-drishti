/**
 * @module   features/register/Register
 * @layer    ui
 * @stability stub
 *
 * STUB (owner: corridor-register agent). COPY_DECK B8 Register: counts, structures, sign groups; GET /api/v2/reviews/<rid>/register.
 * Contract: default export receives `{ review, route, me, reload }` (see ui/src/README_V2.md). Replace the body; keep
 * the export and props.
 */
import { EmptyState } from "../../app/components";

export default function Register({ review }) {
  return <EmptyState title="Register">This section of {review.short_title} is being built.</EmptyState>;
}
