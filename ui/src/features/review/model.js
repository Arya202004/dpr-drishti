/**
 * @module   features/review/model
 * @layer    ui
 * @stability stable
 *
 * Pure helpers of the review workspace (no React, no DOM), unit-tested in ui/tests/review_model.test.mjs.
 * Data in: the review bundle (`review.observations`, `review.documents`), history events and the URL query.
 * Data out: filtered and sorted lists, count tables, history rows and the note template. Nothing here invents a
 * number: every count is a count of rows the server sent (README_V2 section 2).
 *
 *   readFilter(query, lensFilter) / filterQuery(f)   URL <-> filter {grade[], status[], category[], doc[], volume}
 *   filterObservations(obs, f), sortObservations(obs), filterLabel(f, docs)
 *   placedAt(o)                                design chainage of the observation's placement, or null
 *   statusKeys(o)                              filter keys an observation matches (to_decide, proposed, regraded ...)
 *   gradeStatusTable(obs)                      rows per grade: {to_decide, accepted, dismissed, referred, total}
 *   evidenceParts(text)                        split a value into plain / number parts (numbers shown bold)
 *   firstSentence(text)                        disclosure summary line
 *   revisionFromName(name)                     "R4, 15.09.2026" read from a file name (DOC-T06), or ""
 *   refsByPage(obs)                            Map "doc|page" -> [{obs, ref}] (document viewer side list)
 *   historyRows(events)                        events grouped by level, batch decisions collapsed into one row
 *   noteTemplate(ctx)                          the C3 transmittal note filled from the bundle
 *   openCriticalMajor(obs)                     Critical and Major observations that stand (not dismissed)
 *   briefStates(obs)                           those observations counted by decision state: to_decide / accepted / referred / other
 */

import { GRADES, gradeRank } from "../../app/grades.js";

/** Grades the appraisal brief tracks. */
const HIGH = ["Critical", "Major"];

/**
 * Critical and Major observations that stand (not dismissed).
 * @param {object[]} observations the review's observations
 * @returns {object[]}
 */
export const openCriticalMajor = observations => observations.filter(o => HIGH.includes(o.grade.gate) && o.status.code !== "dismissed");

/**
 * The standing Critical and Major observations counted by what has been decided at the file's level. The brief's
 * headline is built from this, so "accepted" is only ever a count of observations an officer accepted.
 * @param {object[]} observations the review's observations
 * @returns {{to_decide: {c: number, m: number}, accepted: {c: number, m: number}, referred: {c: number, m: number}, total: number}}
 */
export function briefStates(observations) {
  const out = { to_decide: { c: 0, m: 0 }, accepted: { c: 0, m: 0 }, referred: { c: 0, m: 0 }, total: 0 };
  openCriticalMajor(observations).forEach(o => {
    const state = out[o.status.code === "accepted" ? "accepted" : o.status.code === "referred" ? "referred" : "to_decide"];
    state[o.grade.gate === "Critical" ? "c" : "m"] += 1;
    out.total += 1;
  });
  return out;
}

/** Status filter values in COPY_DECK A2.4 order. */
export const STATUS_KEYS = ["to_decide", "proposed", "accepted", "dismissed", "referred", "regraded", "issued"];

const LIST_KEYS = { grade: "g", status: "st", category: "cat", doc: "doc", origin: "src" };

/**
 * Filter state from the URL query. When the query names no filter and does not say `all=1`, the role lens default
 * applies (e.g. "To decide" for a deciding level, the environment volume for the Joint Advisor).
 * @param {Record<string,string>} query
 * @param {{status?: string, volume?: string}} [lensFilter]
 * @returns {{grade: string[], status: string[], category: string[], doc: string[], volume: string}}
 */
export function readFilter(query, lensFilter = {}) {
  const split = v => (v ? String(v).split(",").filter(Boolean) : []);
  const named = Object.values(LIST_KEYS).some(k => query[k]) || query.vol;
  if (!named && query.all !== "1") {
    return { grade: [], status: lensFilter.status ? [lensFilter.status] : [], category: [], doc: [], origin: [], volume: lensFilter.volume || "" };
  }
  return { grade: split(query.g), status: split(query.st), category: split(query.cat), doc: split(query.doc), origin: split(query.src), volume: query.vol || "" };
}

/**
 * Query patch for a filter (null removes a key; an empty filter writes `all=1` so the lens default is not re-applied).
 * @returns {Record<string, string|null>}
 */
export function filterQuery(f) {
  const out = {};
  Object.entries(LIST_KEYS).forEach(([k, q]) => { out[q] = f[k] && f[k].length ? f[k].join(",") : null; });
  out.vol = f.volume || null;
  const empty = Object.values(out).every(v => v == null);
  out.all = empty ? "1" : null;
  return out;
}

/** Status keys one observation matches. "proposed" and "regraded" add to the decision status. */
export function statusKeys(o) {
  const keys = [o.status.code];
  if (o.status.proposal) keys.push("proposed");
  if (o.grade.officer) keys.push("regraded");
  return keys;
}

/** Origin keys one observation matches: its origin (reference, machine, officer) and "check" when an officer check is asked for. */
export function originKeys(o) {
  const k = (o.provenance && o.provenance.kind) || "reference";
  return o.provenance && o.provenance.needs_check ? [k, "check"] : [k];
}

/** Apply a filter (OR within a field, AND across fields). */
export function filterObservations(obs, f) {
  return obs.filter(o =>
    (!f.grade.length || f.grade.includes(o.grade.display)) &&
    (!f.status.length || statusKeys(o).some(k => f.status.includes(k))) &&
    (!f.category.length || f.category.includes(o.category)) &&
    (!f.doc.length || (o.refs || []).some(r => f.doc.includes(r.doc_id))) &&
    (!(f.origin || []).length || originKeys(o).some(k => f.origin.includes(k))) &&
    (!f.volume || (o.volumes || []).includes(f.volume)));
}

const numOf = id => {
  const m = String(id).match(/(\d+)/);
  return m ? Number(m[1]) : 0;
};

/** Design chainage of an observation's placement (server field `chainage.design_m`), or null when not placed. */
export const placedAt = o => (o.chainage ? o.chainage.design_m : null);

/** Grade first (Critical first), then design chainage (placed first), then number - the order OBL-02 states. */
export function sortObservations(obs) {
  return [...obs].sort((a, b) =>
    gradeRank(a.grade.display) - gradeRank(b.grade.display) ||
    (placedAt(a) == null) - (placedAt(b) == null) || (placedAt(a) || 0) - (placedAt(b) || 0) ||
    numOf(a.id) - numOf(b.id) || String(a.id).localeCompare(String(b.id)));
}

/** Copy id of the short origin label by origin key (the words live in app/i18n.js). */
export const ORIGIN_IDS = { reference: "PRV-07", machine: "PRV-08", officer: "PRV-09", check: "PRV-03" };
const STATUS_WORDS = { to_decide: "To decide", proposed: "Proposed", accepted: "Accepted", dismissed: "Dismissed", referred: "Referred", regraded: "Re-graded", issued: "Issued" };

/** Plain-words summary of a filter, e.g. "Critical, Major; To decide; DPR" (chips and captions). */
export function filterLabel(f, docs = [], originWord = k => k) {
  const docLabel = id => (docs.find(d => d.id === id) || {}).label || id;
  return [f.grade.join(", "), f.status.map(s => STATUS_WORDS[s] || s).join(", "), f.category.join(", "),
    f.doc.map(docLabel).join(", "), (f.origin || []).map(originWord).join(", "), f.volume ? `${f.volume} volume` : ""].filter(Boolean).join("; ");
}

/** Counts per displayed grade and status code, plus a total row (Overview B3.2, Decision DEC-06). */
export function gradeStatusTable(obs) {
  const blank = () => ({ to_decide: 0, accepted: 0, dismissed: 0, referred: 0, issued: 0, regraded: 0, total: 0 });
  const rows = Object.fromEntries(GRADES.map(g => [g, blank()]));
  const total = blank();
  obs.forEach(o => {
    const r = rows[o.grade.display] || (rows[o.grade.display] = blank());
    [r, total].forEach(x => {
      x[o.status.code] = (x[o.status.code] || 0) + 1;
      x.total += 1;
      if (o.grade.officer) x.regraded += 1;
    });
  });
  return { rows, total };
}

/** Split a value into text and number parts so the key figures can be set in bold tabular figures. */
export function evidenceParts(text) {
  const s = String(text ?? "");
  const out = [];
  const re = /(\d[\d,]*(?:\.\d+)?%?)/g;
  let last = 0;
  let m;
  while ((m = re.exec(s))) {
    if (m.index > last) out.push({ text: s.slice(last, m.index) });
    out.push({ text: m[0], num: true });
    last = m.index + m[0].length;
  }
  if (last < s.length) out.push({ text: s.slice(last) });
  return out;
}

/** First sentence of a text (a disclosure's visible line); the whole text when it has one sentence. */
export function firstSentence(text) {
  const s = String(text || "").trim();
  const m = s.match(/^(.+?[.;:])(\s|$)/);
  return m && m[1].length < s.length ? m[1] : s;
}

/** Revision and date as printed in a file name (DOC-T06 "from file name"), e.g. "R4, 15.09.2026"; "" when none. */
export function revisionFromName(name) {
  const s = String(name || "");
  const rev = (s.match(/(?:^|[\s(_-])(R\d{1,2})(?=[\s)._-]|$)/) || [])[1] || "";
  const date = (s.match(/(\d{2}[.-]\d{2}[.-]\d{4})/) || [])[1] || "";
  return [rev, date].filter(Boolean).join(", ");
}

/** Index of every source reference by "doc_id|page" (document viewer: observations on this page). */
export function refsByPage(obs) {
  const map = new Map();
  obs.forEach(o => (o.refs || []).forEach(ref => {
    const key = `${ref.doc_id}|${ref.page || ref.locator?.slide || ref.locator?.sheet || ""}`;
    if (!map.has(key)) map.set(key, []);
    map.get(key).push({ obs: o, ref });
  }));
  return map;
}

const BATCH_WINDOW_MS = 60 * 1000;

/**
 * History rows grouped by level. Consecutive decisions of the same kind by the same officer within a minute (a
 * batch) become one row listing the observations (the record keeps one entry each; HIS-08 one sentence per act).
 * @param {object[]} events  public trail events (order as served)
 * @returns {{level: number|null, rows: object[]}[]}
 */
export function historyRows(events) {
  const groups = [];
  let cur = null;
  events.forEach(ev => {
    const lv = ev.who?.level ?? ev.after?.level ?? null;
    if (!cur || (lv != null && cur.level !== lv)) {
      cur = { level: lv, rows: [] };
      groups.push(cur);
    }
    const prev = cur.rows[cur.rows.length - 1];
    const isObs = ev.on?.object_type === "observation";
    const sameBatch = prev && isObs && prev.ids && prev.what === ev.what && prev.who?.login === ev.who?.login &&
      prev.who?.role_id === ev.who?.role_id && !ev.why?.reason_text && !prev.why?.reason_text &&
      Math.abs(Date.parse(ev.at_utc) - Date.parse(prev.last_utc)) <= BATCH_WINDOW_MS;
    if (sameBatch) {
      prev.ids.push(ev.on.object_id);
      prev.last_utc = ev.at_utc;
      prev.seqs.push(ev.seq);
      return;
    }
    cur.rows.push({ ...ev, ids: isObs ? [ev.on.object_id] : null, last_utc: ev.at_utc, seqs: [ev.seq] });
  });
  return groups;
}

/**
 * Transmittal note (COPY_DECK C3) filled from the bundle and the Decision page data. Values the record does not
 * hold are written as "{...}" placeholders for the officer to complete.
 * @param {{review: object, decision: object, me: object, now: string}} ctx
 * @returns {string}
 */
export function noteTemplate({ review, decision, me, now }) {
  const pos = review.position;
  const { rows, total } = gradeStatusTable(review.observations);
  const crit = review.observations.filter(o => o.grade.gate === "Critical" && o.status.code !== "dismissed");
  const who = me.evaluator || !me.name ? "" : ` - ${me.name}`;
  const purpose = /forward/i.test(decision.label) ? "Forwarded for necessary action" : /put up|mark/i.test(decision.label) ? "Put up for kind approval" : "For kind information";
  const certs = Object.values(pos.certificates || {});
  const lines = [
    `FILE NOTE                                   e-Office file: (not entered)`,
    `From: ${me.role.designation || me.role.title}${who}`,
    `To:   ${decision.label.replace(/^(Forward|Put up) to /, "")}`,
    `Date: ${now}`,
    `Purpose: ${purpose}`,
    `Subject: ${review.title}`,
    review.extent ? `         (${review.extent.value}, design; ${(review.extent.refs[0] || {}).label || "not sourced"})` : null,
    pos.window_basis ? `Basis: ${pos.window_basis} (${review.stage_label}: ${pos.window_days} days)` : null,
    "",
    `1. Received on ${pos.received}: ${review.counts.documents} documents.`,
    `2. Observations (all ${total.total}): accepted ${total.accepted} (Critical ${rows.Critical.accepted}, Major ${rows.Major.accepted}),`,
    `   dismissed ${total.dismissed}, re-graded ${total.regraded}, referred ${total.referred}, not decided ${total.to_decide}.`,
    `3. Certificates: ${certs.length ? certs.map(c => `${c.label} (${c.date || "date not entered"})`).join("; ") : "none recorded"}.`,
    crit.length ? "4. The next level may kindly examine in particular:" : "4. Points for the next level: none recorded.",
    ...crit.map((o, i) => `   (${String.fromCharCode(97 + i)}) ${o.id} (${o.grade.display}): ${o.title.split(":")[0]} (${(o.refs[0] || {}).label || "not sourced"}).`),
    "Enclosures: Annex A documents; Annex B observation list with page references.",
    who ? `                                                       ${me.name}` : null,
    `                                                       ${me.role.designation || me.role.title}`,
  ];
  return lines.filter(l => l != null).join("\n");
}

/**
 * URL of the Observations list with a filter, optionally opening one observation.
 * @param {{id: string}} review the review bundle
 * @param {object} patch filter fields (grade, status, category, doc, volume) overriding the empty filter
 * @param {string} [item] observation id to open
 * @returns {string}
 */
export const observationsUrl = (review, patch, item = "") => {
  const q = new URLSearchParams(Object.entries(filterQuery({ grade: [], status: [], category: [], doc: [], volume: "", ...patch })).filter(([, v]) => v != null));
  return `/reviews/${review.id}/observations${item ? `/${item}` : ""}?${q}`;
};

/**
 * The references an Overview row shows: the first `n` that point at different pages (the same page quoted twice is one
 * reference); spreadsheets and slides, which have no page, count by their label. The observation itself lists them all.
 * @param {{doc_label: string, page: (number|null), label: string}[]} refs
 * @param {number} [n=2]
 * @returns {object[]}
 */
export function distinctRefs(refs, n = 2) {
  const seen = new Set();
  return (refs || []).filter(r => { const k = `${r.doc_label}|${r.page ?? r.label}`; return seen.has(k) ? false : (seen.add(k), true); }).slice(0, n);
}

/** A checklist label without its "recorded ..." / "written" tail ("5% test-check certificate recorded (RFP 2017, page 199)" -> "5% test-check certificate"). */
export const shortLabel = label => String(label || "").replace(/\s+(recorded|written)\b.*$/i, "");

/**
 * One readable sentence per blocking checklist row: the row's own reason when it names the cause ("3 Critical observations
 * have no decision"), else the check and its status ("5% test-check certificate not recorded"). Never a bare status word.
 * @param {{label: string, reason: string, observations?: string[]}} r a row of GET .../decision `checklist`
 * @returns {string}
 */
export function blockerText(r) {
  const reason = String(r.reason || "").replace(/\.$/, "");
  if (r.observations || !/^Not /.test(reason)) return (reason || r.label).replace(/\s*\([^)]*\)$/, "");
  return `${shortLabel(r.label)} ${reason.toLowerCase()}`;
}

/**
 * The words of a reason code ("DIS-03" -> "Addressed elsewhere in the submission"); never the code itself.
 * @param {(object|null)} roles GET /api/v2/roles (`reasons` = lists of {code, label})
 * @param {string} code
 * @returns {string}
 */
export function reasonLabel(roles, code) {
  const lists = roles && roles.reasons ? Object.values(roles.reasons) : [];
  for (const l of lists) {
    const hit = Array.isArray(l) ? l.find(r => r.code === code) : null;
    if (hit) return hit.label;
  }
  return "";
}

/**
 * Readiness of the act this level takes, ONE function for the Overview headline and the Decision page.
 * `ready` only when the role may take the act through the Decision page (a report is submitted through its certificate form, so
 * never "ready" there) and no blocking checklist row is open; `blocker` is the first open blocking row, else a row made from the
 * reason the act is not available, so the Overview can say why it says "Not ready".
 * @param {object} review  the review bundle (permissions.actions, permissions.reason)
 * @param {object} data    the decision page payload ({action, checklist})
 * @returns {{ready: boolean, allowed: boolean, blocker: object|null}}
 */
export function readiness(review, data) {
  const perms = (review.permissions && review.permissions.actions) || [];
  const allowed = perms.includes(data.action) && data.action !== "record_certificate";
  const open = (data.checklist || []).find(r => r.blocking && !r.done) || null;
  const blocker = open || (allowed ? null : { id: "not_allowed", reason: (review.permissions && review.permissions.reason) || "Your role does not take this act on this review now.", blocking: true });
  return { ready: allowed && !open, allowed, blocker };
}
