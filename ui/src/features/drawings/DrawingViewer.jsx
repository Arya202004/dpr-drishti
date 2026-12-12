/**
 * @module   features/drawings/DrawingViewer
 * @layer    ui
 * @stability stable
 *
 * Drawing / document page viewer: sheet strip (lazy thumbnails), pan/zoom stage with observation pins at their
 * evidence location, title-block metadata and the list of observations for the page. Data: `/drawing-pins`
 * (where evidence sits), `/extraction` (drawing title blocks) and `POST /api/page` (page images).
 *
 * Props: {run: {id, docs, findings}, onOpenFinding?: (finding) => void}.
 * Side effects: GET drawing-pins and extraction; POST /api/page per visible thumbnail and the current page.
 */
import { useEffect, useMemo, useState } from "react";
import { Card, Icon } from "../../app/ui";
import { useApi } from "../../app/api";
import { SEVERITIES, findingById } from "../charts/severity";
import { injectStyles } from "../charts/injectStyles";
import { VizError, VizSkeleton, useVizStyles } from "../charts/shared";
import { DRAWING_CSS, DRAWING_CSS_ID } from "./drawingStyles";
import DrawingMeta from "./DrawingMeta";
import PageStage from "./PageStage";
import Thumb from "./Thumb";
import { takeFocus } from "../review/focus";

injectStyles(DRAWING_CSS_ID, DRAWING_CSS);

const worst = pins => SEVERITIES.findIndex(s => pins.some(p => p.severity === s));

export default function DrawingViewer({ run, onOpenFinding }) {
  useVizStyles();
  const pinsReq = useApi(run?.id ? `/api/runs/${run.id}/drawing-pins` : null);
  const extReq = useApi(run?.id ? `/api/runs/${run.id}/extraction` : null);
  const [docid, setDocid] = useState(null);
  const [page, setPage] = useState(1);
  const [hot, setHot] = useState(null);
  const [onlyPins, setOnlyPins] = useState(true);

  // documents that can be rendered: PDFs, with drawing sheets and documents holding observations first
  const docs = useMemo(() => {
    const byId = Object.fromEntries((pinsReq.data?.documents || []).map(d => [d.docid, d]));
    return (run?.docs || []).filter(d => d.kind === "pdf" && d.npages > 0)
      .map(d => ({ ...d, pinPages: Object.fromEntries((byId[d.id]?.pages || []).map(p => [p.page, p.pins])) }))
      .sort((a, b) => (b.category === "drawings") - (a.category === "drawings") || Object.keys(b.pinPages).length - Object.keys(a.pinPages).length);
  }, [run, pinsReq.data]);
  const doc = docs.find(d => d.id === docid) || docs[0];

  useEffect(() => {                                                // open the page with the most serious observation first
    if (!doc || docid === doc.id) return;
    const fx = takeFocus("drawing");                               // "Show in drawing" from the evidence drawer
    if (fx && docs.some(x => x.id === fx.docid)) { setDocid(fx.docid); setPage(Number(fx.page) || 1); return; }
    setDocid(doc.id);
    const first = Object.entries(doc.pinPages).sort((a, b) => worst(a[1]) - worst(b[1]) || a[0] - b[0])[0];
    setPage(first ? Number(first[0]) : 1);
  }, [doc]);                                                       // eslint-disable-line react-hooks/exhaustive-deps

  if (pinsReq.loading || !run) return <Card><VizSkeleton height={480} label="Loading drawings" /></Card>;
  if (!doc) {
    return <Card><div className="empty"><Icon name="file" size={36} className="empty-icon" /><h3>No pages to show</h3>
      <p>{pinsReq.error ? `Observation locations are unavailable (${String(pinsReq.error).slice(0, 80)}). ` : ""}Upload a PDF or drawing set to view its pages here.</p></div></Card>;
  }
  const pins = doc.pinPages[page] || [];
  const pinPageNos = Object.keys(doc.pinPages).map(Number).sort((a, b) => a - b);
  const pages = onlyPins && pinPageNos.length && doc.npages > 12 ? pinPageNos : Array.from({ length: Math.min(doc.npages, 600) }, (_, i) => i + 1);
  const extDoc = (extReq.data || []).find(e => e.id === doc.id);
  const sheet = (extDoc?.drawings || []).find(d => String(d.page) === String(page));
  const open = p => onOpenFinding && onOpenFinding(findingById(run, p.finding_id));
  const total = pinsReq.data?.totals;

  return (
    <Card>
      <div className="viz-head">
        <h3><Icon name="layers" /> Drawings and pages</h3>
        <span className="viz-sub tnum">{pinPageNos.length} of {doc.npages} pages carry observations</span>
      </div>
      <div className="dv-toolbar">
        {docs.length > 1 && (
          <label className="viz-sub">Document{" "}
            <select value={doc.id} onChange={e => { setDocid(e.target.value); const d = docs.find(x => x.id === e.target.value); setPage(Number(Object.keys(d.pinPages)[0]) || 1); }}>
              {docs.map(d => <option key={d.id} value={d.id}>{d.name.slice(0, 60)} ({d.npages} p.)</option>)}
            </select>
          </label>
        )}
        {doc.npages > 12 && pinPageNos.length > 0 && (
          <button type="button" className="viz-chip" aria-pressed={onlyPins} onClick={() => setOnlyPins(v => !v)}>Only pages with observations</button>
        )}
        <label className="viz-sub">Page{" "}
          <select value={page} onChange={e => setPage(Number(e.target.value))} aria-label="Go to page">
            {Array.from({ length: Math.min(doc.npages, 600) }, (_, i) => i + 1).map(n => <option key={n} value={n}>{n}{doc.pinPages[n] ? ` (${doc.pinPages[n].length})` : ""}</option>)}
          </select>
        </label>
      </div>
      {pinsReq.error && <VizError>Observation locations could not be loaded; pages are shown without pins.</VizError>}
      <div className="dv">
        <nav className="dv-strip" aria-label="Sheets">
          {pages.map(n => <Thumb key={`${doc.id}-${n}`} docid={doc.id} page={n} count={(doc.pinPages[n] || []).length} current={n === page} onSelect={() => setPage(n)} />)}
        </nav>
        <PageStage docid={doc.id} page={page} pins={pins} hot={hot} onHot={setHot} onOpen={open} />
        <DrawingMeta doc={doc} page={page} sheet={sheet} loading={extReq.loading} pins={pins} hot={hot} onHot={setHot} onOpen={open} />
      </div>
      {total && <p className="viz-note"><b>{total.with_bbox} of {total.pins}</b> evidence references have an exact position on the page and are outlined; the rest are shown as page-level markers. Pins are an aid: open the observation for the full evidence.</p>}
    </Card>
  );
}
