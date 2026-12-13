/**
 * @module   app/pageImage
 * @layer    ui
 * @stability stable
 *
 * Page images of review documents, fetched once and kept as object URLs (BUILD_PLAN_V2 budgets: "source page image
 * cached per (doc, page)"). Requests go to GET /api/v2/reviews/<rid>/pages/<doc>/<page>?w=&hl= which answers with an
 * ETag and a day of private caching, so a reload is served by the browser cache and the server keeps an LRU of
 * renders. Identical requests in flight share one promise (no duplicate fetches).
 *
 *   pageUrl({rid, docId, page, width, hl})      -> Promise<object URL>   (hl: ref ids to box; [] for a plain page)
 *   prefetchPage({...same})                     -> starts the fetch, ignores errors (stepping J/K ahead)
 *   pageKey({...same})                          -> the cache key (for React keys)
 *
 * Data in: bearer token from app/api. Data out: object URLs owned by this cache (revoked when evicted; callers never
 * revoke them). Errors reject with ApiError so the caller can show ERR-06 and the quoted text.
 */
import { ApiError, getToken } from "./api";

const MAX = 48;
const cache = new Map(); // key -> Promise<url>; insertion order = recency

/** Cache key of one page image request. */
export function pageKey({ rid, docId, page, width = 900, hl = [] }) {
  return `${rid}|${docId}|${page}|${width}|${hl.join(",")}`;
}

function remember(key, promise) {
  cache.set(key, promise);
  while (cache.size > MAX) {
    const [oldKey, old] = cache.entries().next().value;
    cache.delete(oldKey);
    old.then(url => URL.revokeObjectURL(url), () => {});
  }
}

async function fetchPage({ rid, docId, page, width, hl }) {
  const qs = new URLSearchParams({ w: String(width) });
  if (hl.length) qs.set("hl", hl.join(","));
  const headers = { Accept: "image/png" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const r = await fetch(`/api/v2/reviews/${rid}/pages/${encodeURIComponent(docId)}/${page}?${qs}`, { headers });
  if (!r.ok) {
    let body = null;
    try { body = await r.json(); } catch { /* not JSON */ }
    throw new ApiError(r.status, body);
  }
  return URL.createObjectURL(await r.blob());
}

/**
 * Object URL of a rendered page (cached; concurrent callers share the request).
 * @param {{rid: string, docId: string, page: number, width?: number, hl?: string[]}} req
 * @returns {Promise<string>}
 */
export function pageUrl(req) {
  const full = { width: 900, hl: [], ...req };
  const key = pageKey(full);
  const hit = cache.get(key);
  if (hit) {
    cache.delete(key);
    cache.set(key, hit);
    return hit;
  }
  const p = fetchPage(full);
  remember(key, p);
  p.catch(() => cache.delete(key));
  return p;
}

/** Start loading a page that is likely to be shown next; failures are ignored here and surface when it is shown. */
export function prefetchPage(req) {
  pageUrl(req).catch(() => {});
}
