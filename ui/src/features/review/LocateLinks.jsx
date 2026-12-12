/**
 * @module   features/review/LocateLinks
 * @layer    ui
 * @stability stable
 *
 * "Show on map" / "Show in drawing" buttons for the evidence drawer. Each appears only when it can work:
 * the observation has a pin on the alignment map, or its evidence sits on a page of a drawing document.
 * Clicking stores a one-shot focus request (see focus.js), closes the drawer and opens the tab.
 *
 * Props: finding, run, onGo(tabId) (navigates and closes the drawer).
 */
import { useApi } from "../../app/api";
import { Button } from "../../app/ui";
import { hasAlignmentFile, hasDrawings } from "./shared";
import { setFocus } from "./focus";

/** @param {{finding:object, run:object, onGo:(tab:string)=>void}} props */
export default function LocateLinks({ finding, run, onGo }) {
  const mapOk = hasAlignmentFile(run);
  const { data } = useApi(mapOk ? `/api/runs/${run.id}/alignment` : null);
  const onMap = mapOk && data?.available && (data.pins || []).some(p => p.id === finding.id);
  const drawDocs = new Set((run.docs || []).filter(d => d.category === "drawings").map(d => d.id));
  const ev = (finding.evidence || []).find(e => drawDocs.has(e.docid) && e.page);
  const inDrawing = hasDrawings(run) && !!ev;
  if (!onMap && !inDrawing) return null;
  return <div className="row locate no-print" role="group" aria-label="Locate this observation">
    {onMap && <Button size="sm" variant="secondary" icon="map" onClick={() => { setFocus("map", { id: finding.id }); onGo("map"); }}>Show on map</Button>}
    {inDrawing && <Button size="sm" variant="secondary" icon="file" onClick={() => { setFocus("drawing", { docid: ev.docid, page: ev.page }); onGo("drawings"); }}>Show in drawing</Button>}
  </div>;
}
