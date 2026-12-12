/**
 * @module   features/review/PageViewer
 * @layer    ui
 * @stability stable
 *
 * Shows the document page behind an evidence item with the extracted value highlighted (the server draws the
 * box). Source: POST /api/page {docid, page, boxes, width} -> PNG. Evidence that comes from the built-in
 * IRC/MoRTH baseline has no page, so its quoted clause is shown instead. A zoom toggle gives a
 * single-pointer way to read small print.
 *
 * Props: evidence (one evidence item or undefined).
 */
import { useEffect, useState } from "react";
import { api } from "../../app/api";
import { Button, Callout, Icon, Skeleton } from "../../app/ui";
import { pageLabel } from "./shared";

/** Fetch the page PNG as an object URL. @returns {{url:string|null, loading:boolean, error:string|null}} */
function usePageImage(e) {
  const [state, setState] = useState({ url: null, loading: false, error: null });
  useEffect(() => {
    if (!e || e.docid === "baseline" || !e.docid) { setState({ url: null, loading: false, error: null }); return undefined; }
    let live = true; let objectUrl = null;
    setState({ url: null, loading: true, error: null });
    const boxes = e.loc?.box ? [{ box: e.loc.box, role: e.role }] : [];
    api.post("/api/page", { docid: e.docid, page: e.page, boxes, width: 900 }).then(res => {
      if (!live) return;
      if (res.__blob) { objectUrl = URL.createObjectURL(res.__blob); setState({ url: objectUrl, loading: false, error: null }); }
      else setState({ url: null, loading: false, error: res.error || "The page image is not available." });
    }).catch(() => live && setState({ url: null, loading: false, error: "The page image could not be loaded." }));
    return () => { live = false; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [e?.docid, e?.page, e?.loc?.box?.join(","), e?.role]); // eslint-disable-line react-hooks/exhaustive-deps
  return state;
}

/** @param {{evidence?: object}} props */
export default function PageViewer({ evidence: e }) {
  const { url, loading, error } = usePageImage(e);
  const [zoom, setZoom] = useState(false);
  if (!e) return <div className="pv pv-empty"><Icon name="file" size={28} /><p className="muted">No page is linked to this observation.</p></div>;
  if (e.docid === "baseline") {
    return <div className="pv"><div className="card flat"><h3><Icon name="shield" /> IRC / MoRTH standards baseline</h3>
      <p className="muted small">This requirement comes from the built-in baseline, not from an uploaded document, so there is no page to show. The clause relied upon is quoted below.</p>
      <blockquote className="pv-quote">{e.quote}</blockquote></div></div>;
  }
  return <div className="pv">
    <div className="pv-bar row small">
      <span className="muted">{`${e.doc} · page ${pageLabel(e)}`}</span><span className="spacer" />
      {url && <Button variant="ghost" size="sm" icon="search" aria-pressed={zoom} onClick={() => setZoom(!zoom)}>{zoom ? "Fit to width" : "Zoom in"}</Button>}
    </div>
    <div className={`pv-frame ${zoom ? "zoom" : ""}`} tabIndex={0} role="region" aria-label="Document page image">
      {loading && <Skeleton h={520} />}
      {error && <Callout tone="warn">{error}</Callout>}
      {url && <img src={url} alt={`Page ${pageLabel(e)} of ${e.doc}, with the extracted value highlighted`} />}
    </div>
  </div>;
}
