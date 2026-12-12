/**
 * @module   app/theme
 * @layer    ui
 * @stability stable
 *
 * Theme preference (light | dark | system). Stored in localStorage `theme`; applied as
 * <html data-theme>. "system" removes the attribute so tokens.css follows prefers-color-scheme.
 */
import { useSyncExternalStore } from "react";

const get = () => { try { return localStorage.getItem("theme") || "system"; } catch { return "system"; } };
const subs = new Set();
/** Apply a preference and persist it. @param {"light"|"dark"|"system"} v */
export function setTheme(v) {
  try { localStorage.setItem("theme", v); } catch { /* ignore */ }
  apply(v); subs.forEach(f => f());
}
function apply(v) { const r = document.documentElement; v === "system" ? r.removeAttribute("data-theme") : r.setAttribute("data-theme", v); }
apply(get());
/** @returns {["light"|"dark"|"system", typeof setTheme]} */
export const useTheme = () => [useSyncExternalStore(cb => { subs.add(cb); return () => subs.delete(cb); }, get, () => "system"), setTheme];
/** Whether dark is currently in effect (explicit or via the OS). */
export const isDark = () => { const v = get(); return v === "dark" || (v === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches); };
