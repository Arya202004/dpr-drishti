/**
 * @module   features/charts/vizStyles
 * @layer    ui
 * @stability stable
 *
 * Styles shared by every visual feature: panel header, stat tiles, toolbar buttons, filter chips, data tables,
 * notes. Tokens only. Feature-specific styles live beside each feature.
 */
export const VIZ_CSS_ID = "viz-shared";

export const VIZ_CSS = `
.viz-head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--s-2) var(--s-3); margin-bottom: var(--s-3); }
.viz-head h3 { margin: 0; display: flex; align-items: center; gap: var(--s-2); }
.viz-head .viz-sub { color: var(--muted); font-size: 13px; }
.viz-head .spacer { flex: 1; }
.viz-note { color: var(--muted); font-size: 12.5px; line-height: 1.5; margin-top: var(--s-2); }
.viz-note b { color: var(--text-2); }
.viz-stats { display: flex; flex-wrap: wrap; gap: var(--s-3); margin: var(--s-3) 0; }
.viz-stat { flex: 1 1 120px; min-width: 110px; padding: var(--s-3) var(--s-4); border: 1px solid var(--border); border-radius: var(--r-md); background: var(--surface-2); }
.viz-stat b { display: block; font-size: 26px; line-height: 1.1; font-variant-numeric: tabular-nums; font-family: var(--font-display); }
.viz-stat span { font-size: 12.5px; color: var(--text-2); }
.viz-stat small { display: block; font-size: 11.5px; color: var(--muted); margin-top: 2px; }
.viz-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 40px; min-width: 40px; padding: 0 var(--s-3);
  border: 1px solid var(--border-strong); border-radius: var(--r-md); background: var(--surface); color: var(--text); font: inherit; font-weight: 600;
  font-size: 13px; cursor: pointer; transition: background var(--d-fast) var(--ease), transform var(--d-fast) var(--ease); }
.viz-btn:hover { background: var(--surface-2); }
.viz-btn:active { transform: scale(.96); }
.viz-btn[aria-pressed="true"] { background: var(--primary); color: var(--on-primary); border-color: var(--primary); }
.viz-btn[disabled] { opacity: .5; cursor: not-allowed; }
.viz-btn.ghost { border-color: transparent; background: transparent; }
.viz-chip { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 var(--s-3); border-radius: var(--r-pill); border: 1px solid var(--border-strong);
  background: var(--surface); color: var(--text-2); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
.viz-chip[aria-pressed="true"] { background: var(--primary); color: var(--on-primary); border-color: var(--primary); }
.viz-chip b { font-variant-numeric: tabular-nums; opacity: .85; }
.viz-chip svg { flex: none; }
.viz-filters { display: flex; flex-wrap: wrap; gap: var(--s-2); align-items: center; margin-bottom: var(--s-3); }
.viz-filters .viz-label { font-size: 12.5px; color: var(--muted); font-weight: 600; margin-right: 2px; }
.viz-table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: var(--r-md); }
.viz-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.viz-table th { text-align: left; padding: var(--s-2) var(--s-3); background: var(--surface-2); color: var(--text-2); font-size: 12px; position: sticky; top: 0; white-space: nowrap; }
.viz-table td { padding: var(--s-2) var(--s-3); border-top: 1px solid var(--border); vertical-align: top; }
.viz-table td.num, .viz-table th.num { text-align: right; font-variant-numeric: tabular-nums; }
.viz-details { margin-top: var(--s-3); }
.viz-details > summary { cursor: pointer; font-size: 13px; font-weight: 600; color: var(--accent-text); min-height: 32px; display: inline-flex; align-items: center; }
.viz-skel { display: grid; gap: var(--s-3); }
.viz-sevtag { display: inline-flex; align-items: center; gap: 6px; font-weight: 700; font-size: 12.5px; }
.viz-sevtag svg { flex: none; }
@media (max-width: 480px) { .viz-stat { flex-basis: 45%; } .viz-stat b { font-size: 22px; } }
`;
