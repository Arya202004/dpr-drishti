/**
 * @module   features/desk/useDesk
 * @layer    ui
 * @stability stable
 *
 * Loader of the role desk (GET /api/v2/me/desk) with a stale-while-revalidate cache. Entries are keyed by the session
 * context (who acts as which role) and the request, so a desk is shown at once when revisited and is read again in
 * the background; the server answers a repeat with 304 against its per-role ETag (the payload is derived once per
 * review version and role on the server). The cache is emptied when the acting role changes, so no desk ever shows
 * another role's lens.
 *
 *   const { desk, error } = useDesk(state, stamp)   state from readDesk(); `stamp` re-reads when it changes (route path)
 */
import { useEffect, useSyncExternalStore } from "react";
import { api } from "../../app/api";
import { contextKey, onContextChange, useContextKey } from "../../app/session";
import { deskCacheKey, deskRequest } from "./model";

const MAX_ENTRIES = 12;
const cache = new Map(); // key -> {desk, error}
const subs = new Set();
const emit = () => subs.forEach(fn => fn());
onContextChange(() => { cache.clear(); emit(); });

const inflight = new Map(); // key -> Promise: a read already on its way is joined, never repeated

/** Read one desk now and publish it to every reader (one request at a time per desk and role). */
function load(state) {
  const key = deskCacheKey(contextKey(), state);
  if (!inflight.has(key)) inflight.set(key, read(state, key).finally(() => inflight.delete(key)));
  return inflight.get(key);
}

async function read(state, key) {
  try {
    const desk = await api.get(deskRequest(state));
    cache.delete(key);
    cache.set(key, { desk, error: null });
    while (cache.size > MAX_ENTRIES) cache.delete(cache.keys().next().value);
  } catch (error) {
    cache.set(key, { desk: (cache.get(key) || {}).desk || null, error });
  }
  emit();
}

/**
 * The desk for `state` for the acting role.
 * @param {{view: string, tile: (string|null), stage: (string|null), nh: (string|null)}} state from readDesk()
 * @param {*} [stamp] any value; a change re-reads the desk in the background
 * @returns {{desk: (object|null), error: (Error|null)}}
 */
export function useDesk(state, stamp) {
  const key = deskCacheKey(useContextKey(), state);
  const entry = useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), () => cache.get(key));
  useEffect(() => { load(state); }, [key, stamp]); // eslint-disable-line react-hooks/exhaustive-deps
  return { desk: entry ? entry.desk : null, error: entry ? entry.error : null };
}
