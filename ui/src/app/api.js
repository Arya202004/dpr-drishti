/**
 * @module   app/api
 * @layer    ui
 * @stability stable
 *
 * HTTP client for the Flask backend. Every request carries the signed-in officer's identity in the
 * `X-Officer` / `X-Officer-Name` headers (read from localStorage key `officer`). JSON in, JSON out;
 * non-2xx responses resolve to the parsed body (the server always answers `{error}`) with
 * `__status` attached, so callers can test `res.error`. Network failures reject.
 *
 * Exports: api.get/post/patch/del, pollJob, useApi, getOfficer, setOfficer, useOfficer.
 */
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";

/** @returns {{id:string,name:string,role:string,stage_id:string,stage_idx:number,stage_name:string,office:string,final:boolean}|null} */
export const getOfficer = () => { try { return JSON.parse(localStorage.getItem("officer") || "null"); } catch { return null; } };

const listeners = new Set();
/** Persist (or clear, with null) the signed-in officer and notify `useOfficer` subscribers. */
export function setOfficer(o) {
  try { o ? localStorage.setItem("officer", JSON.stringify(o)) : localStorage.removeItem("officer"); } catch { /* storage blocked */ }
  listeners.forEach(f => f());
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

/** Identity headers for the current officer. */
export const authHeaders = () => {
  const o = getOfficer();
  return o ? { "X-Officer": o.id, "X-Officer-Name": encodeURIComponent(o.name) } : {};
};

async function call(method, url, body, isForm) {
  const headers = { ...authHeaders() };
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  const res = await fetch(url, { method, headers, body: body === undefined ? undefined : isForm ? body : JSON.stringify(body) });
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("json") ? await res.json().catch(() => ({})) : { __blob: res.ok ? await res.blob() : null };
  if (data && typeof data === "object" && !res.ok) { data.__status = res.status; if (!data.error) data.error = `HTTP ${res.status}`; }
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
