/**
 * @module   features/drawings/pageImage
 * @layer    ui
 * @stability stable
 *
 * Fetches rendered document pages (`POST /api/page`) as object URLs with an in-memory cache and request
 * de-duplication, so scrolling the sheet strip and flipping pages never downloads the same render twice.
 */
import { api } from "../../app/api";

const cache = new Map();      // key -> Promise<string>
const MAX = 200;

// The server's PDF renderer is not safe under concurrent calls (one render at a time), so requests are queued
// here. The page being viewed (`urgent`) jumps ahead of thumbnails.
const queue = [];
let busy = false;
function pump() {
  if (busy || !queue.length) return;
  busy = true;
  const job = queue.shift();
  job.run().then(job.resolve, job.reject).finally(() => { busy = false; pump(); });
}
const enqueue = (run, urgent) => new Promise((resolve, reject) => {
  const job = { run, resolve, reject };
  urgent ? queue.unshift(job) : queue.push(job);
  pump();
});

/**
 * @param {string} docid Document id. @param {number} page 1-based page number. @param {number} width Render width in px. @param {boolean} [urgent] Jump the queue (the page being viewed).
 * @returns {Promise<string>} Object URL of the PNG. Rejects when the server cannot render the page.
 */
export function pageImage(docid, page, width, urgent = false) {
  const key = `${docid}:${page}:${width}`;
  if (cache.has(key)) return cache.get(key);
  const p = enqueue(() => api.post("/api/page", { docid, page, width }), urgent).then(r => {
    if (!r.__blob) throw new Error(r.error || "Page could not be rendered");
    return URL.createObjectURL(r.__blob);
  });
  p.catch(() => cache.delete(key));
  cache.set(key, p);
  if (cache.size > MAX) {                       // drop the oldest render and free its blob
    const [oldKey, old] = cache.entries().next().value;
    cache.delete(oldKey);
    old.then(u => URL.revokeObjectURL(u), () => {});
  }
  return p;
}
