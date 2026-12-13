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
 *
 * Token and visitor id live in localStorage (`drishti.token`, `drishti.visitor`). The visitor id makes the reviews
 * an evaluator or officer creates theirs alone (server/access.py).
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
  return v;
}

async function request(method, path, body, asBlob = false) {
  const headers = { Accept: asBlob ? "image/png,application/json" : "application/json" };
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

export const api = {
  get: p => request("GET", p),
  post: (p, b = {}) => request("POST", p, b),
  put: (p, b = {}) => request("PUT", p, b),
  del: p => request("DELETE", p),
  blob: (p, b = {}) => request("POST", p, b, true),
  getBlob: p => request("GET", p, undefined, true),
};
