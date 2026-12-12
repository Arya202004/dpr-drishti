/**
 * @module   app/uploads
 * @layer    ui
 * @stability stable
 *
 * Single source of truth for what the file pickers accept. The server decides (see `allowed_types()` in
 * server/api/state.py) and publishes the lists in `GET /api/system/status` -> `limits.allowed_types` plus
 * `limits.max_upload_mb`; this module reads them once, shares them across every drop zone and pre-checks chosen files
 * with the same wording the server uses, so a wrong file is explained on the spot instead of being sent, rejected with
 * a 400 and logged as a console error. Until the status arrives (or if it cannot be reached) the built-in fallback is
 * used; it equals the server defaults.
 *
 * Exports: useUploadRules(slot), checkFiles(files, rules), FALLBACK_TYPES.
 */
import { useEffect, useState } from "react";
import { api } from "./api";

/** Server defaults, used only until `/api/system/status` answers. */
export const FALLBACK_TYPES = {
  dpr: ["pdf", "docx", "xlsx"],
  schedules: ["pdf", "docx", "xlsx", "xlsm", "csv"],
  support: ["pdf", "docx", "xlsx", "xlsm", "pptx", "kml", "kmz", "dxf", "csv"],
};
let shared = null;      // {types, maxMb}
let inflight = null;
const waiters = new Set();

/** Fetch the limits once for the whole page session. */
function load() {
  if (!inflight) {
    inflight = api.get("/api/system/status").then(d => {
      const lim = d && !d.error ? d.limits : null;
      if (lim && lim.allowed_types) { shared = { types: lim.allowed_types, maxMb: lim.max_upload_mb || 0 }; waiters.forEach(f => f()); }
    }).catch(() => { inflight = null; });
  }
  return inflight;
}

/**
 * Rules for one upload slot.
 * @param {"dpr"|"schedules"|"support"} slot Which kind of file the zone takes.
 * @returns {{types:string[], accept:string, label:string, maxMb:number}} `accept` is for `<input accept>`, `label`
 *   reads "PDF · DOCX · XLSX".
 */
export function useUploadRules(slot) {
  const [, tick] = useState(0);
  useEffect(() => { const f = () => tick(x => x + 1); waiters.add(f); load(); return () => waiters.delete(f); }, []);
  const types = (shared && shared.types[slot]) || FALLBACK_TYPES[slot] || [];
  return { types, accept: types.map(t => "." + t).join(","), label: types.map(t => t.toUpperCase()).join(" · "), maxMb: shared ? shared.maxMb : 0 };
}

/**
 * Split chosen files into those the server will accept and plain-language reasons for the rest.
 * @param {File[]} files Chosen or dropped files.
 * @param {{types:string[], maxMb:number}} rules From {@link useUploadRules}.
 * @returns {{ok:File[], errors:string[]}}
 */
export function checkFiles(files, rules) {
  const ok = [], errors = [];
  const list = rules.types.map(t => t.toUpperCase()).join(", ");
  for (const f of files) {
    const m = /\.([^.\\/]+)$/.exec(f.name || "");
    const ext = m ? m[1].toLowerCase() : "";
    if (!ext || !rules.types.includes(ext)) errors.push(`${f.name}: this file type (${ext ? "." + ext : "no extension"}) is not accepted here. Accepted: ${list}.`);
    else if (f.size === 0) errors.push(`${f.name} is empty. Please check the file and choose it again.`);
    else if (rules.maxMb && f.size > rules.maxMb * 1048576) errors.push(`${f.name} is larger than the ${rules.maxMb} MB limit. Split it or upload fewer files at once.`);
    else ok.push(f);
  }
  return { ok, errors };
}
