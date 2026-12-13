/**
 * @module   app/api
 * @layer    ui
 * @stability stable
 *
 * The only place the interface talks to the server. Adds the bearer token, turns JSON errors into `ApiError`
 * (`{status, code, message, blockers}`), and ends the session on 401 so the sign-in screen shows (ERR-03).
 *
 *   api.get(path)            -> JSON
 *   api.post(path, body)     -> JSON
 *   api.put(path, body)      -> JSON
 *   api.del(path)            -> JSON
 *   api.blob(path, body)     -> Blob (POST; legacy page renders)
 *   api.getBlob(path)        -> Blob (GET; review page images)
 *   api.getFile(path)        -> {blob, name, type} (GET; print views and downloads, file name from Content-Disposition)
 *   api.upload(path, form, onProgress) -> JSON (multipart POST with upload progress 0..1)
 *
 * Token and visitor id live in localStorage (`drishti.token`, `drishti.visitor`). The visitor id makes the reviews
 * an evaluator or officer creates theirs alone (server/access.py). It is mirrored in the `drishti_visitor` cookie so
 * that the server's `GET /evaluate` finds the same copy again, and `GET /evaluate` hands a new session over in the URL
 * fragment (`#t=<token>&v=<visitor>`): `adoptHandoff` moves both into storage and clears the address bar before any
 * other module reads the token.
 */

const TOKEN = "drishti.token";
const VISITOR = "drishti.visitor";
const listeners = new Set();

export class ApiError extends Error {
  constructor(status, body) {
    super((body && body.error) || `Request failed (${status}).`);
    this.status = status;
    this.code = body && body.code;
    this.blockers = (body && body.blockers) || [];
  }
}

const VISITOR_COOKIE = "drishti_visitor";
const HEX = /^[0-9a-f]{16,64}$/;

/** Keep the visitor id in a cookie the server can read (same browser, one year, this site only). */
const mirrorVisitor = v => { document.cookie = `${VISITOR_COOKIE}=${v}; max-age=31536000; path=/; samesite=lax`; };

/**
 * Take a session handed over by `GET /evaluate` (`#t=<token>&v=<visitor>`) into storage and remove it from the URL.
 * Runs when this module loads, before the session reads the token.
 * @param {string} hash `location.hash`
 * @returns {boolean} true when a session was adopted
 */
export function adoptHandoff(hash) {
  const p = new URLSearchParams(hash.replace(/^#/, ""));
  const t = p.get("t"), v = p.get("v");
  if (!t) return false;
  localStorage.setItem(TOKEN, t);
  if (v && HEX.test(v)) { localStorage.setItem(VISITOR, v); mirrorVisitor(v); }
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
  return true;
}
adoptHandoff(window.location.hash);

export const getToken = () => localStorage.getItem(TOKEN) || "";
export function setToken(t) {
  if (t) localStorage.setItem(TOKEN, t);
  else localStorage.removeItem(TOKEN);
  listeners.forEach(fn => fn(t));
}
/** Subscribe to sign-in / sign-out (returns an unsubscribe function). */
export const onToken = fn => (listeners.add(fn), () => listeners.delete(fn));

/** Random visitor id, created once per browser. */
export function visitorId() {
  let v = localStorage.getItem(VISITOR);
  if (!v) {
    const a = new Uint8Array(16);
    crypto.getRandomValues(a);
    v = Array.from(a, b => b.toString(16).padStart(2, "0")).join("");
    localStorage.setItem(VISITOR, v);
  }
  if (!document.cookie.includes(`${VISITOR_COOKIE}=${v}`)) mirrorVisitor(v);
  return v;
}

async function request(method, path, body, asBlob = false) {
  const headers = { Accept: asBlob ? "image/webp,image/png,application/json" : "application/json" };
  const t = getToken();
  if (t) headers.Authorization = `Bearer ${t}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!r.ok) {
    let b = null;
    try { b = await r.json(); } catch { /* not JSON */ }
    if (r.status === 401 && t && b && ["token_invalid", "token_expired"].includes(b.code)) setToken("");
    throw new ApiError(r.status, b);
  }
  if (asBlob) return r.blob();
  return r.status === 204 ? null : r.json();
}

/** File name from a Content-Disposition header ("" when absent). */
const fileName = h => {
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(h || "");
  return m ? decodeURIComponent(m[1]) : "";
};

/** GET a file with the bearer token; returns its bytes, name and type. */
async function getFile(path) {
  const t = getToken();
  const r = await fetch(path, { headers: t ? { Authorization: `Bearer ${t}` } : {} });
  if (!r.ok) {
    let b = null;
    try { b = await r.json(); } catch { /* not JSON */ }
    throw new ApiError(r.status, b);
  }
  return { blob: await r.blob(), name: fileName(r.headers.get("Content-Disposition")), type: r.headers.get("Content-Type") || "" };
}

/** Multipart POST through XMLHttpRequest, because fetch cannot report upload progress. `onProgress(0..1)`. */
function upload(path, form, onProgress) {
  return new Promise((resolve, reject) => {
    const x = new XMLHttpRequest();
    x.open("POST", path);
    const t = getToken();
    if (t) x.setRequestHeader("Authorization", `Bearer ${t}`);
    x.setRequestHeader("Accept", "application/json");
    if (onProgress) x.upload.onprogress = e => e.lengthComputable && onProgress(e.loaded / e.total);
    x.onerror = () => reject(new ApiError(0, { error: "The connection was lost. Nothing was recorded." }));
    x.onload = () => {
      let b = null;
      try { b = JSON.parse(x.responseText); } catch { /* not JSON */ }
      if (x.status >= 200 && x.status < 300) resolve(b);
      else reject(new ApiError(x.status, b));
    };
    x.send(form);
  });
}

export const api = {
  get: p => request("GET", p),
  post: (p, b = {}) => request("POST", p, b),
  put: (p, b = {}) => request("PUT", p, b),
  del: p => request("DELETE", p),
  blob: (p, b = {}) => request("POST", p, b, true),
  getBlob: p => request("GET", p, undefined, true),
  getFile,
  upload,
};
