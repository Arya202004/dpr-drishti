/**
 * @module   features/desk/model
 * @layer    ui
 * @stability stable
 *
 * Pure helpers of the role desks (no React, no DOM; unit-tested in ui/tests/desk_model.test.mjs). The desk payload
 * (GET /api/v2/me/desk, docs/API.md "Desks and submissions") already holds every number; this module only turns
 * URL state into the request, one table cell into its words, and an insight into the place it opens.
 *
 *   VIEWS                               Inbox / Sent / Closed / All
 *   readDesk(query)                     route query -> {view, tile, stage, nh, q}
 *   deskRequest(state)                  -> "/api/v2/me/desk?view=..." (only the parts that are set)
 *   cellParts(value)                    one `cells[key]` value -> {kind, n, of, text}
 *   filterRows(items, q)                client-side search of the table (the navbar search box)
 *   insightLink(insight)                -> URL the insight opens, or null when it names several reviews
 *   statusOf(insight)                   -> "c" | "v" | "i" (computed, verified rule, interpreted by Drishti)
 *   deskCacheKey(ctx, state)            -> key of the per-role desk cache
 */

export const VIEWS = ["inbox", "sent", "closed", "all"];

/**
 * Desk state from the route query.
 * @param {Record<string, string>} query `?view=sent&tile=critical&stage=DPR&nh=NH-753B&q=text`
 * @returns {{view: string, tile: (string|null), stage: (string|null), nh: (string|null), q: string}}
 */
export function readDesk(query) {
  return {
    view: VIEWS.includes(query.view) ? query.view : "inbox",
    tile: query.tile || null,
    stage: query.stage || null,
    nh: query.nh || null,
    q: (query.q || "").trim(),
  };
}

/** The desk API path for a desk state (the search text is applied in the browser, not sent). */
export function deskRequest({ view, tile, stage, nh }) {
  const p = new URLSearchParams({ view });
  if (tile) p.set("tile", tile);
  if (stage) p.set("stage", stage);
  if (nh) p.set("nh", nh);
  return `/api/v2/me/desk?${p}`;
}

/** Key of one cached desk: the acting role (session context) and the request. */
export const deskCacheKey = (ctx, state) => `${ctx}|${deskRequest(state)}`;

/**
 * Break one table cell value of the desk payload into what the screen prints.
 * @param {*} v a value of `item.cells[key]`: number, string, `{to_decide,total}`, `{n,of}`, `{text}`, `{date,text}`, null
 * @returns {{kind: ("none"|"ratio"|"plain"), n?: *, of?: *, text: string}}
 */
export function cellParts(v) {
  if (v == null || v === "") return { kind: "none", text: "" };
  if (typeof v === "object") {
    if ("to_decide" in v && "total" in v) return { kind: "ratio", n: v.to_decide, of: v.total, text: `${v.to_decide} of ${v.total}` };
    if ("n" in v && "of" in v) return { kind: "ratio", n: v.n, of: v.of, text: `${v.n} of ${v.of}` };
    const text = v.text || v.label || v.date || "";
    return text ? { kind: "plain", text: String(text) } : { kind: "none", text: "" };
  }
  return { kind: "plain", text: String(v) };
}

/** Rows whose title, number or stage contains `q` (case-insensitive); all rows for an empty search. */
export function filterRows(items, q) {
  const s = (q || "").trim().toLowerCase();
  if (!s) return items;
  return items.filter(r => `${r.title || ""} ${r.full_title || ""} ${r.nh || ""} ${r.stage_label || ""} ${r.revision || ""} ${r.efile_no || ""}`.toLowerCase().includes(s));
}

/** Which of the three source statuses an insight has: computed, verified rule or interpreted by Drishti. */
export const statusOf = insight => ({ verified: "v", interpreted: "i" }[insight.source && insight.source.status] || "c");

/**
 * The URL an insight opens. A statement about one review opens that review on the screen it names; a statement about
 * several reviews has no single place and returns null (its observation ids stay visible as text).
 * @param {{review_ids?: string[], link?: {screen: string, params?: object}}} insight
 * @returns {(string|null)}
 */
export function insightLink(insight) {
  const ids = insight.review_ids || [];
  const link = insight.link;
  if (ids.length !== 1 || !link || !link.screen) return null;
  const q = new URLSearchParams(Object.entries(link.params || {}).filter(([, v]) => v != null && v !== ""));
  const tail = q.toString() ? `?${q}` : "";
  return link.screen === "decision" ? `/reviews/${ids[0]}/decision` : `/reviews/${ids[0]}/${link.screen}${tail}`;
}
