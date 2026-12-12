/**
 * @module   features/review/tabs
 * @layer    ui
 * @stability stable
 *
 * Tab model of the Review page: ids, labels, icons, which tabs a run qualifies for, URL aliases from the old
 * single-file UI, and the counts shown on tabs. Map / 3D appear only when the run has an alignment KML/KMZ,
 * Drawings only when it has drawing documents.
 */
import { hasAlignmentFile, hasDrawings, isCrossScope, scopeOf } from "./shared";

/** Old / alternative URL segments mapped to the current tab ids. */
export const TAB_ALIASES = { dpr: "verification", register: "evidence", extract: "extracted", cross: "supporting", approval: "summary", structs: "structures" };

/** Tab ids in display order. Ids are stable because they appear in URLs. */
export const TAB_ORDER = ["verification", "evidence", "extracted", "supporting", "overview", "map", "corridor", "drawings", "structures", "quality", "summary"];

/** Tab ids in the URL (`map`, `corridor` ...) -> display label and icon. */
const META = {
  verification: ["IRC / MoRTH verification", "shield"], evidence: ["Evidence register", "report"], extracted: ["Extracted data", "table"],
  supporting: ["Supporting documents & cross-validation", "layers"], overview: ["Overview", "activity"], map: ["Map", "map"],
  corridor: ["3D corridor", "route"], drawings: ["Drawings", "file"], structures: ["Structures", "library"], quality: ["Review quality", "verified"],
  summary: ["Summary & approval", "gavel"],
};

/** Normalise a URL tab segment to a known id (default "verification"). */
export function resolveTab(raw) {
  const id = TAB_ALIASES[raw] || raw;
  return TAB_ORDER.includes(id) ? id : "verification";
}

/**
 * Tabs available for a run, with counts.
 * @param {object} run Run payload.
 * @returns {{id:string,label:string,icon:string,count?:number}[]}
 */
export function tabsForRun(run) {
  const dprCount = run.findings.filter(f => scopeOf(f) === "dpr").length;
  const crossCount = run.findings.filter(isCrossScope).length;
  const counts = { verification: dprCount, evidence: run.findings.length, supporting: crossCount };
  const visible = id => (id === "map" || id === "corridor" ? hasAlignmentFile(run) : id === "drawings" ? hasDrawings(run) : true);
  return TAB_ORDER.filter(visible).map(id => ({ id, label: META[id][0], icon: META[id][1], count: counts[id] }));
}
