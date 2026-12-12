/**
 * @module   app/ReadOnlyBanner
 * @layer    ui
 * @stability stable
 *
 * Banner shown on saved (showcase / pinned) analyses. They are read only for everyone, so nothing on them can be
 * decided, forwarded, approved, extended or deleted; one click makes the visitor an owned, editable copy
 * (`POST /api/runs/<id>/clone`) and opens it. Nothing is re-analysed and no AI call is made.
 *
 * Props: run (needs `id`, `showcase`/`pinned`), className.
 * Side effects: creates a copy on the server and navigates to it.
 */
import { useState } from "react";
import { cloneRun } from "./api";
import { navigate } from "./router";
import { Button, Callout, useToast } from "./ui";

/** True for analyses nobody may change. @param {{showcase?:boolean, pinned?:boolean}|null} run */
export const isReadOnly = run => !!(run && (run.showcase || run.pinned));

/** @param {{run:object, className?:string}} props Renders nothing for an editable run. */
export default function ReadOnlyBanner({ run, className = "" }) {
  const [busy, setBusy] = useState(false); const [err, setErr] = useState("");
  const toast = useToast();
  if (!isReadOnly(run)) return null;
  const copy = async () => {
    setBusy(true); setErr("");
    const r = await cloneRun(run.id).catch(() => ({ error: "Could not reach the server. Please try again." }));
    setBusy(false);
    if (r.error) { setErr(r.error); return; }
    toast("Your copy is ready. Decisions, hand-offs and uploads now apply to it.", { tone: "ok" });
    navigate(`/review/${r.run_id}`);
  };
  return <div className={`ro-banner no-print ${className}`}>
    <Callout tone="info" icon="pin">
      <div className="ro-row">
        <span><strong>Saved analysis - read only.</strong> Make my copy to decide, forward or approve.</span>
        <Button size="sm" icon="copy" loading={busy} onClick={copy}>Make my copy</Button>
      </div>
      {err && <p className="small crit-text" role="alert">{err}</p>}
    </Callout>
  </div>;
}
