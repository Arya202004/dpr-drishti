/**
 * @module   app/session
 * @layer    ui
 * @stability stable
 *
 * Who is signed in. `useSession()` returns `{me, loading, error}` where `me` is GET /api/v2/me:
 * `{id, name, role:{id,title,level,level_label,level_short,actions,...}, level, evaluator, act_as, sample_id}`.
 *
 *   signIn(roleId, name)   demonstration sign-in (no password; COPY_DECK SGN-08)
 *   signInEvaluator()      evaluator mode; the server creates the evaluator's own copy of the sample (Q-17)
 *   adopt(token, me)       take over a sign-in that already carries `me` (app/enter)
 *   actAs(roleId)          evaluator only: switch the role acted as (EVB-02); a new signed token is issued
 *   signOut()
 *   refresh()              re-read /api/v2/me (after reset of the sample, for example)
 *
 * Session context (B3): `contextKey()` names who is acting as which role ("evaluator|hq-de|<sample id>", "anon").
 * Every data cache keys its entries on it and clears itself when it changes (`onContextChange`), so after "Act as"
 * or a new sign-in no screen keeps the previous role's lens, decision gate or permissions.
 *
 *   contextKey()                   current key
 *   useContextKey()                the key as React state (re-renders on change)
 *   onContextChange(fn)            subscribe; returns an unsubscribe function
 */
import { useEffect, useSyncExternalStore } from "react";
import { api, getToken, onToken, setToken, visitorId } from "./api";
import { navigate } from "./router";

let state = { me: null, loading: Boolean(getToken()), error: null };
const subs = new Set();
const ctxSubs = new Set();
const keyOf = me => (me ? `${me.id}|${me.role.id}|${me.sample_id || ""}` : "anon");
let ctx = "anon";
const set = patch => {
  if (Object.keys(patch).every(k => state[k] === patch[k])) return; // nothing changed: do not disturb a screen that is still hydrating
  state = { ...state, ...patch };
  const k = keyOf(state.me);
  if (k !== ctx) {
    ctx = k;
    ctxSubs.forEach(fn => fn(k));
  }
  subs.forEach(fn => fn());
};
const subscribe = cb => (subs.add(cb), () => subs.delete(cb));

/** Who is acting as which role now (cache key prefix of every data hook). */
export const contextKey = () => ctx;
/** Subscribe to changes of the session context; returns an unsubscribe function. */
export const onContextChange = fn => (ctxSubs.add(fn), () => ctxSubs.delete(fn));
/** The session context key as React state. */
export const useContextKey = () => useSyncExternalStore(subscribe, contextKey, contextKey);

export async function refresh() {
  if (!getToken()) return set({ me: null, loading: false });
  set({ loading: true });
  try {
    set({ me: await api.get("/api/v2/me"), loading: false, error: null });
  } catch (e) {
    set({ me: null, loading: false, error: e });
  }
}

export async function signIn(id, name) {
  const r = await api.post("/api/login", { id, name, visitor: visitorId() });
  setToken(r.token);
  await refresh();
  return r;
}

export const signInEvaluator = () => signIn("evaluator", "");

/**
 * Take over a sign-in whose `me` the server already sent (POST /api/v2/enter, app/enter): the token is stored and the
 * session is set without the GET /api/v2/me round trip. Data caches key on the new context, so prime them after this call.
 */
export function adopt(token, me) {
  setToken(token);
  set({ me, loading: false, error: null });
}

/**
 * Evaluator: act as another role. The server answers with that role's own copy of the sample (at the role's level);
 * when a review is open it is re-opened on that copy, on the same tab, so the screen shows the level being viewed.
 * @param {string} role role id
 * @returns {Promise<(string|null)>} id of the copy now viewed
 */
export async function actAs(role) {
  const r = await api.post("/api/v2/act-as", { role });
  setToken(r.token);
  await refresh();
  const m = /^\/reviews\/([0-9a-f]+)(\/.*)?$/.exec(location.pathname);
  if (r.sample_id && m && m[1] !== r.sample_id) navigate(`/reviews/${r.sample_id}${m[2] || ""}`, { replace: true });
  return r.sample_id || null;
}

export async function signOut() {
  try { await api.post("/api/logout"); } catch { /* the token may already be gone */ }
  setToken("");
  set({ me: null });
}

let started = false;
export function useSession() {
  useEffect(() => {
    if (!started) { started = true; refresh(); onToken(t => { if (!t) set({ me: null, loading: false }); }); }
  }, []);
  return useSyncExternalStore(subscribe, () => state, () => state);
}
