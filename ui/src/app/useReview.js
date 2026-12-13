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
 * Two parts of one bundle (PERFORMANCE plan item 7): `"overview"` is GET .../reviews/<rid>?view=overview (the whole bundle
 * with `observations` reduced to what the Overview reads, `slim: true`, ~60 KB) and `"full"` is the complete bundle
 * (~420 KB). One entry per review holds whichever has been loaded; a full bundle serves both parts, a slim one only the
 * Overview, so a screen that needs the observations never receives the reduced list (`ready` says which it is).
 *
 *   const { review, error, loading, ready, reload } = useReview(rid, part = "full")
 *       `review` is whatever is cached (for the header); render the screen only when `ready`
 *   reloadReview(rid, part)         - refresh from anywhere (e.g. after a decision in a child component)
 *   primeReview(review)             - store a bundle the server already sent (POST /api/v2/enter)
 */
import { useEffect, useSyncExternalStore } from "react";
import { api } from "./api";
import { contextKey, onContextChange, useContextKey } from "./session";

const cache = new Map(); // "<context>|<rid>" -> {review, error, loading}
const subs = new Set();
const emit = () => subs.forEach(fn => fn());
onContextChange(() => { cache.clear(); emit(); });

const url = (rid, part) => `/api/v2/reviews/${rid}${part === "overview" ? "?view=overview" : ""}`;

/** Fetch the bundle again for the current session context (side effect: every reader re-renders). */
export async function reloadReview(rid, part = "full") {
  const key = `${contextKey()}|${rid}`;
  const cur = cache.get(key) || {};
  cache.set(key, { ...cur, loading: true });
  emit();
  try {
    const review = await api.get(url(rid, part));
    cache.set(key, { review, error: null, loading: false });
  } catch (e) {
    cache.set(key, { review: null, error: e, loading: false });
  }
  emit();
}

/** Store a bundle that arrived with a sign-in, for the current session context (the Overview projection or a full bundle). */
export function primeReview(review) {
  cache.set(`${contextKey()}|${review.id}`, { review, error: null, loading: false });
  emit();
}

/**
 * The review bundle of `rid` for the acting role.
 * @param {string} rid
 * @param {"overview"|"full"} [part] what the screen reads: "overview" accepts the reduced bundle
 * @returns {{review: object|null, error: Error|null, loading: boolean, ready: boolean, reload: () => Promise<void>}}
 */
export function useReview(rid, part = "full") {
  const key = `${useContextKey()}|${rid}`;
  const s = useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), () => cache.get(key), () => undefined);
  const enough = Boolean(s && s.review && (part === "overview" || !s.review.slim));
  const idle = !s || (!s.loading && !s.error);
  useEffect(() => { if (rid && (!s || (idle && !enough))) reloadReview(rid, part); }, [rid, key, part, enough]); // eslint-disable-line react-hooks/exhaustive-deps
  // a reload keeps the part that is cached: a full bundle is never replaced by the reduced one
  const reload = () => reloadReview(rid, s && s.review && !s.review.slim ? "full" : part);
  return { review: s?.review || null, error: s?.error || null, loading: !s || s.loading, ready: enough, reload };
}
