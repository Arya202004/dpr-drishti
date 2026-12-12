/**
 * @module   features/library/useActiveRunId
 * @layer    ui
 * @stability stable
 *
 * Resolves which run a run-scoped page (Library, Report) should show when the URL has no run id: the run last
 * opened in this browser if it still exists, else the newest run. The URL is rewritten in place (no extra
 * history entry) so the header links and the back button stay consistent.
 *
 * @param {string|undefined} paramId Run id from the route.
 * @param {string} base Route prefix, e.g. "/library".
 * @returns {{runId:string|null, resolving:boolean, empty:boolean}}
 */
import { useEffect, useState } from "react";
import { api } from "../../app/api";

export default function useActiveRunId(paramId, base) {
  const [state, setState] = useState({ resolving: !paramId, empty: false });
  useEffect(() => {
    if (paramId) { setState({ resolving: false, empty: false }); return undefined; }
    let live = true;
    api.get("/api/runs").then(list => {
      if (!live) return;
      if (!Array.isArray(list) || !list.length) { setState({ resolving: false, empty: true }); return; }
      let remembered = null;
      try { remembered = localStorage.getItem("activeRun"); } catch { /* storage blocked */ }
      const id = list.some(r => r.id === remembered) ? remembered : list[0].id;
      window.location.replace(`#${base}/${id}`);
    }).catch(() => live && setState({ resolving: false, empty: true }));
    return () => { live = false; };
  }, [paramId, base]);
  return { runId: paramId || null, ...state };
}
