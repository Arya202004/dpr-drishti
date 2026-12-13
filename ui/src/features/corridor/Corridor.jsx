/**
 * @module   features/corridor/Corridor
 * @layer    ui
 * @stability stable
 *
 * Corridor tab (COPY_DECK B7, mockups 07 and 08): "Where along the road is this, and what else is near this point?"
 * Four views share one selection in the URL - ?view=line|map|3d|sheet&sel=<structure id>&ch=<design m> - so a
 * structure picked in any of them is the one shown in all of them (VIZ_SPEC 11):
 *
 *   line   Line Diagram, then the selected-structure card (with a 3D close-up); the map is one click away
 *   map    compact Line Diagram, then a larger map beside the card
 *   3d     the 3D view (Road3D chunk): headline, stage with callouts, close-up, cross-section, "Within" list
 *   sheet  compact Line Diagram, then the drawing sheet covering the chainage beside the card
 *
 * Contract: default export receives `{review, route, me, reload}` (ui/src/README_V2.md). Data: GET .../corridor
 * (useCorridor) and review.observations. The role lens comes from the server (data.lens); the screen never tests a
 * role name - it applies the lens's tracks and filters and offers "Show everything" (?all=1).
 * Heavy parts load only when used: the map chunk + vendored Leaflet only when the Map view opens (budget "Leaflet
 * only when the Map opens"), the 3D chunk with the 3D view or the close-up. Words: features/corridor/strings.js.
 * Keys (COR-05): L Line Diagram, M map, P 3D view, H sheet - only while focus is inside the corridor screen and not
 * in a field (WCAG 2.1.4: no page-wide single-key shortcut).
 */
import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { EmptyState, Segmented, Skeleton } from "../../app/components";
import { chainage, chainageShort, parseChainage } from "../../app/format";
import { t, useLang } from "../../app/i18n";
import { setQuery } from "../../app/router";
import LineDiagram from "./LineDiagram";
import StructureCard from "./StructureCard";
import { LensLine, RefLink } from "./parts";
import { bandAt, index, toDesign, toExisting } from "./model";
import { selectStructure, setCursor, useCorridor, useSelection } from "./useCorridor";

const CorridorMap = lazy(() => import("./CorridorMap"));
const Road3D = lazy(() => import("./Road3D"));
const CloseUp = lazy(() => import("./Road3D").then(m => ({ default: m.CloseUp })));
const SheetView = lazy(() => import("./SheetView"));

const VIEW_IDS = { line: "COR-05l", map: "COR-05m", "3d": "COR-05p", sheet: "COR-05s" };
const KEYS = { l: "line", m: "map", p: "3d", h: "sheet" };

/** Single-key view switch, for key events that bubble from inside the corridor screen (not from fields). */
function onViewKey(e) {
  if (e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable) return;
  const v = KEYS[(e.key || "").toLowerCase()];
  if (v) setQuery({ view: v });
}

/**
 * Corridor tab of a review.
 * @param {{review: object, route: object}} props  `review` the bundle (observations with `chainage`), `route` the URL
 * @returns {JSX.Element}
 */
export default function Corridor({ review, route }) {
  useLang();
  const rid = review.id;
  const { data, error, loading } = useCorridor(rid);
  const S = useSelection(route);
  const ix = useMemo(() => (data ? index(data, review.observations) : null), [data, review.observations]);

  const onSelect = useCallback(s => selectStructure(s), []);
  const onOpen = useCallback((view, m) => setQuery({ view, ch: m != null ? Math.round(m) : null }), []);

  if (error) return <EmptyState title={t("COR-22")}>{error.message}</EmptyState>;
  if (loading || !data) return <div aria-busy="true"><Skeleton h={36} w="50%" /><div style={{ height: 12 }} /><Skeleton h={420} /></div>;
  if (!data.extent) return <EmptyState title={t("COR-23")}>{t("COR-23b")}</EmptyState>;

  const selS = S.sel ? ix.byId.get(S.sel) : null;
  const centre = S.ch ?? selS?.m ?? null;
  const lens = data.lens;
  const lensOn = lens && lens.id !== "all" && !S.all;
  const centre3d = centre ?? Math.ceil(data.extent.from_m / 1000) * 1000 + 3000;
  const views = Object.entries(VIEW_IDS).map(([id, k]) => ({ id, label: t(k) }));

  return (
    <div className="cor" onKeyDown={onViewKey} aria-describedby="cor-keys">
      <p id="cor-keys" className="visually-hidden">{t("COR-33")}</p>
      <div className="cor-toolbar">
        <Segmented label={t("COR-05")} items={views} value={S.view} onChange={v => setQuery({ view: v })} />
        {S.view === "3d" ? <Toolbar3D S={S} centre={centre3d} extent={data.extent} /> : <GoTo S={S} data={data} />}
      </div>
      <LensLine lens={lens} on={lensOn} onToggle={() => setQuery({ all: lensOn ? "1" : null })} />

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
            <section className="cor-panel cor-main" aria-label={S.view === "sheet" ? t("COR-05s") : t("MAP-20")}>
              {S.view === "sheet" ? (
                <Suspense fallback={<Skeleton h={480} />}><SheetView data={data} ch={centre} rid={rid} onCursor={(m, o) => setCursor(m, o)} /></Suspense>
              ) : S.view === "map" ? (
                <>
                  <h2 className="cor-h2 cor-main__h">{t("MAP-20")}</h2>
                  <Suspense fallback={<Skeleton h={560} />}>
                    <CorridorMap data={data} ix={ix} observations={review.observations} rid={rid} sel={S.sel} ch={S.ch} lens={lens} all={S.all} height={560} onSelect={onSelect} />
                  </Suspense>
                </>
              ) : (
                <div className="cor-mapbtn">
                  <h2 className="cor-h2 cor-main__h">{t("MAP-20")}</h2>
                  <button type="button" className="btn btn-secondary" onClick={() => setQuery({ view: "map" })}>{t("COR-26")}</button>
                  <p className="cor-meta">{t("COR-26b")}</p>
                </div>
              )}
            </section>
            <aside className="cor-panel cor-side" aria-label={t("COR-24")}>
              {selS ? (
                <StructureCard s={selS} data={data} ix={ix} rid={rid} kicker={t("COR-24")} mapNote={S.view === "map"}
                  showOn={Object.keys(VIEW_IDS).filter(v => v !== S.view && (v !== "map" || selS.geo) && (selS.m != null || v === "line"))}
                  onShow={(v, s) => setQuery({ view: v, sel: s.id, ch: s.m })} onSelect={onSelect}>
                  {selS.m != null && S.view !== "sheet" ? (
                    <div className="cor-closeup">
                      <LazyWhenVisible fallback={<Skeleton h={200} />}>
                        <Suspense fallback={<Skeleton h={200} />}><CloseUp data={data} ix={ix} s={selS} height={200} /></Suspense>
                      </LazyWhenVisible>
                      <div className="cor-closeup__foot"><span className="cor-meta">{t("COR-27")}</span>
                        <button type="button" className="btn btn-link" onClick={() => setQuery({ view: "3d", sel: selS.id, ch: selS.m })}>{t("COR-28")}</button></div>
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
  const shown = S.ch == null ? "" : chainageShort(S.axis === "existing" ? toExisting(data.crosswalk.knots, S.ch) ?? S.ch : S.ch);
  const [text, setText] = useState(shown);
  const [msg, setMsg] = useState("");
  useEffect(() => setText(shown), [shown]);
  const submit = e => {
    e.preventDefault();
    const m = parseChainage(text);
    if (m == null) { setMsg(t("COR-20")); return; }
    const design = S.axis === "existing" ? toDesign(data.crosswalk.knots, m) : m;
    if (design == null || design < data.extent.from_m - 100 || design > data.extent.to_m + 100) {
      setMsg(t("COR-21", { a: chainage(data.extent.from_m), b: chainage(data.extent.to_m) }));
      return;
    }
    setMsg("");
    setQuery({ ch: Math.round(design), sel: null });
  };
  return (
    <div className="cor-goto">
      <form onSubmit={submit} className="cor-goto__form" role="search" aria-label={t("COR-03a")}>
        <label htmlFor="cor-goto" className="cor-goto__l">{t("COR-03")}</label>
        <input id="cor-goto" className="form-control cor-goto__in" value={text} onChange={e => setText(e.target.value)} placeholder={t("COR-04p")}
          aria-describedby="cor-goto-h" autoComplete="off" />
        <span id="cor-goto-h" className="visually-hidden">{t("COR-04", { axis: S.axis === "existing" ? t("COR-06e") : t("COR-06d") })}</span>
        {msg ? <span className="cor-goto__err" role="alert">{msg}</span> : null}
      </form>
      <Segmented label={t("COR-06")} value={S.axis} onChange={v => setQuery({ axis: v === "existing" ? "existing" : null })}
        items={[{ id: "design", label: t("COR-06d") }, { id: "existing", label: t("COR-06e"), title: t("COR-06t") }]} />
    </div>
  );
}

/** 3D toolbar: chainage stepper, window and viewpoint (mockup 08). */
function Toolbar3D({ S, centre, extent }) {
  const [text, setText] = useState(chainageShort(centre));
  useEffect(() => setText(chainageShort(centre)), [centre]);
  const go = m => setQuery({ ch: Math.round(Math.max(extent.from_m, Math.min(extent.to_m, m))) }, { replace: true });
  return (
    <div className="cor-goto">
      <span className="cor-goto__l" id="t3-ch">{t("COR-06")}</span>
      <button type="button" className="btn btn-secondary btn-sm" onClick={() => go(centre - 50)} aria-label={t("COR-29")}>&lsaquo; 50 m</button>
      <form onSubmit={e => { e.preventDefault(); const m = parseChainage(text); if (m != null) go(m); }} className="cor-goto__form">
        <input className="form-control cor-goto__in" aria-labelledby="t3-ch" value={text} onChange={e => setText(e.target.value)} autoComplete="off" />
      </form>
      <button type="button" className="btn btn-secondary btn-sm" onClick={() => go(centre + 50)} aria-label={t("COR-30")}>50 m &rsaquo;</button>
      <Segmented label={t("COR-31")} value={String(S.win)} onChange={v => setQuery({ w: v }, { replace: true })}
        items={[100, 250, 500].map(w => ({ id: String(w), label: `±${w} m` }))} />
      <Segmented label={t("COR-32")} value={S.vp} onChange={v => setQuery({ vp: v }, { replace: true })}
        items={[["oblique", "COR-32o"], ["driver", "COR-32d"], ["overhead", "COR-32h"], ["section", "COR-32s"]].map(([id, k]) => ({ id, label: t(k) }))} />
    </div>
  );
}

/** The side panel when nothing is selected: what is at the cursor. */
function CursorSummary({ data, m }) {
  const band = m != null ? bandAt(data.bands, m) : null;
  return (
    <div className="cor-card">
      <div className="cor-kicker">{t("COR-25")}</div>
      <p className="cor-meta">{t("COR-25b")}</p>
      {band ? <p>{t("COR-25c", { ch: chainage(m), tcs: band.tcs, description: band.description })} <RefLink refs={data.refs} id={band.ref} /></p> : null}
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
