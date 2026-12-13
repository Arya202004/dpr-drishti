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
 *   actAs(roleId)          evaluator only: switch the role acted as (EVB-02); a new signed token is issued
 *   signOut()
 *   refresh()              re-read /api/v2/me (after reset of the sample, for example)
 */
import { useEffect, useSyncExternalStore } from "react";
import { api, getToken, onToken, setToken, visitorId } from "./api";

let state = { me: null, loading: Boolean(getToken()), error: null };
const subs = new Set();
const set = patch => { state = { ...state, ...patch }; subs.forEach(fn => fn()); };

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

export async function actAs(role) {
  const r = await api.post("/api/v2/act-as", { role });
  setToken(r.token);
  await refresh();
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
  return useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), () => state);
}
