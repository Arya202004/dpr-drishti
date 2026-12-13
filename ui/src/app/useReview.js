/**
 * @module   app/useReview
 * @layer    ui
 * @stability stable
 *
 * Shared loader of one review bundle (GET /api/v2/reviews/<rid>). All tabs of a review read the same object, so a
 * count is the same everywhere (NAVIGATION_IA principle 9). After any action, call `reload()`; the bundle is the
 * server's truth (counts are computed there, never in the browser).
 *
 *   const { review, error, loading, reload } = useReview(rid)
 *   reloadReview(rid)   - refresh from anywhere (e.g. after a decision in a child component)
 */
import { useEffect, useSyncExternalStore } from "react";
import { api } from "./api";

const cache = new Map(); // rid -> {review, error, loading}
const subs = new Set();
const emit = () => subs.forEach(fn => fn());

export async function reloadReview(rid) {
  const cur = cache.get(rid) || {};
  cache.set(rid, { ...cur, loading: true });
  emit();
  try {
    cache.set(rid, { review: await api.get(`/api/v2/reviews/${rid}`), error: null, loading: false });
  } catch (e) {
    cache.set(rid, { review: null, error: e, loading: false });
  }
  emit();
}

export function useReview(rid) {
  useEffect(() => { if (rid && !cache.has(rid)) reloadReview(rid); }, [rid]);
  const s = useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), () => cache.get(rid));
  return { review: s?.review || null, error: s?.error || null, loading: !s || s.loading, reload: () => reloadReview(rid) };
}
