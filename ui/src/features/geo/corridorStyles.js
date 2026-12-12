/**
 * @module   features/geo/corridorStyles
 * @layer    ui
 * @stability stable
 *
 * Styles specific to the 3D corridor controls and HUD (shared geo styles live in geoStyles.js). Tokens only.
 */
export const CORRIDOR_CSS_ID = "viz-corridor";

export const CORRIDOR_CSS = `
.c3-range { display: inline-flex; align-items: center; gap: var(--s-2); font-size: 13px; font-weight: 600; color: var(--text-2); }
.c3-range input[type=range] { width: 120px; accent-color: var(--accent-text); }
.c3-range select { min-height: 40px; padding: 0 var(--s-2); border: 1px solid var(--border-strong); border-radius: var(--r-md); background: var(--surface); color: var(--text); font: inherit; }
.c3-tour { display: flex; flex-wrap: wrap; gap: var(--s-3); align-items: center; margin-top: var(--s-3); }
.c3-scrub { flex: 1 1 240px; display: flex; align-items: center; gap: var(--s-2); font-size: 13px; font-weight: 600; color: var(--text-2); }
.c3-scrub input { flex: 1; min-height: 40px; accent-color: var(--accent-text); }
.c3-hud { position: absolute; right: var(--s-3); top: var(--s-3); z-index: 500; display: grid; gap: var(--s-2); justify-items: end; max-width: 55%; }
.c3-hud > div, .c3-near { background: color-mix(in srgb, var(--surface) 92%, transparent); border: 1px solid var(--border-strong); border-radius: var(--r-md); padding: var(--s-2) var(--s-3); box-shadow: var(--sh-2); }
.c3-hud small { display: block; font-size: 11px; color: var(--muted); }
.c3-hud b { font-size: 22px; font-family: var(--font-display); }
.c3-near { text-align: left; font: inherit; color: var(--text); cursor: pointer; font-size: 12.5px; }
.c3-near:hover { background: var(--surface-2); }
.c3-near > span { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.geo-hint.c3-help { top: auto; bottom: var(--s-3); max-width: 62%; line-height: 1.4; }
.geo-note.c3-tex { top: auto; bottom: var(--s-3); left: auto; right: var(--s-3); transform: none; font-size: 11.5px; max-width: 34%; padding: 4px var(--s-3); }
@media (max-width: 640px) { .geo-hint.c3-help { max-width: 92%; bottom: 40px; } .geo-note.c3-tex { display: none; } .c3-hud { max-width: 70%; } .c3-range input[type=range] { width: 90px; } }
`;
