/**
 * @module   app/router
 * @layer    ui
 * @stability stable
 *
 * History-API router with real paths (NAVIGATION_IA 7.4): every view is a URL that reproduces it after a reload or
 * when pasted into an e-Office note. The Flask catch-all serves index.html for any non-API path.
 *
 * Routes (first match wins):
 *   /                                       -> redirect to /reviews
 *   /reviews?view=inbox|sent|closed|all     reviews       Reviews inbox (filters in the query)
 *   /reviews/new[?job=<submission>]         submission    Record receipt of a submission; check progress
 *   /reviews/:rid                           review        redirect to the role's default tab
 *   /reviews/:rid/:tab[/:item[/p/:page]]    review        tabs: overview observations documents corridor register history
 *   /reviews/:rid/decision                  review        tab = "decision" (Decision page)
 *   /standards  /help[/:topic]  /admin      static pages
 *
 * Back rules (NAVIGATION_IA 7.4): view changes (tab, filter, opened source, clicked selection) PUSH, so Back undoes
 * them; stepping (J/K), dragging a cursor or typing in a filter box REPLACES. Back never undoes a decision.
 *
 *   useRoute()                 -> {name, params, query, path}
 *   navigate(path, {replace})  -> push (default) or replace
 *   setQuery(patch, {replace}) -> merge query params (null removes); push by default
 *   href(path)                 -> the same path (anchors use real paths; clicks are intercepted by <Link>)
 */
import { useSyncExternalStore } from "react";

export const TABS = ["overview", "observations", "documents", "corridor", "register", "history"];

const ROUTES = [
  ["/reviews", "reviews"],
  ["/reviews/new", "submission"],
  ["/reviews/:rid", "review"],
  ["/reviews/:rid/:tab", "review"],
  ["/reviews/:rid/:tab/:item", "review"],
  ["/reviews/:rid/:tab/:item/p/:page", "review"],
  ["/standards", "standards"],
  ["/help", "help"],
  ["/help/:topic", "help"],
  ["/admin", "admin"],
  ["/", "home"],
];

/** Match a path (with optional query) to `{name, params, query, path}`. */
export function matchRoute(full) {
  const [path, qs = ""] = full.split("?");
  const parts = path.split("/").filter(Boolean).map(decodeURIComponent);
  const query = Object.fromEntries(new URLSearchParams(qs));
  for (const [pattern, name] of ROUTES) {
    const pp = pattern.split("/").filter(Boolean);
    if (pp.length !== parts.length) continue;
    const params = {};
    let ok = true;
    pp.forEach((seg, i) => {
      if (seg.startsWith(":")) params[seg.slice(1)] = parts[i];
      else if (seg !== parts[i]) ok = false;
    });
    if (ok) return { name, params, query, path: full };
  }
  return { name: "notfound", params: {}, query, path: full };
}

const current = () => window.location.pathname + window.location.search;
const subs = new Set();
const emit = () => subs.forEach(fn => fn());
window.addEventListener("popstate", emit);
let last = { key: null, val: null };
const snapshot = () => {
  const k = current();
  if (k !== last.key) last = { key: k, val: matchRoute(k) };
  return last.val;
};

export const useRoute = () => useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), snapshot, snapshot);

/** Go to `path`. `replace` for stepping and live filters, push for everything Back should undo. */
export function navigate(path, { replace = false } = {}) {
  if (path === current()) return;
  window.history[replace ? "replaceState" : "pushState"](null, "", path);
  window.dispatchEvent(new Event("drishti:route"));
  emit();
}

/** Merge query parameters into the current URL (`null` or "" removes a key). */
export function setQuery(patch, opts = {}) {
  const u = new URL(window.location.href);
  Object.entries(patch).forEach(([k, v]) => (v == null || v === "" ? u.searchParams.delete(k) : u.searchParams.set(k, v)));
  navigate(u.pathname + (u.search || ""), opts);
}

export const href = path => path;
