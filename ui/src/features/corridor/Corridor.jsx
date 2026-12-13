/**
 * @module   features/corridor/Corridor
 * @layer    ui
 * @stability stable
 *
 * Corridor tab (COPY_DECK B7, mockups 07 and 08): "Where along the road is this, and what else is near this point?"
 * Four views share one selection in the URL - ?view=line|map|3d|sheet&sel=<structure id>&ch=<design m> - so a
 * structure picked in any of them is the one shown in all of them (VIZ_SPEC 11):
 *
 *   line   Line Diagram, then the Corridor Map beside the selected-structure card (with a 3D close-up)
 *   map    compact Line Diagram, then a larger map beside the card
 *   3d     the 3D view (Road3D chunk): headline, stage with callouts, close-up, cross-section, "Within" list
 *   sheet  compact Line Diagram, then the drawing sheet covering the chainage beside the card
 *
 * Contract: default export receives `{review, route, me, reload}` (ui/src/README_V2.md). Data: GET .../corridor
 * (useCorridor) and review.observations. The role lens comes from the server (data.lens); the screen never tests a
 * role name - it applies the lens's tracks and filters and offers "Show everything" (?all=1).
 * Heavy parts load only when used: the map chunk + vendored Leaflet, the 3D chunk.
 * Keys (COR-05): L Line Diagram, M map, P 3D view, H sheet (when focus is not in a field).
 */
import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { EmptyState, Skeleton } from "../../app/components";
import { chainage, parseChainage } from "../../app/format";
import { setQuery } from "../../app/router";
import LineDiagram from "./LineDiagram";
import StructureCard from "./StructureCard";
import { RefLink, Segmented } from "./parts";
import { bandAt, index, toDesign, toExisting } from "./model";
import { selectStructure, setCursor, useCorridor, useSelection } from "./useCorridor";
import "./styles";

const CorridorMap = lazy(() => import("./CorridorMap"));
const Road3D = lazy(() => import("./Road3D"));
const CloseUp = lazy(() => import("./Road3D").then(m => ({ default: m.CloseUp })));
const SheetView = lazy(() => import("./SheetView"));

const VIEWS = [
  { id: "line", label: "Line Diagram" },
  { id: "map", label: "Map" },
  { id: "3d", label: "3D view" },
  { id: "sheet", label: "Sheet" },
];
const KEYS = { l: "line", m: "map", p: "3d", h: "sheet" };

export default function Corridor({ review, route }) {
  const rid = review.id;
  const { data, error, loading } = useCorridor(rid);
  const S = useSelection(route);
  const ix = useMemo(() => (data ? index(data, review.observations) : null), [data, review.observations]);

  const onSelect = useCallback(s => selectStructure(s), []);
  const onOpen = useCallback((view, m) => setQuery({ view, ch: m != null ? Math.round(m) : null }), []);

  useEffect(() => {
    const onKey = e => {
      if (e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable) return;
      const v = KEYS[(e.key || "").toLowerCase()];
      if (v) setQuery({ view: v });
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (error) return <EmptyState title="The corridor could not be loaded">{error.message}</EmptyState>;
  if (loading || !data) return <div aria-busy="true"><Skeleton h={36} w="50%" /><div style={{ height: 12 }} /><Skeleton h={420} /></div>;
  if (!data.extent) return <EmptyState title="Nothing to draw">This review has no structure with a chainage and no alignment file.</EmptyState>;

  const selS = S.sel ? ix.byId.get(S.sel) : null;
  const centre = S.ch ?? selS?.m ?? null;
  const lens = data.lens;
  const lensOn = lens && lens.id !== "all" && !S.all;
  const centre3d = centre ?? Math.ceil(data.extent.from_m / 1000) * 1000 + 3000;

  return (
    <div className="cor">
      <div className="cor-toolbar">
        <Segmented label="Corridor view" items={VIEWS} value={S.view} onChange={v => setQuery({ view: v })} />
        {S.view === "3d" ? <Toolbar3D S={S} centre={centre3d} extent={data.extent} /> : <GoTo S={S} data={data} />}
      </div>
      {lens && lens.id !== "all" ? (
        <div className="cor-lens" role="status">
          {lensOn ? <><strong>{lens.label}.</strong> {lens.note}</> : <>Showing everything.</>}
          <button type="button" className="btn btn-link" onClick={() => setQuery({ all: lensOn ? "1" : null })}>{lensOn ? "Show everything" : `Back to ${lens.label.toLowerCase()}`}</button>
        </div>
      ) : null}

      {S.view === "3d" ? (
        <Suspense fallback={<Skeleton h={520} />}>
          <Road3D data={data} ix={ix} observations={review.observations} rid={rid} sel={S.sel} centre={centre3d}
            half={S.win} vp={S.vp} onSelect={onSelect} onOpen={onOpen} />
        </Suspense>
      ) : (
        <>
          <LineDiagram key={S.view === "line" ? "full" : "compact"} data={data} ix={ix} observations={review.observations} rid={rid}
            sel={S.sel} ch={S.ch} axis={S.axis} lens={lens} all={S.all} compact={S.view !== "line"}
            onSelect={onSelect} onCursor={m => setCursor(m)} onOpen={onOpen} />
          <div className="cor-below">
            <section className="cor-panel cor-main" aria-label={S.view === "sheet" ? "Sheet" : "Corridor Map"}>
              {S.view === "sheet" ? (
                <Suspense fallback={<Skeleton h={480} />}><SheetView data={data} ch={centre} rid={rid} onCursor={(m, o) => setCursor(m, o)} /></Suspense>
              ) : (
                <>
                  <h2 className="cor-h2 cor-main__h">Map</h2>
                  <LazyWhenVisible fallback={<Skeleton h={S.view === "map" ? 560 : 400} />}>
                    <Suspense fallback={<Skeleton h={400} />}>
                      <CorridorMap data={data} ix={ix} rid={rid} sel={S.sel} ch={S.ch} lens={lens} all={S.all} height={S.view === "map" ? 560 : 400} onSelect={onSelect} />
                    </Suspense>
                  </LazyWhenVisible>
                </>
              )}
            </section>
            <aside className="cor-panel cor-side" aria-label="Selected structure">
              {selS ? (
                <StructureCard s={selS} data={data} ix={ix} rid={rid} kicker="Selected structure" mapNote={S.view === "map"}
                  showOn={VIEWS.map(v => v.id).filter(v => v !== S.view && (v !== "map" || selS.geo) && (selS.m != null || v === "line"))}
                  onShow={(v, s) => setQuery({ view: v, sel: s.id, ch: s.m })} onSelect={onSelect}>
                  {selS.m != null && S.view !== "sheet" ? (
                    <div className="cor-closeup">
                      <LazyWhenVisible fallback={<Skeleton h={200} />}>
                        <Suspense fallback={<Skeleton h={200} />}><CloseUp data={data} ix={ix} s={selS} height={200} /></Suspense>
                      </LazyWhenVisible>
                      <div className="cor-closeup__foot"><span className="cor-meta">3D, close-up</span>
                        <button type="button" className="btn btn-link" onClick={() => setQuery({ view: "3d", sel: selS.id, ch: selS.m })}>Open 3D view</button></div>
                    </div>
                  ) : null}
                </StructureCard>
              ) : <CursorSummary data={data} m={centre} />}
            </aside>
          </div>
        </>
      )}
    </div>
  );
}

/** Go to chainage (COR-03 / COR-04) and the design / existing switch (COR-06). */
function GoTo({ S, data }) {
  const shown = S.ch == null ? "" : chainage(S.axis === "existing" ? toExisting(data.crosswalk.knots, S.ch) ?? S.ch : S.ch).replace("Km ", "");
  const [text, setText] = useState(shown);
  const [msg, setMsg] = useState("");
  useEffect(() => setText(shown), [shown]);
  const submit = e => {
    e.preventDefault();
    const m = parseChainage(text);
    if (m == null) { setMsg("Enter a chainage such as 131+300, 131.3 or 131300."); return; }
    const design = S.axis === "existing" ? toDesign(data.crosswalk.knots, m) : m;
    if (design == null || design < data.extent.from_m - 100 || design > data.extent.to_m + 100) {
      setMsg(`Outside the project: ${chainage(data.extent.from_m)} to ${chainage(data.extent.to_m)} (design).`);
      return;
    }
    setMsg("");
    setQuery({ ch: Math.round(design), sel: null });
  };
  return (
    <div className="cor-goto">
      <form onSubmit={submit} className="cor-goto__form" role="search" aria-label="Go to chainage">
        <label htmlFor="cor-goto" className="cor-goto__l">Go to</label>
        <input id="cor-goto" className="form-control cor-goto__in" value={text} onChange={e => setText(e.target.value)} placeholder="e.g. 131+300"
          aria-describedby="cor-goto-h" autoComplete="off" />
        <span id="cor-goto-h" className="visually-hidden">{S.axis === "existing" ? "Existing" : "Design"} chainage, e.g. 131+300</span>
        {msg ? <span className="cor-goto__err" role="alert">{msg}</span> : null}
      </form>
      <Segmented label="Chainage" value={S.axis} onChange={v => setQuery({ axis: v === "existing" ? "existing" : null })}
        items={[{ id: "design", label: "Design" }, { id: "existing", label: "Existing", title: "Schedule A uses existing chainage; converted through the drawing boxes that give both" }]} />
    </div>
  );
}

/** 3D toolbar: chainage stepper, window and viewpoint (mockup 08). */
function Toolbar3D({ S, centre, extent }) {
  const [text, setText] = useState(chainage(centre).replace("Km ", ""));
  useEffect(() => setText(chainage(centre).replace("Km ", "")), [centre]);
  const go = m => setQuery({ ch: Math.round(Math.max(extent.from_m, Math.min(extent.to_m, m))) }, { replace: true });
  return (
    <div className="cor-goto">
      <span className="cor-goto__l" id="t3-ch">Chainage</span>
      <button type="button" className="btn btn-secondary btn-sm" onClick={() => go(centre - 50)} aria-label="Back 50 m">&lsaquo; 50 m</button>
      <form onSubmit={e => { e.preventDefault(); const m = parseChainage(text); if (m != null) go(m); }} className="cor-goto__form">
        <input className="form-control cor-goto__in" aria-labelledby="t3-ch" value={text} onChange={e => setText(e.target.value)} autoComplete="off" />
      </form>
      <button type="button" className="btn btn-secondary btn-sm" onClick={() => go(centre + 50)} aria-label="Forward 50 m">50 m &rsaquo;</button>
      <Segmented label="Window" value={String(S.win)} onChange={v => setQuery({ w: v }, { replace: true })}
        items={[100, 250, 500].map(w => ({ id: String(w), label: `±${w} m` }))} />
      <Segmented label="Viewpoint" value={S.vp} onChange={v => setQuery({ vp: v }, { replace: true })}
        items={[{ id: "oblique", label: "Oblique" }, { id: "driver", label: "Driver" }, { id: "overhead", label: "Overhead" }, { id: "section", label: "Section" }]} />
    </div>
  );
}

/** The side panel when nothing is selected: what is at the cursor. */
function CursorSummary({ data, m }) {
  const band = m != null ? bandAt(data.bands, m) : null;
  return (
    <div className="cor-card">
      <div className="cor-kicker">No structure selected</div>
      <p className="cor-meta">Select a structure on the Line Diagram or the map, or go to a chainage, to see what each document gives for it.</p>
      {band ? <p>At {chainage(m)}: {band.tcs}, {band.description}. <RefLink refs={data.refs} id={band.ref} /></p> : null}
    </div>
  );
}

/** Render children only once the placeholder scrolls near the viewport (keeps Leaflet and the 3D chunk off first paint). */
function LazyWhenVisible({ children, fallback }) {
  const ref = useRef(null);
  const [seen, setSeen] = useState(typeof IntersectionObserver === "undefined");
  useEffect(() => {
    if (seen || !ref.current) return undefined;
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) setSeen(true); }, { rootMargin: "200px" });
    io.observe(ref.current);
    return () => io.disconnect();
  }, [seen]);
  return seen ? children : <div ref={ref}>{fallback}</div>;
}
