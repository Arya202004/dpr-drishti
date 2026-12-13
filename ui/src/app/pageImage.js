/**
 * @module   app/pageImage
 * @layer    ui
 * @stability stable
 *
 * Page images of review documents, fetched once and kept as Blobs (BUILD_PLAN_V2 budgets: "source page image cached
 * per (doc, page)"). Requests go to GET /api/v2/reviews/<rid>/pages/<doc>/<page>?w=&hl= (signed in only), which
 * answers with an ETag and an hour of private caching, so a reload is served by the browser cache and the server
 * keeps an LRU of renders. Widths are snapped to the server's buckets (600, 900, 1200, 1800), so screens asking for
 * 800 or 1000 px share one render (m2). Identical requests in flight share one promise (no duplicate fetches).
 *
 *   pageUrl({rid, docId, page, width, hl})      -> Promise<object URL>   (hl: ref ids to box; [] for a plain page)
 *   prefetchPage({...same})                     -> starts the fetch, ignores errors (stepping J/K ahead)
 *   pageKey({...same})                          -> the cache key (for React keys)
 *   paneWidth()                                 -> the width every source image of the review screens asks for
 *
 * One width per screen size (`paneWidth`: 1200 on desktop, 900 on a phone), so the crop, the pane, the document viewer and
 * the stepping prefetch all hit the same server render and the same browser entry. A prefetch waits until every page
 * image that is on screen has arrived, then runs when the browser is idle: it never competes with what the officer is
 * waiting for (PERFORMANCE plan item 1). Requests carry `Accept: image/webp`; the server answers with the smaller WebP.
 *
 * Data in: app/api (bearer token, ApiError). Data out: each `pageUrl` call creates its own object URL, which the
 * CALLER revokes when its image unmounts; the cache holds Blobs only, so evicting an entry never breaks an image on
 * screen (m3). Errors reject with ApiError so the caller can show ERR-06 and the quoted text.
 */
import { api } from "./api";
import { isNarrow } from "./useMedia";

const MAX = 48;
/** Widths the server renders (server/api/reviews.py PAGE_WIDTHS). */
export const PAGE_WIDTHS = [600, 900, 1200, 1800];
const cache = new Map(); // key -> Promise<Blob>; insertion order = recency
const shown = new Set(); // promises of images requested for the screen (not prefetches) that have not settled yet

/** The width of the source images of the review screens: 1200 px (the pane is zoomable to 3x) on desktop, 900 px on a phone. */
export const paneWidth = () => (isNarrow() ? 900 : 1200);
const idle = fn => (typeof requestIdleCallback === "function" ? requestIdleCallback(fn, { timeout: 4000 }) : setTimeout(fn, 200));

/** The server width bucket for a requested width (the next one up, at most 1800). */
export const widthBucket = w => PAGE_WIDTHS.find(b => b >= (Number(w) || 900)) || PAGE_WIDTHS[PAGE_WIDTHS.length - 1];

/** Cache key of one page image request. */
export function pageKey({ rid, docId, page, width = 900, hl = [] }) {
  return `${rid}|${docId}|${page}|${widthBucket(width)}|${hl.join(",")}`;
}

/** The Blob of one page image (cached; concurrent callers share the request). */
function pageBlob(req) {
  const full = { width: 900, hl: [], ...req };
  const key = pageKey(full);
  const hit = cache.get(key);
  if (hit) {
    cache.delete(key);
    cache.set(key, hit);
    return hit;
  }
  const qs = new URLSearchParams({ w: String(widthBucket(full.width)) });
  if (full.hl.length) qs.set("hl", full.hl.join(","));
  const p = api.getBlob(`/api/v2/reviews/${full.rid}/pages/${encodeURIComponent(full.docId)}/${full.page}?${qs}`);
  cache.set(key, p);
  while (cache.size > MAX) cache.delete(cache.keys().next().value);
  p.catch(() => cache.delete(key));
  return p;
}

/**
 * A new object URL of a rendered page; the caller revokes it (URL.revokeObjectURL) when the image unmounts.
 * @param {{rid: string, docId: string, page: number, width?: number, hl?: string[]}} req
 * @returns {Promise<string>}
 */
export const pageUrl = req => {
  const p = pageBlob(req);
  shown.add(p);
  const done = () => shown.delete(p);
  p.then(done, done);
  return p.then(b => URL.createObjectURL(b));
};

/**
 * Load a page that is likely to be shown next, after the images on screen have arrived and the browser is idle.
 * Failures are ignored here and surface when the page is shown.
 */
export function prefetchPage(req) {
  const key = pageKey({ width: 900, hl: [], ...req });
  if (cache.has(key)) return;
  Promise.allSettled([...shown]).then(() => idle(() => pageBlob(req).catch(() => {})));
}
