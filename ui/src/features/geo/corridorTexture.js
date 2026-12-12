/**
 * @module   features/geo/corridorTexture
 * @layer    ui
 * @stability stable
 *
 * Drapes satellite imagery over the ground plane when the tile server allows cross-origin use. Any failure
 * (offline, CORS, tainted canvas, timeout) resolves to `null`, and the scene keeps its plain ground.
 */
import * as THREE from "three";
import { latToTileY, lonToTileX, merc, tileXToLon, tileYToLat } from "./corridorFrame";

const tileUrl = (z, x, y) => `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/${z}/${y}/${x}`;

const loadTile = (z, x, y) => new Promise((resolve, reject) => {
  const im = new Image();
  im.crossOrigin = "anonymous";
  im.onload = () => resolve(im);
  im.onerror = reject;
  im.src = tileUrl(z, x, y);
});

/**
 * @param {{bounds:number[][]}} D Alignment payload. @param {{ox:number, oy:number, k:number}} frame Frame from makeFrame.
 * @param {{cancelled:boolean}} token Set `cancelled` to abandon work. @param {number} [timeoutMs=9000]
 * @returns {Promise<{mesh:THREE.Mesh}|null>} Textured ground mesh (flat, y = -0.2) or null.
 */
export async function buildSatelliteGround(D, frame, token, timeoutMs = 9000) {
  const work = (async () => {
    const lat = D.bounds.map(b => b[0]), lon = D.bounds.map(b => b[1]);
    const dl = (Math.max(...lon) - Math.min(...lon)) * 0.25 + 0.004, da = (Math.max(...lat) - Math.min(...lat)) * 0.25 + 0.004;
    const w = Math.min(...lon) - dl, e = Math.max(...lon) + dl, s = Math.min(...lat) - da, n = Math.max(...lat) + da;
    let z = 15;
    const count = zz => (Math.floor(lonToTileX(e, zz)) - Math.floor(lonToTileX(w, zz)) + 1) * (Math.floor(latToTileY(s, zz)) - Math.floor(latToTileY(n, zz)) + 1);
    while (z > 8 && count(z) > 36) z -= 1;                     // at most ~36 tiles: a polite load
    const x0 = Math.floor(lonToTileX(w, z)), x1 = Math.floor(lonToTileX(e, z)), y0 = Math.floor(latToTileY(n, z)), y1 = Math.floor(latToTileY(s, z));
    const T = 256, cols = x1 - x0 + 1, rows = y1 - y0 + 1;
    const cv = document.createElement("canvas");
    cv.width = cols * T; cv.height = rows * T;
    const g = cv.getContext("2d");
    await Promise.all(Array.from({ length: cols * rows }, async (_, i) => {
      const tx = x0 + (i % cols), ty = y0 + Math.floor(i / cols);
      g.drawImage(await loadTile(z, tx, ty), (tx - x0) * T, (ty - y0) * T);
    }));
    g.getImageData(0, 0, 1, 1);                                 // throws when the canvas is tainted
    const [m0x, m0y] = merc(tileYToLat(y0, z), tileXToLon(x0, z)), [m1x, m1y] = merc(tileYToLat(y1 + 1, z), tileXToLon(x1 + 1, z));
    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 8;
    const gw = (m1x - m0x) * frame.k, gh = (m0y - m1y) * frame.k;
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(gw, gh), new THREE.MeshBasicMaterial({ map: tex }));
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.set((m0x - frame.ox) * frame.k + gw / 2, -0.2, -((m0y + m1y) / 2 - frame.oy) * frame.k);
    return { mesh };
  })();
  const timeout = new Promise(res => setTimeout(() => res(null), timeoutMs));
  try {
    const r = await Promise.race([work, timeout]);
    return token.cancelled ? null : r;
  } catch {
    return null;
  }
}
