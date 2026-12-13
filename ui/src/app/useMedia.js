/**
 * @module   app/useMedia
 * @layer    ui
 * @stability stable
 *
 * The one place the narrow-screen breakpoint is read in script (768 px, the same as the CSS), so a component that exists
 * only on a phone is not mounted - and fetches nothing - on a desktop (PERFORMANCE plan item 1).
 *
 *   useNarrow()    -> true below 768 px (React state; the server snapshot is false so server-rendered markup is the desktop one)
 *   isNarrow()     -> the same, read once (for choosing a request width)
 */
import { useSyncExternalStore } from "react";

const query = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(max-width: 767px)") : null;
const subscribe = cb => { if (query) query.addEventListener("change", cb); return () => query && query.removeEventListener("change", cb); };

/** True below the tablet breakpoint. */
export const isNarrow = () => Boolean(query && query.matches);
/** True below the tablet breakpoint, as React state. */
export const useNarrow = () => useSyncExternalStore(subscribe, isNarrow, () => false);
