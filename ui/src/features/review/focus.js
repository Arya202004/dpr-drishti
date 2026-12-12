/**
 * @module   features/review/focus
 * @layer    ui
 * @stability stable
 *
 * One-shot hand-off between the evidence drawer and the Map / Drawings tabs ("Show on map", "Show in drawing").
 * The drawer stores what to focus, navigates to the tab, and the tab calls `takeFocus` once when it is ready.
 * Kept in sessionStorage so it survives the lazy-load of the target tab.
 */
const KEY = "drishti.focus";

/** Ask the next opened tab of `kind` ("map" | "drawing") to focus `payload` (e.g. {id} or {docid, page}). */
export function setFocus(kind, payload) {
  try { sessionStorage.setItem(KEY, JSON.stringify({ kind, ...payload })); } catch { /* storage blocked: tab just opens normally */ }
}

/** Read and clear a pending focus request of `kind`. @returns {object|null} */
export function takeFocus(kind) {
  try {
    const v = JSON.parse(sessionStorage.getItem(KEY) || "null");
    if (v && v.kind === kind) { sessionStorage.removeItem(KEY); return v; }
  } catch { /* ignore */ }
  return null;
}
