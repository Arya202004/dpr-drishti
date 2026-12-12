/**
 * @module   app/api
 * @layer    ui
 * @stability stable
 *
 * HTTP client for the Flask backend. After sign-in every request carries `Authorization: Bearer <token>`
 * (token in localStorage `token`, officer profile in `officer`). When the server issued no token (header-auth
 * development mode) the legacy `X-Officer` / `X-Officer-Name` headers are sent instead. JSON in, JSON out;
 * non-2xx responses resolve to the parsed body (the server always answers `{error}`) with `__status` attached
 * and `error` rewritten into plain language, so callers can test `res.error`. A 401 on a signed-in session
 * returns the user to the sign-in screen with a calm notice. Network failures reject.
 *
 * Many people sign in with the same role, so every browser also keeps a random visitor id (localStorage
 * `visitor`) that is sent at sign-in; the server ties the analyses you create to it, so they stay yours across
 * sign-ins and are never shown to other visitors.
 *
 * Exports: api.get/post/patch/del, pollJob, useApi, getOfficer, getToken, getVisitor, setOfficer, useOfficer,
 * takeSessionNotice, cloneRun, download.
 */
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { friendlyError } from "./errors";

/** @returns {{id:string,name:string,role:string,stage_id:string,stage_idx:number,stage_name:string,office:string,final:boolean}|null} */
export const getOfficer = () => { try { return JSON.parse(localStorage.getItem("officer") || "null"); } catch { return null; } };

/** @returns {string} the bearer token of the current session ("" when none, e.g. header-auth development mode). */
export const getToken = () => { try { return localStorage.getItem("token") || ""; } catch { return ""; } };

/** @returns {string} this browser's visitor id (32 hex characters, created on first use). */
export function getVisitor() {
  try {
    let v = localStorage.getItem("visitor");
    if (!/^[0-9a-f]{32}$/.test(v || "")) {
      v = [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, "0")).join("");
      localStorage.setItem("visitor", v);
    }
    return v;
  } catch { return ""; }
}

const listeners = new Set();
/**
 * Persist (or clear, with null) the signed-in officer and notify `useOfficer` subscribers.
 * @param {null | object | {officer:object, token?:string}} o The `/api/login` response, a bare officer, or null to sign out.
 */
export function setOfficer(o) {
  try {
    const officer = o && o.officer ? o.officer : o;
    officer ? localStorage.setItem("officer", JSON.stringify(officer)) : localStorage.removeItem("officer");
    o && o.token ? localStorage.setItem("token", o.token) : localStorage.removeItem("token");
  } catch { /* storage blocked */ }
  listeners.forEach(f => f());
}

/** Read and clear the one-time notice explaining why the user was returned to sign-in. @returns {string} */
export function takeSessionNotice() {
  try { const m = sessionStorage.getItem("session_notice") || ""; sessionStorage.removeItem("session_notice"); return m; } catch { return ""; }
}
const subscribe = cb => { listeners.add(cb); return () => listeners.delete(cb); };
let cached = { raw: null, val: null };
const snapshot = () => {
  const raw = localStorage.getItem("officer");
  if (raw !== cached.raw) cached = { raw, val: getOfficer() };
  return cached.val;
};

/**
 * Current officer plus approval level.
 * @returns {null | {id:string,name:string,role:string,stage_id:string,stage_name:string,office:string,
 *   level:number, isFinal:boolean}} `level` is 1..4 (1 = PIU scrutiny ... 4 = final authority).
 */
export function useOfficer() {
  const o = useSyncExternalStore(subscribe, snapshot, () => null);
  return o ? { ...o, level: (o.stage_idx ?? 0) + 1, isFinal: !!o.final } : null;
}

/** Identity headers: the bearer token when the server issued one, else the development identity headers. */
export const authHeaders = () => {
  const tok = getToken();
  if (tok) return { Authorization: `Bearer ${tok}` };
  const o = getOfficer();
  return o ? { "X-Officer": o.id, "X-Officer-Name": encodeURIComponent(o.name) } : {};
};

async function call(method, url, body, isForm) {
  const headers = { ...authHeaders() };
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  const res = await fetch(url, { method, headers, body: body === undefined ? undefined : isForm ? body : JSON.stringify(body) });
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("json") ? await res.json().catch(() => ({})) : { __blob: res.ok ? await res.blob() : null };
  if (data && typeof data === "object" && !res.ok) {
    data.__status = res.status; data.error = friendlyError(data.error, res.status, data);
    if (res.status === 401 && getOfficer() && !url.startsWith("/api/login")) {
      try { sessionStorage.setItem("session_notice", (data.code === "token_expired" ? "Your session expired. Please sign in again." : "Your session has ended. Please sign in again to continue.")); } catch { /* ignore */ }
      setOfficer(null);
    }
  }
  return data;
}

export const api = {
  /** GET a JSON resource. */
  get: url => call("GET", url),
  /** POST JSON (or FormData when `isForm`). */
  post: (url, body = {}, isForm = false) => call("POST", url, body, isForm),
  /** PATCH JSON. */
  patch: (url, body) => call("PATCH", url, body),
  /** DELETE a resource. */
  del: url => call("DELETE", url),
};

/**
 * Download a file from the API with the bearer token (a plain link cannot send it) and save it under the name the
 * server chose. Used for every export, so owner-only runs can still be downloaded by their owner.
 * @param {string} url API path, e.g. `/api/runs/<id>/export.xlsx`.
 * @returns {Promise<{ok?:boolean, error?:string}>}
 */
export async function download(url) {
  try {
    const res = await fetch(url, { headers: authHeaders() });
    if (!res.ok) { const d = await res.json().catch(() => ({})); return { error: friendlyError(d.error, res.status, d) }; }
    const blob = await res.blob();
    const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(res.headers.get("content-disposition") || "");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = m ? decodeURIComponent(m[1]) : url.split("?")[0].split("/").pop();
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    return { ok: true };
  } catch { return { error: "The download could not be completed. Check the connection and try again." }; }
}

/**
 * Make the signed-in user an owned, editable copy of a (read-only) analysis.
 * @param {string} runId Analysis to copy.
 * @returns {Promise<{ok?:boolean, run_id?:string, title?:string, error?:string}>}
 */
export const cloneRun = runId => api.post(`/api/runs/${runId}/clone`, {});

/**
 * Poll a background job until done.
 * @param {string} id Job id returned by a starting endpoint.
 * @param {(job:object)=>void} [onTick] Called with every status payload (`stage,pct,msg,log,done,error,result`).
 * @param {number} [every=600] Poll period in ms.
 * @returns {Promise<object>} The final job payload.
 */
export async function pollJob(id, onTick, every = 600) {
  for (;;) {
    const j = await api.get("/api/jobs/" + id);
    onTick && onTick(j);
    if (j.done || j.error) return j;
    await new Promise(r => setTimeout(r, every));
  }
}

/**
 * Fetch a URL on mount / when it changes.
 * @param {string|null} url Pass null to skip.
 * @returns {{data:any,error:string|null,loading:boolean,reload:()=>void}}
 */
export function useApi(url) {
  const [state, setState] = useState({ data: null, error: null, loading: !!url });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!url) { setState({ data: null, error: null, loading: false }); return undefined; }
    let live = true;
    setState(s => ({ ...s, loading: true }));
    api.get(url)
      .then(d => live && setState({ data: d, error: d && d.error ? d.error : null, loading: false }))
      .catch(e => live && setState({ data: null, error: String(e.message || e), loading: false }));
    return () => { live = false; };
  }, [url, tick]);
  const reload = useCallback(() => setTick(x => x + 1), []);
  return { ...state, reload };
}
