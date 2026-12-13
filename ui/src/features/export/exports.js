/**
 * @module   features/export/exports
 * @layer    ui
 * @stability stable
 *
 * Print and export of a review (COPY_DECK B17; docs/API.md "Print and export"). The server renders each print view as
 * A4 HTML (header lines PRT-10..14, footer PRT-15..17) and each download as a file; both need the bearer token, so
 * the browser fetches them with it. A print view is loaded into a hidden frame and printed from there (the frame is
 * `srcdoc`, which the page's content-security policy allows); a download is saved with the server's file name. Every
 * use records an export event in the review record (POST .../exports).
 *
 *   PRINTS, DOWNLOADS                     the menu entries (id, words, endpoint)
 *   printPath(rid, id, params)            -> "/api/v2/reviews/<rid>/print/<id>?..."
 *   downloadPath(rid, id)                 -> "/api/v2/reviews/<rid>/export/<id>"
 *   printArtefact(rid, id, params)        fetch, print, record (side effects)
 *   downloadArtefact(rid, id)             fetch, save, record -> file name (side effects)
 */
import { api } from "../../app/api";
import { getPrintLang } from "../../app/useKeys";

/** Print views: id is the endpoint's `artefact`; `landscape` marks the A4 landscape one. */
export const PRINTS = [
  { id: "observation-list", words: "PRT-02", landscape: true },
  { id: "decision-note", words: "PRT-03" },
  { id: "decision-record", words: "PRT-04" },
  { id: "review-summary", words: "PRT-07" },
];

/** Downloads: id is the endpoint's file (`observations.xlsx`), `words` the menu entry. */
export const DOWNLOADS = [
  { id: "observations.xlsx", words: "PRT-06a" },
  { id: "register.xlsx", words: "PRT-06b" },
  { id: "corridor.kmz", words: "PRT-06c" },
];

/** URL of a print view; `params` (grade, status, action) are added when set. */
export function printPath(rid, id, params = {}) {
  const q = new URLSearchParams(Object.entries({ ...params, lang: getPrintLang() === "hi" ? "hi" : "" }).filter(([, v]) => v != null && v !== ""));
  return `/api/v2/reviews/${rid}/print/${id}${q.toString() ? `?${q}` : ""}`;
}

/** URL of a download. */
export const downloadPath = (rid, id) => `/api/v2/reviews/${rid}/export/${id}`;

/** Record the export in the review record; best effort - printing never waits on it. */
const record = (rid, artefact, format) => api.post(`/api/v2/reviews/${rid}/exports`, { artefact, format }).catch(() => {});

/**
 * Print a view of the review.
 * @param {string} rid review id
 * @param {string} id print artefact (see PRINTS)
 * @param {object} [params] `{grade, status, action}`
 * @returns {Promise<void>}
 */
export async function printArtefact(rid, id, params = {}) {
  const { blob } = await api.getFile(printPath(rid, id, params));
  const html = await blob.text();
  const frame = document.createElement("iframe");
  frame.className = "print-frame";
  frame.setAttribute("aria-hidden", "true");
  frame.tabIndex = -1;
  await new Promise(resolve => { frame.onload = resolve; frame.srcdoc = html; document.body.appendChild(frame); });
  record(rid, id, "print");
  frame.contentWindow.focus();
  frame.contentWindow.print();
  setTimeout(() => frame.remove(), 60000);
}

/**
 * Download a file of the review.
 * @param {string} rid review id
 * @param {string} id download id (see DOWNLOADS)
 * @returns {Promise<string>} the saved file name
 */
export async function downloadArtefact(rid, id) {
  const { blob, name } = await api.getFile(downloadPath(rid, id));
  const a = document.createElement("a");
  const url = URL.createObjectURL(blob);
  a.href = url;
  a.download = name || id;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  record(rid, id, id.split(".").pop());
  return a.download;
}
