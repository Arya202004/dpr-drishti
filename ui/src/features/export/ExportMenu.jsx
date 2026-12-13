/**
 * @module   features/export/ExportMenu
 * @layer    ui
 * @stability stable
 *
 * "Print / export" menu of the review header (COPY_DECK RHD-07, B17.1): Print (observation list A4 landscape, note for
 * file, decision record, review summary) and Download (observation list, register, corridor). A menu opens on click
 * (never on hover) and closes with Esc or a pick. On the Observations tab the list print carries the filters of the
 * list on screen (`grade`, `status`), which the print header states (PRT-13).
 *
 *   <ExportMenu rid="..." query={route.query} tab="observations" />
 */
import { useEffect, useRef, useState } from "react";
import { Icon, useToast } from "../../app/components";
import { t } from "../../app/i18n";
import { DOWNLOADS, PRINTS, downloadArtefact, printArtefact } from "./exports";
import "./strings";

/**
 * @param {{rid: string, query: object, tab: string}} props `query` is the route query (list filters), `tab` the open review tab
 * @returns {JSX.Element}
 */
export default function ExportMenu({ rid, query, tab }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState("");
  const box = useRef(null);
  const toast = useToast();
  useEffect(() => {
    if (!open) return undefined;
    const onKey = e => { if (e.key === "Escape") setOpen(false); };
    const onDown = e => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    window.addEventListener("keydown", onKey);
    window.addEventListener("mousedown", onDown);
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("mousedown", onDown); };
  }, [open]);

  const run = async (key, label, job) => {
    setOpen(false);
    setBusy(key);
    try { const file = await job(); if (file) toast(t("TST-12", { file })); } catch { toast(t("ERR-30", { file: label })); }
    setBusy("");
  };
  const filters = tab === "observations" ? { grade: query.grade, status: query.status } : {};
  return (
    <span className="exm" ref={box}>
      <button type="button" className="btn btn-link exm__btn" aria-haspopup="menu" aria-expanded={open} disabled={Boolean(busy)} onClick={() => setOpen(!open)}>
        {busy ? t("LOD-07", { file: busy }) : t("RHD-07")}<Icon name="chevron" size={12} />
      </button>
      {open ? (
        <div className="exm__menu" role="menu" aria-label={t("RHD-07")}>
          <div className="exm__h">{t("PRT-01")}</div>
          {PRINTS.map(p => <button key={p.id} type="button" role="menuitem" className="exm__item" onClick={() => run(t(p.words), t(p.words), () => printArtefact(rid, p.id, p.id === "observation-list" ? filters : {}))}>{t(p.words)}</button>)}
          <div className="exm__h">{t("PRT-05")}</div>
          {DOWNLOADS.map(d => <button key={d.id} type="button" role="menuitem" className="exm__item" onClick={() => run(t(d.words), t(d.words), () => downloadArtefact(rid, d.id))}>{t(d.words)}</button>)}
        </div>
      ) : null}
    </span>
  );
}
