/**
 * @module   features/export/ExportButton
 * @layer    ui
 * @stability stable
 *
 * One secondary button that prints one artefact (for example "Print record" on the Appraisal desk). It shows the
 * preparing state in the button itself (LOD-07) and reports a failure in a toast (ERR-30).
 *
 *   <ExportButton rid="..." artefact="decision-record" label="Print record" />
 */
import { useState } from "react";
import { useToast } from "../../app/components";
import { t } from "../../app/i18n";
import { printArtefact } from "./exports";
import "./strings";

/**
 * @param {{rid: string, artefact: string, label: string, params?: object}} props
 * @returns {JSX.Element}
 */
export default function ExportButton({ rid, artefact, label, params }) {
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const go = async () => {
    setBusy(true);
    try { await printArtefact(rid, artefact, params); } catch { toast(t("ERR-30", { file: label })); }
    setBusy(false);
  };
  return <button type="button" className="btn btn-secondary" disabled={busy} onClick={go}>{busy ? t("LOD-07", { file: label }) : label}</button>;
}
