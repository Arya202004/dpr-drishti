/**
 * @module   app/router
 * @layer    ui
 * @stability stable
 *
 * Tiny hash router. Routes: `/`, `/review/:runId/:tab?`, `/library/:runId?`, `/report/:runId?`,
 * `/approvals`, `/standards`, `/history`, `/about/:section?`. Hash-based so the Flask catch-all needs no changes.
 *
 * Exports: useRoute() -> {name, params, path}; navigate(path); matchRoute(path); ROUTES; hrefTo(path).
 */
import { useSyncExternalStore } from "react";

/** Route table: pattern -> route name. First match wins. `?` marks an optional segment. */
export const ROUTES = [
  ["/", "home"], ["/review/:runId/:tab?", "review"], ["/library/:runId?", "library"],
  ["/report/:runId?", "report"], ["/approvals", "approvals"], ["/standards", "standards"], ["/history", "history"], ["/about/:section?", "about"],
];

/** Match a path against the table. @returns {{name:string, params:Object<string,string>, path:string}} */
export function matchRoute(path) {
  const parts = path.split("?")[0].split("/").filter(Boolean).map(decodeURIComponent);
  for (const [pattern, name] of ROUTES) {
    const pp = pattern.split("/").filter(Boolean);
    const params = {};
    let ok = true;
    for (let i = 0; i < pp.length && ok; i++) {
      const seg = pp[i], optional = seg.endsWith("?"), key = seg.replace(/^:|\?$/g, "");
      if (seg.startsWith(":")) { if (parts[i] != null) params[key] = parts[i]; else if (!optional) ok = false; }
      else if (parts[i] !== seg) ok = false;
    }
    if (ok && parts.length <= pp.length) return { name, params, path };
  }
  return { name: "notfound", params: {}, path };
}

const current = () => (window.location.hash.replace(/^#/, "") || "/");
const subscribe = cb => { window.addEventListener("hashchange", cb); return () => window.removeEventListener("hashchange", cb); };
let last = { path: null, val: null };
const snapshot = () => { const p = current(); if (p !== last.path) last = { path: p, val: matchRoute(p) }; return last.val; };

/** Subscribe to the current route. */
export const useRoute = () => useSyncExternalStore(subscribe, snapshot, () => matchRoute("/"));
/** Go to `path` (e.g. `/review/abc123/evidence`). */
export const navigate = path => { window.location.hash = path; };
/** Href for an anchor element. */
export const hrefTo = path => "#" + path;
