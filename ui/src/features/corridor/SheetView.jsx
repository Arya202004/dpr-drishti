/**
 * @module   features/corridor/SheetView
 * @layer    ui
 * @stability stable
 *
 * Sheet view of the Corridor (COPY_DECK B7.4): the drawing sheet that covers the chosen chainage, rendered by the
 * existing page endpoint (POST /api/page, cached per document and page on the server), with a vertical line at that
 * chainage when the sheet's chainage axis was calibrated at import (server/corridor/extract.py `fit_axis`); otherwise
 * the sheet opens plain with the note "position on sheet not calibrated" (VIZ_SPEC 9.2).
 *
 * Props: {data, ch, rid}. Drawing set switch PnP / RFD (SHT-02); previous / next sheet; SHT-03 when no sheet covers
 * the chainage. The title block range of each sheet is its SourceRef.
 */
import { useEffect, useState } from "react";
import { api } from "../../app/api";
import { Link, Skeleton } from "../../app/components";
import { chainage, chainageRange } from "../../app/format";
import { RefLink, Segmented } from "./parts";
import { sheetsAt } from "./model";

const SET_WORDS = { PnP: "Plan and profile (PnP)", RFD: "Road furniture (RFD)" };

export default function SheetView({ data, ch, rid, onCursor }) {
  const sets = Object.keys(data.sheets || {}).filter(k => (data.sheets[k] || []).length);
  const [set, setSet] = useState(sets[0] || null);
  const [img, setImg] = useState({ loading: true });
  const sheets = (set && data.sheets[set]) || [];
  const m = ch ?? data.extent?.from_m;
  const covering = sheetsAt(sheets, m);
  const sheet = covering[0] || null;

  useEffect(() => {
    if (!sheet) return undefined;
    let url = null;
    let live = true;
    setImg({ loading: true });
    api.blob("/api/page", { docid: sheet.doc_id, page: sheet.page, width: 1400 })
      .then(b => { url = URL.createObjectURL(b); if (live) setImg({ src: url }); })
      .catch(e => live && setImg({ error: e.message }));
    return () => { live = false; if (url) URL.revokeObjectURL(url); };
  }, [sheet?.doc_id, sheet?.page]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!sets.length) return <div className="cor-empty">No drawing sheets with a chainage range in their title block were read for this review.</div>;
  const idx = sheet ? sheets.indexOf(sheet) : -1;
  const before = sheets.filter(s => s.to_m < m).slice(-1)[0];
  const after = sheets.find(s => s.from_m > m);
  const x = sheet && sheet.axis ? sheet.axis.a * m + sheet.axis.b : null;
  const go = s => onCursor(Math.max(s.from_m, Math.min(s.to_m, m < s.from_m ? s.from_m : s.to_m)), { replace: false });

  return (
    <div className="sv">
      <div className="sv-bar">
        <h3 className="cor-h3">
          {sheet ? <>Sheet covering {chainage(m)}: {set} sheet {sheet.sheet_no || "-"} (page {sheet.page})</> : <>No sheet of {set} covers {chainage(m)}</>}
        </h3>
        {sets.length > 1 ? <Segmented label="Drawing set" size="sm" value={set} onChange={setSet} items={sets.map(k => ({ id: k, label: SET_WORDS[k] || k }))} /> : null}
      </div>
      {sheet ? (
        <>
          <div className="sv-meta cor-meta">
            Title block: {chainageRange(sheet.from_m, sheet.to_m)} <RefLink refs={data.refs} id={sheet.ref} />
            {covering.length > 1 ? <> &middot; {covering.length - 1} more sheet{covering.length > 2 ? "s" : ""} also cover this chainage</> : null}
            {x == null ? <> &middot; position on sheet not calibrated, so no line is drawn</> : <> &middot; the vertical line is placed on the sheet's chainage axis</>}
          </div>
          <div className="sv-page">
            {img.loading ? <Skeleton h={480} /> : null}
            {img.error ? <div className="cor-empty">{img.error}</div> : null}
            {img.src ? (
              <div className="sv-img">
                <img src={img.src} alt={`${set} page ${sheet.page}, ${chainageRange(sheet.from_m, sheet.to_m)}${x != null ? `, with a vertical line at ${chainage(m)}` : ""}.`} />
                {x != null && x > 0 && x < 1 ? (
                  <div className="sv-line" style={{ left: `${x * 100}%` }}><span>{chainage(m)}</span></div>
                ) : null}
              </div>
            ) : null}
          </div>
          <div className="sv-nav">
            {idx > 0 ? <button type="button" className="btn btn-link" onClick={() => go(sheets[idx - 1])}>Previous sheet (page {sheets[idx - 1].page})</button> : <span />}
            <Link to={`/reviews/${rid}/documents/${sheet.doc_id}/p/${sheet.page}`}>Open in Documents</Link>
            {idx < sheets.length - 1 ? <button type="button" className="btn btn-link" onClick={() => go(sheets[idx + 1])}>Next sheet (page {sheets[idx + 1].page})</button> : <span />}
          </div>
        </>
      ) : (
        <p className="cor-meta">
          Nearest sheets: {before ? <button type="button" className="btn btn-link" onClick={() => go(before)}>page {before.page} ({chainageRange(before.from_m, before.to_m)})</button> : "none before"}
          {" and "}
          {after ? <button type="button" className="btn btn-link" onClick={() => go(after)}>page {after.page} ({chainageRange(after.from_m, after.to_m)})</button> : "none after"}.
        </p>
      )}
    </div>
  );
}
