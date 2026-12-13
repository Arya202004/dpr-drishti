/**
 * @module   app/boot
 * @layer    ui
 * @stability stable
 *
 * Boot data: the two public answers the entry screen needs (`summary`: GET /api/v2/evaluator/summary, `roles`:
 * GET /api/v2/roles), written into the page by the server (`<script type="application/json" id="boot">`, server/boot.py).
 * With it the entry screen renders at once, without an API round trip; without it (a development build, a page the
 * server did not prepare) every reader falls back to the request it always made.
 *
 *   bootData()   -> {summary, roles} | null     the embedded data, parsed once
 */
let parsed;

/** The embedded boot data, or null when the page has none. */
export function bootData() {
  if (parsed === undefined) {
    try {
      const el = typeof document !== "undefined" && document.getElementById ? document.getElementById("boot") : null;
      parsed = el ? JSON.parse(el.textContent) : null;
    } catch {
      parsed = null;
    }
  }
  return parsed;
}
