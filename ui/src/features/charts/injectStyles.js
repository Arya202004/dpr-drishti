/**
 * @module   features/charts/injectStyles
 * @layer    ui
 * @stability stable
 *
 * Feature styles are shipped as JS strings and injected once on first use. The bundler does not load CSS that
 * belongs to lazily imported chunks, and the heavy features must stay lazy; injecting keeps each feature
 * self-contained while still using only design tokens.
 */
import { useInsertionEffect } from "react";

const done = new Set();

/**
 * Inject a stylesheet once per id.
 * @param {string} id Unique style element id.
 * @param {string} css Stylesheet text (tokens only, no hard-coded colours).
 */
export function injectStyles(id, css) {
  if (done.has(id) || typeof document === "undefined") return;
  done.add(id);
  const el = document.createElement("style");
  el.setAttribute("data-feature", id);
  el.textContent = css;
  document.head.appendChild(el);
}

/** React hook form of {@link injectStyles}; runs before first paint of the component. */
export function useStyles(id, css) {
  useInsertionEffect(() => injectStyles(id, css), [id, css]);
}
