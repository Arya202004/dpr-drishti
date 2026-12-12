/**
 * @module   features/charts/severity
 * @layer    ui
 * @stability stable
 *
 * Severity vocabulary shared by every visual feature (charts, map, 3D, drawings).
 * Severity is never colour alone: each level has its own shape and glyph, so pins and bars stay readable
 * in greyscale and for colour-blind officers. Colours are read from the design tokens (CSS variables).
 */

/** Severity levels, most serious first. */
export const SEVERITIES = ["Critical", "Major", "Minor", "Advisory"];

/** Token names and shapes per level. `path` is drawn in a 24x24 box; `glyph` is the inner mark. */
export const SEV_META = {
  Critical: { token: "--sev-critical", text: "--sev-critical-text", tint: "--sev-critical-tint", glyph: "!",
    path: "M12 1.5 L22.5 12 L12 22.5 L1.5 12 Z", shape: "diamond" },
  Major: { token: "--sev-major", text: "--sev-major-text", tint: "--sev-major-tint", glyph: "!",
    path: "M12 2.5 L22.5 21 H1.5 Z", shape: "triangle" },
  Minor: { token: "--sev-minor", text: "--sev-minor-text", tint: "--sev-minor-tint", glyph: "-",
    path: "M4 3 H20 A1 1 0 0 1 21 4 V20 A1 1 0 0 1 20 21 H4 A1 1 0 0 1 3 20 V4 A1 1 0 0 1 4 3 Z", shape: "square" },
  Advisory: { token: "--sev-advisory", text: "--sev-advisory-text", tint: "--sev-advisory-tint", glyph: "i",
    path: "M12 2 A10 10 0 1 1 12 22 A10 10 0 1 1 12 2 Z", shape: "circle" },
};

/** @param {string} sev @returns {string} CSS colour reference for fills (decorative). */
export const sevVar = sev => `var(${(SEV_META[sev] || SEV_META.Advisory).token})`;
/** @param {string} sev @returns {string} CSS colour reference that is safe for text. */
export const sevTextVar = sev => `var(${(SEV_META[sev] || SEV_META.Advisory).text})`;

/**
 * Resolve a design token to a concrete colour string (for canvas / WebGL that cannot use var()).
 * @param {string} token CSS variable name such as "--sev-critical".
 * @param {string} [fallback] Used if the variable is empty.
 * @returns {string}
 */
export function tokenValue(token, fallback = "#888888") {
  const v = getComputedStyle(document.documentElement).getPropertyValue(token).trim();
  return v || fallback;
}

/**
 * Markup of one severity marker (shape + glyph) as an SVG string, used in Leaflet divIcons.
 * @param {string} sev Severity level.
 * @param {number} [size=26] Pixel size.
 * @param {boolean} [withGlyph=true] Draw the inner mark (off for clusters, which show a count instead).
 * @returns {string}
 */
export function sevSvg(sev, size = 26, withGlyph = true) {
  const m = SEV_META[sev] || SEV_META.Advisory;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" focusable="false">`
    + `<path d="${m.path}" fill="var(${m.token})" stroke="var(--surface)" stroke-width="1.8" stroke-linejoin="round"/>`
    + (withGlyph ? `<text x="12" y="${m.shape === "triangle" ? 18 : 16.4}" text-anchor="middle" font-size="12" font-weight="800" `
    + `fill="${sev === "Minor" ? "#0B1B3A" : "#fff"}" font-family="system-ui,sans-serif">${m.glyph}</text>` : "") + "</svg>";
}

/** Count findings per severity. @param {Array<{severity?:string}>} findings @returns {Record<string,number>} */
export function countBySeverity(findings = []) {
  const out = Object.fromEntries(SEVERITIES.map(s => [s, 0]));
  findings.forEach(f => { if (out[f.severity] != null) out[f.severity] += 1; });
  return out;
}

/** Escape text for HTML strings (tooltips). @param {unknown} s @returns {string} */
export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/**
 * Look up the full finding for a pin / bar id, falling back to a bare `{id}` so the host can still open it.
 * @param {{findings?:Array<{id:string}>}} run Run object.
 * @param {string} id Finding id.
 * @returns {object}
 */
export const findingById = (run, id) => (run?.findings || []).find(f => f.id === id) || { id };
