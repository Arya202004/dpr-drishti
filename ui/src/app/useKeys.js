/**
 * @module   app/useKeys
 * @layer    ui
 * @stability stable
 *
 * Binds the keyboard map (app/keymap.js) to the window: "g then r/s/h", "?", "/" and Ctrl+K, J / K on the Reviews
 * desk, 1-6 for review tabs, Alt+Shift+L for the language. Single-character keys follow the user setting "Single-key
 * shortcuts" (NAV-10; default On; WCAG 2.1.4). Keys are ignored while a field, select or dialog has the focus.
 *
 *   const keys = useKeys(route)          mount once in the shell -> {legend, closeLegend}
 *   useSingleKeys() -> [on, setOn]       the user setting as React state (user menu)
 *   usePrintLang() -> [lang, set]       language of printed notes and records (NAV-11)
 *   onRowStep(fn)                        a list subscribes to J / K (app/components/Table, `stepRows`)
 */
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { getLang, setLang, translatedHere } from "./i18n";
import { isTypingTarget, resolveKey, scopeOf } from "./keymap";
import { TABS, navigate } from "./router";

const KEY = "drishti.singlekeys";
const subs = new Set();
const read = () => localStorage.getItem(KEY) !== "off";

/** The "Single-key shortcuts" setting: `[isOn, setOn]`. */
export function useSingleKeys() {
  const on = useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), read);
  const set = v => { localStorage.setItem(KEY, v ? "on" : "off"); subs.forEach(fn => fn()); };
  return [on, set];
}

const PRINT_KEY = "drishti.printlang";
const printSubs = new Set();
/** Language of printed notes and records ("en" | "hi"), chosen apart from the screen language (NAV-11). */
export const getPrintLang = () => (localStorage.getItem(PRINT_KEY) === "hi" ? "hi" : "en");
/** The print language setting: `[lang, setLang]`. */
export function usePrintLang() {
  const l = useSyncExternalStore(cb => (printSubs.add(cb), () => printSubs.delete(cb)), getPrintLang);
  return [l, v => { localStorage.setItem(PRINT_KEY, v === "hi" ? "hi" : "en"); printSubs.forEach(fn => fn()); }];
}

const rowListeners = new Set();
/** Ask the visible list to move its highlighted row (`1` next, `-1` previous). */
const moveRows = d => rowListeners.forEach(fn => fn(d));
/**
 * Subscribe a list to J / K; returns the unsubscribe function. Used by app/components/Table (`stepRows`).
 * @param {(delta: number) => void} fn called with 1 or -1
 * @returns {() => void}
 */
export const onRowStep = fn => (rowListeners.add(fn), () => rowListeners.delete(fn));

/**
 * Install the window key handler.
 * @param {object} route current route (app/router)
 * @returns {{legend: (string|null), closeLegend: Function}} `legend` is the scope whose legend is open, or null
 */
export function useKeys(route) {
  const [single] = useSingleKeys();
  const [legend, setLegend] = useState(null);
  const state = useRef({ pending: null, at: 0 });
  const scope = scopeOf(route);
  const routeRef = useRef(route);
  routeRef.current = route;

  useEffect(() => {
    const onKey = e => {
      if (e.defaultPrevented || e.isComposing) return;
      if (isTypingTarget(e.target) && !(e.ctrlKey && e.key.toLowerCase() === "k")) return;
      if (document.querySelector(".modal, .drawer") && e.key !== "?") return;
      const r = resolveKey(state.current, e, { single, scope, now: performance.now() });
      state.current = r.state;
      const a = r.action;
      if (!a) return;
      e.preventDefault();
      if (a === "legend") setLegend(l => (l ? null : scope));
      else if (a === "search") { const el = document.getElementById("nav-search"); if (el) { document.querySelector(".navbar-collapse")?.classList.add("is-open"); el.focus(); } }
      else if (a === "language") translatedHere() && setLang(getLang() === "en" ? "hi" : "en");
      else if (a.startsWith("go:")) navigate(a.slice(3));
      else if (a.startsWith("tab:")) { const rt = routeRef.current; if (rt.name === "review") navigate(`/reviews/${rt.params.rid}/${TABS[Number(a.slice(4)) - 1]}`); }
      else if (a === "next-row") moveRows(1);
      else if (a === "prev-row") moveRows(-1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [single, scope]);
  return { legend, closeLegend: useCallback(() => setLegend(null), []) };
}
