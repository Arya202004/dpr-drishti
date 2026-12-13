/**
 * @module   app/useJson
 * @layer    ui
 * @stability stable
 *
 * Read one JSON resource while a screen is mounted (Standards, Help, Administration). Re-reads when `path` changes;
 * `path` null reads nothing. The browser's HTTP cache (ETag, no-cache) revalidates repeat reads.
 *
 *   const [data, error] = useJson("/api/v2/standards?status=held")
 */
import { useEffect, useState } from "react";
import { api } from "./api";

/**
 * @param {(string|null)} path API path
 * @returns {[object|null, Error|null]} the parsed body (null until it arrives) and the error
 */
export function useJson(path) {
  const [state, setState] = useState({ path: null, data: null, error: null });
  useEffect(() => {
    if (!path) return undefined;
    let live = true;
    api.get(path).then(d => live && setState({ path, data: d, error: null })).catch(e => live && setState({ path, data: null, error: e }));
    return () => { live = false; };
  }, [path]);
  const fresh = state.path === path;
  return [fresh ? state.data : null, fresh ? state.error : null];
}
