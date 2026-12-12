/**
 * @module   features/geo/corridorFrame
 * @layer    ui
 * @stability stable
 *
 * Geometry helpers for the 3D corridor: web-mercator projection into a local metric frame (x east, z south,
 * origin at the first station), slippy-map tile maths, and the extruded road ribbon.
 */
import * as THREE from "three";

const R = 6378137;
const rad = d => (d * Math.PI) / 180;

/** Web-mercator metres for a lat/lon pair. */
export const merc = (lat, lon) => [R * rad(lon), R * Math.log(Math.tan(Math.PI / 4 + rad(lat) / 2))];
export const lonToTileX = (lon, z) => ((lon + 180) / 360) * 2 ** z;
export const latToTileY = (lat, z) => ((1 - Math.log(Math.tan(rad(lat)) + 1 / Math.cos(rad(lat))) / Math.PI) / 2) * 2 ** z;
export const tileXToLon = (x, z) => (x / 2 ** z) * 360 - 180;
export const tileYToLat = (y, z) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / 2 ** z))) * 180) / Math.PI;

/**
 * Build a projector from lat/lon to the local metric frame.
 * @param {Array<[number,number,number]>} stations Alignment stations `[lat, lon, ch_m]`.
 * @returns {{project:(lat:number, lon:number, y?:number)=>THREE.Vector3, ox:number, oy:number, k:number}}
 */
export function makeFrame(stations) {
  const [ox, oy] = merc(stations[0][0], stations[0][1]);
  const k = Math.cos(rad(stations[0][0]));              // mercator stretches by 1/cos(lat); k restores true metres
  const project = (lat, lon, y = 0) => {
    const [mx, my] = merc(lat, lon);
    return new THREE.Vector3((mx - ox) * k, y, -(my - oy) * k);
  };
  return { project, ox, oy, k };
}

/**
 * Road ribbon with a centre line, `width` metres wide (vertical exaggeration none; the width is exaggerated by the caller).
 * @param {THREE.Vector3[]} pts Centre line points. @param {number} width Metres.
 * @returns {THREE.BufferGeometry}
 */
export function ribbonGeometry(pts, width) {
  const pos = [], idx = [], hw = width / 2;
  pts.forEach((p, i) => {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
    const t = new THREE.Vector3().subVectors(b, a).setY(0).normalize();
    pos.push(p.x - t.z * hw, 0.4, p.z + t.x * hw, p.x + t.z * hw, 0.4, p.z - t.x * hw);
    if (i) { const j = i * 2; idx.push(j - 2, j - 1, j, j - 1, j + 1, j); }
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

/** Text sprite used for km labels. @returns {THREE.Sprite} */
export function labelSprite(text, bg, fg) {
  const c = document.createElement("canvas");
  c.width = 256; c.height = 64;
  const g = c.getContext("2d");
  g.fillStyle = bg;
  g.beginPath();
  g.roundRect ? g.roundRect(4, 8, 248, 48, 14) : g.rect(4, 8, 248, 48);
  g.fill();
  g.fillStyle = fg;
  g.font = "bold 30px system-ui, sans-serif";
  g.textAlign = "center"; g.textBaseline = "middle";
  g.fillText(text, 128, 33);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), depthTest: false, transparent: true }));
  s.renderOrder = 10;
  return s;
}
