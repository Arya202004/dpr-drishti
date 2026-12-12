/**
 * @module   features/drawings/drawingStyles
 * @layer    ui
 * @stability stable
 *
 * Styles for the drawing viewer: layout (strip | stage | panel), the pan/zoom stage, pins, d-pad, minimap.
 * Tokens only. Transitions are disabled under reduced motion.
 */
export const DRAWING_CSS_ID = "viz-drawings";

export const DRAWING_CSS = `
.dv { display: grid; grid-template-columns: 112px minmax(0, 1fr) 280px; gap: var(--s-3); align-items: start; }
@media (max-width: 1000px) { .dv { grid-template-columns: 96px minmax(0, 1fr); } .dv-panel { grid-column: 1 / -1; } }
@media (max-width: 640px) { .dv { grid-template-columns: minmax(0, 1fr); } .dv-strip { flex-direction: row !important; max-height: none !important; overflow-x: auto; overflow-y: hidden !important; } }
.dv-strip { display: flex; flex-direction: column; gap: var(--s-2); max-height: 640px; overflow-y: auto; padding: 2px; }
.dv-thumb { position: relative; flex: none; width: 92px; padding: 4px; border: 2px solid var(--border); border-radius: var(--r-md); background: var(--surface); cursor: pointer; color: var(--text-2); font: inherit; font-size: 11.5px; text-align: center; }
.dv-thumb:hover { border-color: var(--border-strong); }
.dv-thumb[aria-current="true"] { border-color: var(--accent-text); background: var(--accent-tint); color: var(--text); }
.dv-thumb img, .dv-thumb .ph { display: block; width: 100%; aspect-ratio: 0.72; object-fit: contain; background: var(--surface-2); border-radius: 3px; }
.dv-thumb .ph { animation: shimmer 1.4s linear infinite; background: linear-gradient(90deg, var(--surface-2) 25%, var(--surface-3) 50%, var(--surface-2) 75%); background-size: 200% 100%; }
.dv-thumb .cnt { position: absolute; top: -6px; right: -6px; min-width: 22px; height: 22px; border-radius: 11px; display: grid; place-items: center; background: var(--surface); border: 2px solid var(--sev-critical); color: var(--text); font-size: 11px; font-weight: 800; }
.dv-stage-wrap { position: relative; }
.dv-stage { position: relative; height: 620px; overflow: hidden; border: 1px solid var(--border-strong); border-radius: var(--r-lg); background: var(--surface-3); touch-action: none; cursor: grab; }
.dv-stage:active { cursor: grabbing; }
.dv-stage:focus-visible { outline: 3px solid var(--focus); outline-offset: -3px; }
@media (max-width: 640px) { .dv-stage { height: 460px; } }
.dv-world { position: absolute; left: 0; top: 0; transform-origin: 0 0; will-change: transform; }
.dv-world.smooth { transition: transform 200ms var(--ease); }
.dv-world img { display: block; width: 100%; height: 100%; user-select: none; -webkit-user-drag: none; background: #fff; box-shadow: var(--sh-3); }
.dv-pin { position: absolute; border: 2px solid var(--pc); background: color-mix(in srgb, var(--pc) 16%, transparent); border-radius: 3px; cursor: pointer; padding: 0; }
.dv-pin:hover, .dv-pin.hot, .dv-pin:focus-visible { background: color-mix(in srgb, var(--pc) 34%, transparent); outline: 3px solid var(--focus); outline-offset: 1px; }
.dv-pin .badge-pin { position: absolute; left: -2px; top: -2px; transform-origin: 0 100%; transform: translateY(-100%) scale(var(--inv, 1)); display: inline-flex; align-items: center; gap: 3px;
  background: var(--surface); color: var(--text); border: 2px solid var(--pc); border-radius: var(--r-sm); padding: 0 5px; font-size: 11px; font-weight: 800; white-space: nowrap; line-height: 18px; }
.dv-ctl { position: absolute; right: var(--s-3); top: var(--s-3); display: grid; gap: 6px; z-index: 5; }
.dv-ctl .viz-btn { width: 44px; min-height: 44px; padding: 0; font-size: 20px; box-shadow: var(--sh-2); }
.dv-dpad { position: absolute; right: var(--s-3); bottom: var(--s-3); display: grid; grid-template-columns: repeat(3, 38px); grid-template-rows: repeat(3, 38px); gap: 3px; z-index: 5; }
.dv-dpad .viz-btn { min-width: 38px; min-height: 38px; padding: 0; box-shadow: var(--sh-1); }
.dv-dpad .u { grid-column: 2; grid-row: 1; } .dv-dpad .l { grid-column: 1; grid-row: 2; } .dv-dpad .r { grid-column: 3; grid-row: 2; } .dv-dpad .d { grid-column: 2; grid-row: 3; }
.dv-chips { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: var(--s-2); }
.dv-chips .viz-label { font-size: 12px; color: var(--muted); font-weight: 600; }
.dv-chips button { display: inline-flex; align-items: center; gap: 6px; min-height: 32px; padding: 0 10px; border-radius: var(--r-pill); border: 1px solid var(--border-strong);
  background: var(--surface); color: var(--text); font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; box-shadow: var(--sh-1); max-width: 240px; }
.dv-chips button span.t { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dv-mini { position: absolute; left: var(--s-3); bottom: var(--s-3); width: 120px; border: 2px solid var(--border-strong); background: var(--surface); border-radius: var(--r-sm); overflow: hidden; z-index: 5; box-shadow: var(--sh-2); }
.dv-mini img { display: block; width: 100%; opacity: .85; }
.dv-mini i { position: absolute; border: 2px solid var(--focus); background: color-mix(in srgb, var(--focus) 18%, transparent); }
.dv-msg { position: absolute; inset: 0; display: grid; place-items: center; text-align: center; padding: var(--s-5); color: var(--text-2); z-index: 4; }
.dv-panel { display: grid; gap: var(--s-3); }
.dv-meta { display: grid; grid-template-columns: auto 1fr; gap: 4px var(--s-3); margin: 0; font-size: 13px; }
.dv-meta dt { color: var(--muted); } .dv-meta dd { margin: 0; font-weight: 600; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.dv-pinlist { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.dv-pinlist button { display: grid; gap: 2px; width: 100%; text-align: left; padding: var(--s-2) var(--s-3); border: 1px solid var(--border); border-radius: var(--r-md); background: var(--surface); color: var(--text); font: inherit; font-size: 12.5px; cursor: pointer; min-height: 44px; }
.dv-pinlist button:hover, .dv-pinlist button.hot { background: var(--surface-2); border-color: var(--border-strong); }
.dv-pinlist small { color: var(--muted); }
.dv-toolbar { display: flex; flex-wrap: wrap; gap: var(--s-3); align-items: center; margin-bottom: var(--s-3); }
.dv-toolbar select { min-height: 40px; padding: 0 var(--s-2); border: 1px solid var(--border-strong); border-radius: var(--r-md); background: var(--surface); color: var(--text); font: inherit; max-width: 100%; }
`;
