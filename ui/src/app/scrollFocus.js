/**
 * @module   app/scrollFocus
 * @layer    ui
 * @stability stable
 *
 * Keyboard access to scrollable regions (WCAG 2.1.1; axe "scrollable-region-focusable"). A table or pane that scrolls on a narrow
 * screen must be reachable with the keyboard, or a person who cannot use a pointer cannot read the part that is out of view.
 * `markScrollRegions` gives every such element a tab stop and a name (its caption or nearest heading); elements that do not scroll
 * are left alone, so the tab order only grows where it has to. `useScrollRegions` re-marks after each render burst and on resize.
 */
import { useEffect } from "react";

/** Elements that can scroll (the shared table wrappers, list panes, document panes, the line diagram). */
export const SCROLLABLE = ".rv-table, .ol__table, .table-wrap, .reg-wrap, .dv__paper, .sp__paper, .od__list, .od__main, .ld, .ov__cov ol, .cm-unplaced, .drawer-body, .cell-scroll";

const FOCUSABLE = "a[href], button, input, select, textarea, summary, [tabindex]:not([tabindex='-1'])";

/** The accessible name for a scrollable element: its caption, its own label, or the nearest heading above it. */
function nameFor(el) {
  const cap = el.querySelector(":scope > caption");
  if (cap && cap.textContent.trim()) return cap.textContent.trim();
  let n = el;
  for (let i = 0; n && i < 6; i++, n = n.parentElement) {
    let p = n.previousElementSibling;
    while (p) {
      const h = /^H[1-6]$/.test(p.tagName) ? p : p.querySelector("h1,h2,h3");
      if (h && h.textContent.trim()) return h.textContent.trim();
      p = p.previousElementSibling;
    }
  }
  return "Scrollable content";
}

/**
 * Add `tabindex="0"` and a name to every element of `root` that scrolls and has nothing focusable inside.
 * @param {ParentNode} root
 * @returns {number} how many elements were marked
 */
export function markScrollRegions(root = document) {
  let n = 0;
  root.querySelectorAll(SCROLLABLE).forEach(el => {
    if (el.hasAttribute("tabindex")) return;
    const scrolls = el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1;
    if (!scrolls || el.querySelector(FOCUSABLE)) return;
    el.setAttribute("tabindex", "0");
    if (!el.getAttribute("aria-label") && !el.getAttribute("aria-labelledby")) el.setAttribute("aria-label", nameFor(el));
    if (el.tagName !== "TABLE" && !el.getAttribute("role")) el.setAttribute("role", "region");
    n++;
  });
  return n;
}

/** Keep scrollable regions keyboard reachable as the page changes and resizes. */
export function useScrollRegions() {
  useEffect(() => {
    let timer = 0;
    const run = () => { clearTimeout(timer); timer = setTimeout(() => markScrollRegions(), 250); };
    const obs = new MutationObserver(run);
    obs.observe(document.body, { childList: true, subtree: true });
    window.addEventListener("resize", run);
    run();
    return () => { obs.disconnect(); window.removeEventListener("resize", run); clearTimeout(timer); };
  }, []);
}
