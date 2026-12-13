/**
 * @module   app/useReview
 * @layer    ui
 * @stability stable
 *
 * Shared loader of one review bundle (GET /api/v2/reviews/<rid>). All tabs of a review read the same object, so a
 * count is the same everywhere (NAVIGATION_IA principle 9). After any action, call `reload()`; the bundle is the
 * server's truth (counts, lens and permissions are computed there for the acting role, never in the browser).
 *
 * Entries are keyed by the session context (app/session `contextKey`) and the cache is emptied when it changes, so a
 * switch of "Act as" refetches the bundle with the new role's lens and permissions (B3).
 *
 *   const { review, error, loading, reload } = useReview(rid)
 *   reloadReview(rid)   - refresh from anywhere (e.g. after a decision in a child component)
 */
import { useEffect, useSyncExternalStore } from "react";
import { api } from "./api";
import { contextKey, onContextChange, useContextKey } from "./session";

const cache = new Map(); // "<context>|<rid>" -> {review, error, loading}
const subs = new Set();
const emit = () => subs.forEach(fn => fn());
onContextChange(() => { cache.clear(); emit(); });

/** Fetch the bundle again for the current session context (side effect: every reader re-renders). */
export async function reloadReview(rid) {
  const key = `${contextKey()}|${rid}`;
  const cur = cache.get(key) || {};
  cache.set(key, { ...cur, loading: true });
  emit();
  try {
    const review = await api.get(`/api/v2/reviews/${rid}`);
    cache.set(key, { review, error: null, loading: false });
  } catch (e) {
    cache.set(key, { review: null, error: e, loading: false });
  }
  emit();
}

/**
 * The review bundle of `rid` for the acting role.
 * @param {string} rid
 * @returns {{review: object|null, error: Error|null, loading: boolean, reload: () => Promise<void>}}
 */
export function useReview(rid) {
  const key = `${useContextKey()}|${rid}`;
  useEffect(() => { if (rid && !cache.has(key)) reloadReview(rid); }, [rid, key]);
  const s = useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), () => cache.get(key));
  return { review: s?.review || null, error: s?.error || null, loading: !s || s.loading, reload: () => reloadReview(rid) };
}
