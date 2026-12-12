/**
 * @module   features/geo/chainage
 * @layer    ui
 * @stability stable
 *
 * Chainage helpers. Chainage is written "km+m" (for example 120+400 = 120 400 m from the project start).
 * Alignment stations are `[lat, lon, chainage_m]` triples sorted by chainage, as served by
 * `/api/runs/<id>/alignment`.
 */

/** Parse "120+400", "ch 120+400" or plain km ("120.4") to metres; null when not a chainage. */
export function parseChainage(text) {
  const s = String(text ?? "").trim();
  const m = s.match(/^(?:ch\.?\s*)?(\d{1,3})\s*\+\s*(\d{1,3})$/i);
  if (m) return Number(m[1]) * 1000 + Number(m[2]);
  const km = s.match(/^(?:ch\.?\s*)?(\d{1,3}(?:\.\d+)?)\s*(?:km)?$/i);
  return km ? Math.round(Number(km[1]) * 1000) : null;
}

/** Metres to "120+400". */
export const formatChainage = m => `${Math.floor(m / 1000)}+${String(Math.round(m % 1000)).padStart(3, "0")}`;

/**
 * Interpolated position on the alignment.
 * @param {Array<[number, number, number]>} stations Alignment `[lat, lon, ch_m]`.
 * @param {number} ch Chainage in metres.
 * @returns {{lat:number, lon:number, i:number}|null} null if outside the surveyed range.
 */
export function pointAt(stations, ch) {
  if (!stations?.length || ch < stations[0][2] || ch > stations[stations.length - 1][2]) return null;
  let i = stations.findIndex(s => s[2] >= ch);
  if (i < 1) i = Math.min(1, stations.length - 1);
  const a = stations[Math.max(0, i - 1)], b = stations[i];
  const t = b[2] === a[2] ? 0 : (ch - a[2]) / (b[2] - a[2]);
  return { lat: a[0] + (b[0] - a[0]) * t, lon: a[1] + (b[1] - a[1]) * t, i };
}

/** Index of the station nearest to a chainage. */
export function nearestIndex(stations, ch) {
  let best = 0, d = Infinity;
  stations.forEach((s, i) => { const q = Math.abs(s[2] - ch); if (q < d) { d = q; best = i; } });
  return best;
}

/**
 * Tick spacing (metres) for a map zoom level so labels are about `minPx` apart.
 * @param {number} zoom Leaflet zoom.
 * @param {number} lat Latitude in degrees (web-mercator scale shrinks with cos(lat)).
 * @param {number} [minPx=96]
 */
export function tickStep(zoom, lat, minPx = 96) {
  const mPerPx = (156543.03 * Math.cos((lat * Math.PI) / 180)) / 2 ** zoom;
  const steps = [100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000];
  return steps.find(s => s / mPerPx >= minPx) || steps[steps.length - 1];
}
