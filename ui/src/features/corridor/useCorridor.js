/**
 * @module   features/corridor/useCorridor
 * @layer    ui
 * @stability stable
 *
 * Data and shared selection of the Corridor and Register screens.
 *
 *   const { data, error, loading } = useCorridor(rid)
 *       GET /api/v2/reviews/<rid>/corridor once per review (cached for the session; both screens share it).
 *   const sel = useSelection(route)
 *       -> {view, sel, ch, axis, win, vp, all}   from the URL (?view=line|map|3d|sheet&sel=<id>&ch=<m>&axis=existing
 *          &w=<half window m>&vp=oblique|driver|overhead|section&all=1). One selection drives every view (VIZ_SPEC 11).
 *   selectStructure(s, extra)   push ?sel=&ch= (clicking pushes; Back undoes it, NAVIGATION_IA 7.4)
 *   setCursor(m, {replace})     set ?ch= (dragging and stepping replace)
 *   corridorHref(rid, query)    a Corridor URL, for links from the Register and the cards
 */
import { useEffect, useSyncExternalStore } from "react";
import { api } from "../../app/api";
import { setQuery } from "../../app/router";

const cache = new Map(); // rid -> {data, error, loading}
const subs = new Set();
const emit = () => subs.forEach(fn => fn());

async function load(rid) {
  cache.set(rid, { loading: true });
  emit();
  try {
    cache.set(rid, { data: await api.get(`/api/v2/reviews/${rid}/corridor`), loading: false });
  } catch (error) {
    cache.set(rid, { error, loading: false });
  }
  emit();
}

/** Corridor payload of a review (see server/corridor/__init__.py `payload`). */
export function useCorridor(rid) {
  useEffect(() => { if (rid && !cache.has(rid)) load(rid); }, [rid]);
  const s = useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), () => cache.get(rid));
  return { data: s?.data || null, error: s?.error || null, loading: !s || s.loading };
}

const VIEWS = ["line", "map", "3d", "sheet"];
const VPS = ["oblique", "driver", "overhead", "section"];

/** The shared selection, read from the URL. */
export function useSelection(route) {
  const q = route.query || {};
  const ch = q.ch != null && q.ch !== "" && !Number.isNaN(Number(q.ch)) ? Number(q.ch) : null;
  return {
    view: VIEWS.includes(q.view) ? q.view : "line",
    sel: q.sel || null,
    ch,
    axis: q.axis === "existing" ? "existing" : "design",
    win: [100, 250, 500].includes(Number(q.w)) ? Number(q.w) : 250,
    vp: VPS.includes(q.vp) ? q.vp : "oblique",
    all: q.all === "1",
  };
}

/** Select a structure (push): every view follows. */
export function selectStructure(s, extra = {}) {
  setQuery({ sel: s ? s.id : null, ch: s && s.m != null ? s.m : null, ...extra });
}

/** Move the cursor without changing the selection. */
export function setCursor(m, { replace = true } = {}) {
  setQuery({ ch: Math.round(m) }, { replace });
}

/** Corridor URL with a query (`{view, sel, ch}`). */
export function corridorHref(rid, query = {}) {
  const qs = new URLSearchParams(Object.entries(query).filter(([, v]) => v != null && v !== "")).toString();
  return `/reviews/${rid}/corridor${qs ? `?${qs}` : ""}`;
}
