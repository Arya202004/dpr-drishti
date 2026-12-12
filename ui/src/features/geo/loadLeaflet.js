/**
 * @module   features/geo/loadLeaflet
 * @layer    ui
 * @stability stable
 *
 * Loads the vendored Leaflet build (`vendor/leaflet`, copied into dist by the build) the first time a map opens.
 * Script tag rather than a bundled import keeps ~150 KB out of every other chunk and lets operators swap the
 * library without a rebuild. Resolves to `window.L`.
 */
let pending = null;

/** @returns {Promise<any>} The Leaflet namespace. Rejects with a readable Error if the files are missing. */
export function loadLeaflet() {
  if (typeof window !== "undefined" && window.L) return Promise.resolve(window.L);
  if (pending) return pending;
  pending = new Promise((resolve, reject) => {
    const base = new URL("vendor/leaflet/", document.baseURI).href;
    if (!document.querySelector("link[data-leaflet]")) {
      const css = document.createElement("link");
      css.rel = "stylesheet";
      css.href = base + "leaflet.css";
      css.setAttribute("data-leaflet", "1");
      document.head.appendChild(css);
    }
    const s = document.createElement("script");
    s.src = base + "leaflet.js";
    s.onload = () => resolve(window.L);
    s.onerror = () => { pending = null; reject(new Error("The map library could not be loaded.")); };
    document.head.appendChild(s);
  });
  return pending;
}
