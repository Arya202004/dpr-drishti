/**
 * @module   features/review/useReviewData
 * @layer    ui
 * @stability stable
 *
 * Cached reads that complement the review bundle (one fetch per review version; screens that need the same data
 * share it; no duplicate requests). The version of a review is the number of entries in its record and the role
 * the bundle was built for: every decision, remark or movement appends an entry, and "Act as" changes the role, so
 * either means "fetch again". The store is also emptied when the session context changes (app/session, B3).
 *
 *   reviewVersion(review)                     -> "rid:entries:role"
 *   useDecisionPage(review, action?)          -> {data, error}   GET /api/v2/reviews/<rid>/decision[?action=]
 *   primeDecision(review, data)               -> stores the decision data that came with a sign-in
 *   useObservationDetail(review, oid)         -> {data, error}   GET /api/v2/reviews/<rid>/observations/<oid>
 *   prefetchObservation(review, oid)          -> warms the detail cache (J/K stepping ahead)
 *   useHistory(review, params)                -> {data, error, loading}  GET .../history?<params>
 */
import { useEffect, useSyncExternalStore } from "react";
import { api } from "../../app/api";
import { onContextChange } from "../../app/session";

const store = new Map(); // key -> {data, error, promise}
const subs = new Set();
const emit = () => subs.forEach(fn => fn());
const MAX = 120;
onContextChange(() => { store.clear(); emit(); });

/** Version key of a review bundle (changes with every record entry and with the role it was built for). */
export const reviewVersion = review => `${review.id}:${review.record_check.entries}:${review.lens ? review.lens.role : ""}`;

/** Fetch `path` once per `key` (concurrent callers share the promise); the result is published to every reader. */
function load(key, path) {
  const hit = store.get(key);
  if (hit) return hit.promise;
  // Each state change stores a new object so useSyncExternalStore sees a new snapshot.
  const promise = api.get(path).then(
    d => { if (store.has(key)) store.set(key, { data: d, error: null, promise }); emit(); return d; },
    e => { if (store.has(key)) store.set(key, { data: null, error: e, promise }); emit(); throw e; },
  );
  const entry = { data: null, error: null, promise };
  store.set(key, entry);
  while (store.size > MAX) store.delete(store.keys().next().value);
  entry.promise.catch(() => {});
  return entry.promise;
}

/** One cached entry as React state (`key` null: nothing to load). */
function useEntry(key, path) {
  useEffect(() => { if (key) load(key, path); }, [key, path]);
  const entry = useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), () => (key ? store.get(key) : undefined));
  return { data: entry?.data || null, error: entry?.error || null, loading: Boolean(key) && !entry?.data && !entry?.error };
}

/** Store Decision page data that arrived with a sign-in (POST /api/v2/enter) for `review`'s version. */
export function primeDecision(review, data) {
  store.set(`dec|${reviewVersion(review)}|`, { data, error: null, promise: Promise.resolve(data) });
  emit();
}

/** Decision page data for the caller's (or the given) action; null key when the review has no primary action. */
export function useDecisionPage(review, action) {
  const path = `/api/v2/reviews/${review.id}/decision${action ? `?action=${encodeURIComponent(action)}` : ""}`;
  return useEntry(`dec|${reviewVersion(review)}|${action || ""}`, path);
}

/** One observation with its history, index and total. */
export function useObservationDetail(review, oid) {
  const path = `/api/v2/reviews/${review.id}/observations/${encodeURIComponent(oid || "")}`;
  return useEntry(oid ? `obs|${reviewVersion(review)}|${oid}` : null, path);
}

/** Start fetching an observation's detail ahead of the officer (J/K). */
export function prefetchObservation(review, oid) {
  if (oid) load(`obs|${reviewVersion(review)}|${oid}`, `/api/v2/reviews/${review.id}/observations/${encodeURIComponent(oid)}`).catch(() => {});
}

/** History events with server-side filters (see README_V2 History contract). */
export function useHistory(review, params) {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null && v !== "" && v !== false)).toString();
  return useEntry(`his|${reviewVersion(review)}|${qs}`, `/api/v2/reviews/${review.id}/history${qs ? `?${qs}` : ""}`);
}
