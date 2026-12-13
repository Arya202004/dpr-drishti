/**
 * @module   features/corridor/renderer3d
 * @layer    ui
 * @stability stable
 *
 * A small perspective renderer for the 3D view on a 2D canvas (ported from the approved mockup's assets/road3d.js).
 * three.js was measured at about 540 KB minified for the parts this view needs - four times the 120 KB budget of a
 * lazily loaded chunk (BUILD_PLAN_V2) - while the scene is a few hundred flat quads, so a painter's algorithm with
 * near-plane clipping and back-face culling draws it exactly, with no library and no WebGL context.
 *
 * World: x across the road (m, + to the right looking up-chainage), y up (m), z along the road (m, chainage minus
 * the view centre). The scene comes from scene3d.js; every width in it is a TCS dimension.
 *
 *   render(canvas, scene, view)        draw; returns nothing
 *   project(scene, view, W, H, point)  -> [x, y, depth] in CSS pixels (depth <= 0 when behind the camera)
 *
 * Material colours are this view's own legend (carriageway, shoulders, footpath, ground); state colours (the
 * "position in another source" ghost) are read from the token custom properties by scene3d.js.
 */

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const norm = a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const NEAR = 0.5;
const STEP = 10;

function camera(pos, target, fovDeg, W, H) {
  const f = norm(sub(target, pos));
  const r = norm(cross([0, 1, 0], f));
  const u = cross(f, r);
  const k = (H / 2) / Math.tan((fovDeg * Math.PI) / 360);
  return {
    view: p => { const d = sub(p, pos); return [dot(d, r), dot(d, u), dot(d, f)]; },
    proj: v => [W / 2 + (k * v[0]) / v[2], H / 2 - (k * v[1]) / v[2]],
  };
}

/** Sutherland-Hodgman clip of a view-space polygon against z >= NEAR. */
function clip(vs) {
  const out = [];
  for (let i = 0; i < vs.length; i++) {
    const a = vs[i], b = vs[(i + 1) % vs.length], ina = a[2] >= NEAR, inb = b[2] >= NEAR;
    if (ina) out.push(a);
    if (ina !== inb) {
      const t = (NEAR - a[2]) / (b[2] - a[2]);
      out.push([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), NEAR]);
    }
  }
  return out;
}

function build(S) {
  const P = [], L = [];
  const quad = (pts, fill, o = {}) => P.push({ pts, fill, stroke: o.stroke, dash: o.dash, alpha: o.alpha, layer: o.layer ?? 1, lw: o.lw, n: o.n });
  const strips = (za, zb, fn) => { for (let z = za; z < zb - 1e-6; z += STEP) fn(z, Math.min(zb, z + STEP)); };
  const G = 420;
  quad([[-G, 0, S.z0 - 500], [G, 0, S.z0 - 500], [G, 0, S.z1 + 500], [-G, 0, S.z1 + 500]], S.palette.ground, { layer: -1 });
  S.segments.forEach(sg => {
    if (!sg.prow) return;
    strips(sg.z0, sg.z1, (a, b) => quad([[-sg.prow / 2, 0.01, a], [sg.prow / 2, 0.01, a], [sg.prow / 2, 0.01, b], [-sg.prow / 2, 0.01, b]], S.palette.prow, { layer: -0.5 }));
    [-1, 1].forEach(s => L.push({ pts: [[(s * sg.prow) / 2, 0.03, sg.z0], [(s * sg.prow) / 2, 0.03, sg.z1]], color: S.palette.line, dash: [7, 5], w: 1.3 }));
  });
  (S.water || []).forEach(w => quad([[-G, 0.02, w.z - w.w / 2], [G, 0.02, w.z - w.w / 2], [G, 0.02, w.z + w.w / 2], [-G, 0.02, w.z + w.w / 2]], S.palette.water, { layer: 0 }));
  S.segments.forEach(sg => {
    const h = sg.h, half = sg.total / 2;
    strips(sg.z0, sg.z1, (a, b) => {
      if (h > 0.2) {
        quad([[-half, h, a], [-half - 2 * h, 0, a], [-half - 2 * h, 0, b], [-half, h, b]], S.palette.slopeL);
        quad([[half, h, a], [half + 2 * h, 0, a], [half + 2 * h, 0, b], [half, h, b]], S.palette.slopeR);
      }
      let x = -half;
      sg.parts.forEach(p => {
        quad([[x, h, a], [x + p.w, h, a], [x + p.w, h, b], [x, h, b]], p.fill);
        if (p.barrier) {
          const bx0 = x + (p.w - p.barrier) / 2, bx1 = bx0 + p.barrier, bh = h + 0.9;
          quad([[bx0, h, a], [bx0, bh, a], [bx0, bh, b], [bx0, h, b]], S.palette.barrier, { n: [-1, 0, 0] });
          quad([[bx1, h, a], [bx1, bh, a], [bx1, bh, b], [bx1, h, b]], S.palette.barrier2, { n: [1, 0, 0] });
          quad([[bx0, bh, a], [bx1, bh, a], [bx1, bh, b], [bx0, bh, b]], S.palette.barrierTop);
        }
        x += p.w;
      });
    });
    let xx = -half;
    sg.parts.forEach(p => {
      if (p.kind === "carriageway") {
        L.push({ pts: [[xx, h + 0.02, sg.z0], [xx, h + 0.02, sg.z1]], color: "#FFFFFF", w: 1.2 });
        L.push({ pts: [[xx + p.w, h + 0.02, sg.z0], [xx + p.w, h + 0.02, sg.z1]], color: "#FFFFFF", w: 1.2 });
        L.push({ pts: [[xx + p.w / 2, h + 0.02, sg.z0], [xx + p.w / 2, h + 0.02, sg.z1]], color: "#FFFFFF", dash: [6, 8], w: 1 });
      }
      xx += p.w;
    });
  });
  (S.changes || []).forEach(c => L.push({ pts: [[-c.half, c.h + 0.05, c.z], [c.half, c.h + 0.05, c.z]], color: S.palette.ink, w: 1.5, dash: [3, 3] }));
  (S.structures || []).forEach(st => {
    if (st.kind === "fob") fob(st, quad, S);
    else if (st.kind === "opening") {
      const half = st.half + 2 * st.h + 0.3, r = st.size;
      [-1, 1].forEach(s => {
        const xo = s * half;
        if (st.ghost) {
          L.push({ pts: [[xo, 0.05, st.z - r], [xo, 0.05, st.z + r]], color: S.palette.diff, dash: [4, 3], w: 1.6 });
          return;
        }
        quad([[xo, 0, st.z - r / 2], [xo, r, st.z - r / 2], [xo, r, st.z + r / 2], [xo, 0, st.z + r / 2]], S.palette.opening, { layer: 2 });
        quad([[xo - s * 0.01, -0.01, st.z - r], [xo + s * 1.5, -0.01, st.z - r], [xo + s * 1.5, -0.01, st.z + r], [xo - s * 0.01, -0.01, st.z + r]], S.palette.apron, { layer: 0 });
      });
    } else if (st.kind === "deck") {
      quad([[-st.half, st.h + 0.03, st.z - st.len / 2], [st.half, st.h + 0.03, st.z - st.len / 2], [st.half, st.h + 0.03, st.z + st.len / 2], [-st.half, st.h + 0.03, st.z + st.len / 2]], st.ghost ? null : S.palette.deck,
        st.ghost ? { stroke: S.palette.diff, dash: [5, 4], alpha: 0, layer: 3, lw: 1.6 } : { layer: 1.5 });
    }
  });
  (S.zdims || []).forEach(d => L.push({ pts: [[d.x, d.y, d.za], [d.x, d.y, d.zb]], color: S.palette.diff, w: 2, ticks: true }));
  return { P, L };
}

function fob(st, quad, S) {
  const y0 = st.base + st.clear, y1 = y0 + 0.9, za = st.z - 1.5, zb = st.z + 1.5, xa = -st.len / 2, xb = st.len / 2;
  const ghost = st.ghost;
  const fill = ghost ? null : S.palette.steel, top = ghost ? null : S.palette.steelTop, side = ghost ? null : S.palette.steelSide;
  const O = n => (ghost ? { stroke: S.palette.diff, dash: [5, 4], alpha: 0, layer: 3, lw: 1.6 } : { stroke: S.palette.edge, lw: 0.6, n });
  const box = (x0, x1, ya, yb, z0, z1) => {
    quad([[x0, ya, z1], [x1, ya, z1], [x1, yb, z1], [x0, yb, z1]], fill, O([0, 0, 1]));
    quad([[x0, ya, z0], [x1, ya, z0], [x1, yb, z0], [x0, yb, z0]], fill, O([0, 0, -1]));
    quad([[x0, yb, z0], [x1, yb, z0], [x1, yb, z1], [x0, yb, z1]], top, O([0, 1, 0]));
    quad([[x0, ya, z0], [x0, ya, z1], [x1, ya, z1], [x1, ya, z0]], fill, O([0, -1, 0]));
    quad([[x0, ya, z0], [x0, yb, z0], [x0, yb, z1], [x0, ya, z1]], side, O([-1, 0, 0]));
    quad([[x1, ya, z0], [x1, yb, z0], [x1, yb, z1], [x1, ya, z1]], side, O([1, 0, 0]));
  };
  box(xa, xb, y0, y1, za, zb);
  box(xa - 3, xa, 0, y1, za - 1.5, zb + 1.5);
  box(xb, xb + 3, 0, y1, za - 1.5, zb + 1.5);
}

/** Draw `scene` on `canvas` from viewpoint `view` (a key of scene.views). */
export function render(canvas, S, view) {
  const dpr = window.devicePixelRatio || 1, W = canvas.clientWidth, H = canvas.clientHeight;
  if (!W || !H) return;
  canvas.width = Math.round(W * dpr);
  canvas.height = Math.round(H * dpr);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const V = S.views[view];
  const cam = camera(V.pos, V.target, V.fov, W, H);
  ctx.fillStyle = S.palette.sky;
  ctx.fillRect(0, 0, W, H);
  const g = build(S);
  const items = [];
  g.P.forEach(p => {
    if (p.n && dot(p.n, sub(V.pos, p.pts[0])) <= 0) return;
    const vs = clip(p.pts.map(q => cam.view(q)));
    if (vs.length < 3) return;
    const d = vs.reduce((t, v) => t + Math.hypot(v[0], v[1], v[2]), 0) / vs.length;
    items.push({ p, s: vs.map(v => cam.proj(v)), d });
  });
  items.sort((a, b) => {
    if (a.p.layer < 0 || b.p.layer < 0) return a.p.layer - b.p.layer;
    if ((a.p.layer <= 0) !== (b.p.layer <= 0)) return a.p.layer <= 0 ? -1 : 1;
    if ((a.p.layer === 3) !== (b.p.layer === 3)) return a.p.layer === 3 ? 1 : -1;
    return b.d - a.d;
  });
  items.forEach(it => {
    const s = it.s;
    ctx.beginPath();
    ctx.moveTo(s[0][0], s[0][1]);
    for (let i = 1; i < s.length; i++) ctx.lineTo(s[i][0], s[i][1]);
    ctx.closePath();
    if (it.p.fill && it.p.alpha !== 0) { ctx.fillStyle = it.p.fill; ctx.fill(); }
    if (it.p.stroke) {
      ctx.save(); ctx.strokeStyle = it.p.stroke; ctx.lineWidth = it.p.lw || 1; ctx.setLineDash(it.p.dash || []); ctx.stroke(); ctx.restore();
    } else if (it.p.fill) { ctx.strokeStyle = it.p.fill; ctx.lineWidth = 0.6; ctx.stroke(); }
  });
  g.L.forEach(l => {
    let a = cam.view(l.pts[0]), b = cam.view(l.pts[1]);
    if (a[2] < NEAR && b[2] < NEAR) return;
    if (a[2] < NEAR) { const t = (NEAR - a[2]) / (b[2] - a[2]); a = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), NEAR]; }
    if (b[2] < NEAR) { const t = (NEAR - b[2]) / (a[2] - b[2]); b = [b[0] + t * (a[0] - b[0]), b[1] + t * (a[1] - b[1]), NEAR]; }
    const A = cam.proj(a), B = cam.proj(b);
    ctx.save();
    ctx.strokeStyle = l.color; ctx.lineWidth = l.w || 1; ctx.setLineDash(l.dash || []);
    ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(B[0], B[1]); ctx.stroke();
    if (l.ticks) [A, B].forEach(Q => { ctx.setLineDash([]); ctx.beginPath(); ctx.moveTo(Q[0], Q[1] - 6); ctx.lineTo(Q[0], Q[1] + 6); ctx.stroke(); });
    ctx.restore();
  });
  ctx.font = `11.5px ${S.palette.mono}`;
  ctx.textAlign = "center";
  (S.ticks || []).forEach(t => {
    const v = cam.view(t.at);
    if (v[2] < NEAR) return;
    const A = cam.proj(v);
    const tw = ctx.measureText(t.t).width;
    ctx.fillStyle = "rgba(230,233,225,.9)";
    ctx.fillRect(A[0] - tw / 2 - 2, A[1] + 3, tw + 4, 14);
    ctx.fillStyle = S.palette.ink2;
    ctx.fillText(t.t, A[0], A[1] + 14);
  });
  ctx.textAlign = "left";
}

/** Screen position of a world point for a viewpoint (labels are HTML, laid over the canvas). */
export function project(S, view, W, H, p) {
  const V = S.views[view];
  const c = camera(V.pos, V.target, V.fov, W, H);
  const v = c.view(p);
  if (v[2] < NEAR) return [0, 0, -1];
  const q = c.proj(v);
  return [q[0], q[1], v[2]];
}
