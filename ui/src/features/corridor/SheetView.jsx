/**
 * @module   features/corridor/SheetView
 * @layer    ui
 * @stability stable
 *
 * Sheet view of the Corridor (COPY_DECK B7.4): the drawing sheet that covers the chosen chainage, rendered by the
 * authenticated page route (GET /api/v2/reviews/<rid>/pages/<doc>/<n>, app/pageImage: width buckets, ETag, cached per document and page), with a vertical line at that
 * chainage when the sheet's chainage axis was calibrated at import (server/corridor/extract.py `fit_axis`); otherwise
 * the sheet opens plain with the note "position on sheet not calibrated" (VIZ_SPEC 9.2).
 *
 * Props: {data, ch, rid}. Drawing set switch PnP / RFD (SHT-02); previous / next sheet; SHT-03 when no sheet covers
 * the chainage. The title block range of each sheet is its SourceRef.
 */
import { useEffect, useState } from "react";
import { pageUrl } from "../../app/pageImage";
import { Link, Segmented, Skeleton } from "../../app/components";
import { chainage, chainageRange } from "../../app/format";
import { t } from "../../app/i18n";
import { RefLink } from "./parts";
import { sheetsAt } from "./model";

const SET_IDS = { PnP: "SHT-02p", RFD: "SHT-02r" };

/**
 * Sheet view of the corridor.
 * @param {{data: object, ch?: number, rid: string, onCursor: (m: number, opts?: object) => void}} props
 * @returns {JSX.Element}
 */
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
    pageUrl({ rid, docId: sheet.doc_id, page: sheet.page, width: 1400 })
      .then(u => { url = u; if (live) setImg({ src: u }); })
      .catch(e => live && setImg({ error: e.message }));
    return () => { live = false; if (url) URL.revokeObjectURL(url); };
  }, [sheet?.doc_id, sheet?.page]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!sets.length) return <div className="cor-empty">{t("SHT-20")}</div>;
  const idx = sheet ? sheets.indexOf(sheet) : -1;
  const before = sheets.filter(s => s.to_m < m).slice(-1)[0];
  const after = sheets.find(s => s.from_m > m);
  const x = sheet && sheet.axis ? sheet.axis.a * m + sheet.axis.b : null;
  const go = s => onCursor(Math.max(s.from_m, Math.min(s.to_m, m < s.from_m ? s.from_m : s.to_m)), { replace: false });

  return (
    <div className="sv">
      <div className="sv-bar">
        <h3 className="cor-h3">
          {sheet ? t("SHT-01", { ch: chainage(m), set, no: sheet.sheet_no || "-", page: sheet.page }) : t("SHT-03", { set, ch: chainage(m) })}
        </h3>
        {sets.length > 1 ? <Segmented label={t("SHT-02")} size="sm" value={set} onChange={setSet} items={sets.map(k => ({ id: k, label: SET_IDS[k] ? t(SET_IDS[k]) : k }))} /> : null}
      </div>
      {sheet ? (
        <>
          <div className="sv-meta cor-meta">
            {t("SHT-21", { range: chainageRange(sheet.from_m, sheet.to_m) })} <RefLink refs={data.refs} id={sheet.ref} />
            {covering.length > 1 ? <> &middot; {t("SHT-22", { n: covering.length - 1 })}</> : null}
            {x == null ? <> &middot; {t("SHT-23")}</> : <> &middot; {t("SHT-23c")}</>}
          </div>
          <div className="sv-page">
            {img.loading ? <Skeleton h={480} /> : null}
            {img.error ? <div className="cor-empty">{img.error}</div> : null}
            {img.src ? (
              <div className="sv-img">
                <img src={img.src} alt={t(x != null ? "SHT-26l" : "SHT-26", { set, page: sheet.page, range: chainageRange(sheet.from_m, sheet.to_m), ch: chainage(m) })} />
                {x != null && x > 0 && x < 1 ? (
                  <div className="sv-line" style={{ left: `${x * 100}%` }}><span>{chainage(m)}</span></div>
                ) : null}
              </div>
            ) : null}
          </div>
          <div className="sv-nav">
            {idx > 0 ? <button type="button" className="btn btn-link" onClick={() => go(sheets[idx - 1])}>{t("SHT-24", { page: sheets[idx - 1].page })}</button> : <span />}
            <Link to={`/reviews/${rid}/documents/${sheet.doc_id}/p/${sheet.page}`}>{t("SHT-25")}</Link>
            {idx < sheets.length - 1 ? <button type="button" className="btn btn-link" onClick={() => go(sheets[idx + 1])}>{t("SHT-24n", { page: sheets[idx + 1].page })}</button> : <span />}
          </div>
        </>
      ) : (
        <p className="cor-meta">
          {t("SHT-03n")} {before ? <button type="button" className="btn btn-link" onClick={() => go(before)}>{t("SHT-03x", { page: before.page, range: chainageRange(before.from_m, before.to_m) })}</button> : t("SHT-03b")}
          {` ${t("REG-47")} `}
          {after ? <button type="button" className="btn btn-link" onClick={() => go(after)}>{t("SHT-03x", { page: after.page, range: chainageRange(after.from_m, after.to_m) })}</button> : t("SHT-03a")}.
        </p>
      )}
    </div>
  );
}
