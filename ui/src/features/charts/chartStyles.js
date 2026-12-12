/**
 * @module   features/charts/chartStyles
 * @layer    ui
 * @stability stable
 *
 * Styles for the SVG charts. Entrance animation uses only stroke-dash and transform (compositor friendly) and is
 * switched off by `prefers-reduced-motion` and by the `static` class set from `usePrefersReducedMotion()`.
 */
export const CHART_CSS_ID = "viz-charts";

export const CHART_CSS = `
.chart-grid { display: grid; gap: var(--s-4); grid-template-columns: repeat(2, minmax(0, 1fr)); }
.chart-grid .wide { grid-column: 1 / -1; }
@media (max-width: 820px) { .chart-grid { grid-template-columns: minmax(0, 1fr); } }
.chart-card { padding: var(--s-4); }
.chart-card h3 { font-size: 16px; margin: 0 0 2px; }
.chart-card .chart-sub { color: var(--muted); font-size: 12.5px; margin-bottom: var(--s-3); }
.chart-svg { display: block; width: 100%; height: auto; overflow: visible; }
.chart-svg text { font-family: var(--font-ui); fill: var(--text); }
.chart-svg .t-muted { fill: var(--muted); }
.chart-svg .t-2 { fill: var(--text-2); }
.chart-svg .tnum { font-variant-numeric: tabular-nums; }
.chart-svg .axis { stroke: var(--border-strong); stroke-width: 1; }
.chart-svg.narrow { max-width: 420px; }
.chart-svg.cat { max-width: 540px; }
.chart-svg.funnel { max-width: 560px; margin: 0 auto; }
.strip-scroll { overflow-x: auto; }
.strip-scroll .chart-svg { min-width: 640px; max-width: 920px; }
.chart-svg .grid-line { stroke: var(--border); stroke-width: 1; }
.chart-svg .seg-arc { fill: none; stroke-linecap: butt; transition: stroke-dasharray 700ms var(--ease); }
.chart-svg .grow-x { transform-box: fill-box; transform-origin: left center; transform: scaleX(0); transition: transform 600ms var(--ease); }
.chart-svg .grow-y { transform-box: fill-box; transform-origin: center bottom; transform: scaleY(0); transition: transform 500ms var(--ease); }
.chart-svg.on .grow-x, .chart-svg.on .grow-y { transform: none; }
.chart-svg.static .seg-arc, .chart-svg.static .grow-x, .chart-svg.static .grow-y { transition: none; }
.chart-svg .fade { opacity: 0; transition: opacity 400ms var(--ease) 350ms; }
.chart-svg.on .fade, .chart-svg.static .fade { opacity: 1; }
.chart-svg.static .fade { transition: none; }
.chart-svg .hit { cursor: pointer; }
.chart-svg .hit:focus-visible { outline: none; }
.chart-svg .hit:focus-visible .focus-ring, .chart-svg .hit:hover .focus-ring { stroke: var(--focus); stroke-width: 2.5; fill: none; }
.chart-svg .focus-ring { stroke: transparent; fill: none; }
.strip-pick { display: flex; flex-wrap: wrap; gap: var(--s-2); margin-top: var(--s-3); }
.strip-pick button { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 var(--s-3); border-radius: var(--r-pill);
  border: 1px solid var(--border-strong); background: var(--surface); color: var(--text); font: inherit; font-size: 13px; cursor: pointer; max-width: 100%; }
.strip-pick button:hover { background: var(--surface-2); }
.strip-pick button span.t { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 260px; }
.funnel-levels { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; margin-bottom: var(--s-4); }
@media (max-width: 480px) { .funnel-levels { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.funnel-level { border: 1px solid var(--border); border-radius: var(--r-md); padding: var(--s-2) var(--s-3); background: var(--surface-2); min-height: 62px; }
.funnel-level small { display: block; color: var(--muted); font-size: 11.5px; }
.funnel-level b { font-size: 13px; display: block; }
.funnel-level.current { border-color: var(--accent-text); background: var(--accent-tint); }
.funnel-level.done { border-color: var(--ok-text); background: var(--ok-tint); }
.funnel-level .st { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 700; margin-top: 2px; }
.funnel-level.done .st { color: var(--ok-text); } .funnel-level.current .st { color: var(--accent-text); } .funnel-level.pending .st { color: var(--muted); }

@media print {
  .chart-svg .grow-x, .chart-svg .grow-y { transform: none !important; transition: none !important; }
  .chart-svg .fade { opacity: 1 !important; transition: none !important; }
  .chart-svg .seg-arc { transition: none !important; }
}
`;
