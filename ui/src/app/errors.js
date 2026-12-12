/**
 * @module   app/errors
 * @layer    ui
 * @stability stable
 *
 * Maps server error text and HTTP status codes to plain-language messages for officers. The server answers
 * `{error}` JSON; raw exception names (ValueError, PdfiumError ...) never reach the screen.
 *
 * Exports: friendlyError(message, status) -> string.
 */

/** [pattern, message] pairs; the first match wins. */
const RULES = [
  [/unsupported file type|not a supported|unsupported (extension|format)/i, "This file type is not accepted here. Choose one of the types listed next to the upload box."],
  [/pdfium|failed to load document|not a pdf|corrupt|cannot open|bad zip|badzipfile|password/i, "This file could not be read. It may be damaged, password-protected or not a real PDF. Try re-saving it and upload again."],
  [/no (file|document)s?|missing file|empty/i, "Choose at least one document to analyse."],
  [/too large|payload|max_content_length|exceeds|413/i, "This upload is larger than the server accepts. Split the document or ask the administrator to raise the limit."],
  [/rate.?limit|too many requests|429/i, "Too many requests just now. Please wait a few seconds and try again."],
  [/queue|busy|max.*jobs/i, "The server is busy with other analyses. Your request will start when a slot frees up."],
  [/not found|404/i, "That item could not be found. It may have been removed."],
  [/forbidden|not allowed|permission/i, "Your role is not allowed to do this."],
  [/unauthori[sz]ed|sign.?in required|invalid token|expired/i, "Your session has ended. Please sign in again."],
];
const BY_STATUS = { 401: "Your session has ended. Please sign in again.", 403: "Your role is not allowed to do this.", 404: "That item could not be found.",
  413: "This upload is larger than the server accepts.", 429: "Too many requests just now. Please wait a few seconds and try again.",
  500: "Something went wrong on the server. Nothing was lost; please try again.", 502: "The server is restarting. Please try again in a moment.", 503: "The server is busy. Please try again in a moment." };

/** True when a message already reads as a sentence meant for people (no stack-trace look). */
const readable = m => /^[A-Z].{8,}$/.test(m) && !/(Error|Exception|Traceback|errno|0x[0-9a-f]+)/i.test(m);

/**
 * @param {string|undefined} message Raw `error` text from the server (may be empty).
 * @param {number} [status] HTTP status.
 * @param {{code?:string, retry_after?:number}} [extra] Machine code and wait time from the JSON body. Errors that carry a
 *   `code` are already plain sentences written by the server and are shown as they are (except 401 / 429 wording).
 * @returns {string} Plain message safe to show to an officer.
 */
export function friendlyError(message, status, extra = {}) {
  const raw = String(message || "").trim();
  // 429 also carries the AI allowance messages (ai_allowance / ai_reserve): those are written for people and shown as sent
  if ((status === 429 && !extra.code) || extra.code === "rate_limited") return `Too many requests just now. Please wait ${Math.max(1, Math.round(extra.retry_after || 5))} s and try again.`;
  if (extra.code === "token_expired") return "Your session expired. Please sign in again.";
  if (status === 401) return BY_STATUS[401];
  if (extra.code && raw) return raw;
  for (const [re, text] of RULES) if (re.test(raw)) return text;
  if (raw && readable(raw)) return raw;
  return BY_STATUS[status] || (raw ? "The request could not be completed. Please check the input and try again." : "Something went wrong. Please try again.");
}
