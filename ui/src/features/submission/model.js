/**
 * @module   features/submission/model
 * @layer    ui
 * @stability stable
 *
 * Pure logic of the receipt form (COPY_DECK B14; unit-tested in ui/tests/submission_model.test.mjs): which role a file
 * most likely has (suggested from its name, editable), which files are accepted, whether receipt can be recorded
 * (a DPR main report is required, UPL-13/14), and how the server's progress is shown (named stages; a document that
 * could not be read is listed apart as "Not checked", never mixed into the stage list).
 *
 *   ALLOWED_EXT                          accepted file types (UPL-09)
 *   fileExt(name) / sizeText(bytes)      helpers
 *   suggestRole(name, roles)             role id from the file name, or "other"
 *   checkFile(file, taken, maxMb)        -> null | {code, ...} for ERR-11 / ERR-13 / bad type
 *   mainReportId(roles)                  id of "DPR main report"
 *   canRecord(rows, roles)               -> {ok, reason}
 *   progressView(p)                      -> {line, pct, stages, notChecked, done, failed, queued}
 */

/** File types the receipt accepts. */
export const ALLOWED_EXT = ["pdf", "docx", "xlsx", "kmz", "kml", "pptx"];

/** Lower-case extension of a file name ("" when none). */
export const fileExt = name => (String(name).includes(".") ? String(name).split(".").pop().toLowerCase() : "");

/** Size as "12.4 MB" / "340 KB". */
export const sizeText = b => (b >= 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

/** [pattern, label pattern of the role] pairs, most specific first. */
const HINTS = [
  [/sched(ule)?[\s_-]*a\b/i, /schedule a/i], [/sched(ule)?[\s_-]*b\b/i, /schedule b/i], [/sched(ule)?[\s_-]*c\b/i, /schedule c/i], [/sched(ule)?[\s_-]*d\b/i, /schedule d/i],
  [/cross[\s_-]*section|\btcs\b/i, /cross section/i], [/drawing|\bdwg\b|plan/i, /drawings/i], [/curve/i, /curve/i], [/boq|estimate|cost|rate/i, /cost estimate/i],
  [/survey/i, /survey/i], [/design|pavement|structur/i, /design report/i], [/\.(kmz|kml)$/i, /alignment/i], [/\.pptx$/i, /presentation/i],
  [/dpr|main|report|volume|vol[\s_-]*\d/i, /main report/i],
];

/**
 * Suggest the role of a file from its name.
 * @param {string} name file name
 * @param {{id: string, label: string}[]} roles `options.document_roles`
 * @returns {string} role id ("other" when nothing fits and the list has it, else "")
 */
export function suggestRole(name, roles) {
  for (const [file, label] of HINTS) {
    if (file.test(name)) { const r = roles.find(x => label.test(x.label)); if (r) return r.id; }
  }
  const other = roles.find(x => /^other$/i.test(x.label));
  return other ? other.id : "";
}

/** Role id of the DPR main report. */
export const mainReportId = roles => { const r = roles.find(x => /main report/i.test(x.label)); return r ? r.id : ""; };

/**
 * Whether a file can join the list.
 * @param {{name: string, size: number}} file
 * @param {{name: string}[]} taken files already in the list
 * @param {number} maxMb size limit
 * @returns {(null|{code: string})} null when accepted; `{code: "type" | "size" | "duplicate"}` otherwise
 */
export function checkFile(file, taken, maxMb) {
  if (taken.some(f => f.name === file.name)) return { code: "duplicate" };
  if (!ALLOWED_EXT.includes(fileExt(file.name))) return { code: "type" };
  if (maxMb && file.size > maxMb * 1048576) return { code: "size" };
  return null;
}

/**
 * Receipt can be recorded when a DPR main report (PDF or DOCX) is in the list.
 * @param {{name: string, role: string}[]} rows files with their chosen role
 * @param {{id: string, label: string}[]} roles
 * @returns {{ok: boolean, reason: (string|null)}} `reason` is the PAT-05 key when not ok
 */
export function canRecord(rows, roles) {
  const main = mainReportId(roles);
  const has = rows.some(r => r.role === main && ["pdf", "docx"].includes(fileExt(r.name)));
  return has ? { ok: true, reason: null } : { ok: false, reason: "UPL-14r" };
}

/**
 * The progress page's view of GET /api/v2/submissions/<id>/progress.
 * @param {object} p the progress payload
 * @returns {{pct: number, stages: object[], notChecked: object[], done: boolean, failed: boolean, queued: boolean, current: (object|null)}}
 */
export function progressView(p) {
  const stages = p.stages || [];
  return {
    pct: Math.max(0, Math.min(100, Math.round((p.pct || 0) * 100))),
    stages,
    notChecked: p.partial || [],
    done: p.state === "done",
    failed: p.state === "failed",
    queued: p.state === "queued",
    current: stages.find(s => s.state === "current") || null,
  };
}
