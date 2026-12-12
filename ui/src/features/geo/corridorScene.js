/**
 * @module   features/geo/corridorScene
 * @layer    ui
 * @stability stable
 *
 * three.js scene for the 3D corridor: ground (satellite when available), exaggerated road ribbon, km labels,
 * severity beacons (distinct shapes per severity), and three camera modes - orbit, fly-along, drive-through.
 * Imperative on purpose: the React shell (Corridor3D.jsx) calls the returned API and receives HUD frames.
 * Terrain is flat (no elevation data); road width is exaggerated so the line is visible from the air.
 *
 * Colours are read from design tokens at creation. `dispose()` releases every GPU resource and listener.
 */
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { SEVERITIES, tokenValue } from "../charts/severity";
import { buildSatelliteGround } from "./corridorTexture";
import { labelSprite, makeFrame, ribbonGeometry } from "./corridorFrame";

const sevColor = s => new THREE.Color(tokenValue(`--sev-${s.toLowerCase()}`));

/** Beacon head per severity: shape redundancy so level is not colour alone. */
function headFor(sev, r, mat) {
  const geo = { Critical: () => new THREE.OctahedronGeometry(r * 2.4), Major: () => new THREE.ConeGeometry(r * 2.4, r * 4, 4),
    Minor: () => new THREE.BoxGeometry(r * 3.4, r * 3.4, r * 3.4) }[sev] || (() => new THREE.SphereGeometry(r * 2.2, 18, 12));
  return new THREE.Mesh(geo(), mat);
}

/**
 * @param {HTMLElement} el Container (canvas is appended).
 * @param {{alignment:number[][], bounds:number[][], pins:Array<object>}} D `/alignment` payload.
 * @param {{onPick:(pin:object)=>void, onFrame:(s:object)=>void, onTexture:(note:string)=>void, reduced:boolean}} opts
 */
export function createCorridor(el, D, { onPick, onFrame, onTexture, reduced }) {
  const W = () => Math.max(1, el.clientWidth), H = () => Math.max(1, el.clientHeight);
  const renderer = new THREE.WebGLRenderer({ antialias: true, logarithmicDepthBuffer: true })   // 12+ km scenes z-fight with a linear depth buffer;
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
  renderer.setSize(W(), H());
  el.appendChild(renderer.domElement);
  renderer.domElement.setAttribute("tabindex", "0");
  renderer.domElement.setAttribute("aria-label", "3D corridor view. Press H for keyboard help.");

  const sky = new THREE.Color(tokenValue("--surface-3"));
  const scene = new THREE.Scene();
  scene.background = sky;
  scene.fog = new THREE.Fog(sky, 4000, 60000);
  const cam = new THREE.PerspectiveCamera(50, W() / H(), 8, 200000);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x556b3a, 1.1));
  const sun = new THREE.DirectionalLight(0xffffff, 1.1);
  sun.position.set(-3000, 5000, 2000);
  scene.add(sun);

  const A = D.alignment, frame = makeFrame(A);
  const pts = A.map(a => frame.project(a[0], a[1])), chs = A.map(a => a[2]);
  const box = new THREE.Box3().setFromPoints(pts);
  const size = box.getSize(new THREE.Vector3()), ctr = box.getCenter(new THREE.Vector3());
  const span = Math.max(size.x, size.z, 800);

  // cumulative distance along the line, used to travel at constant speed and to convert distance <-> chainage
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + pts[i].distanceTo(pts[i - 1]));
  const total = cum[cum.length - 1] || 1;
  const segAt = s => { s = Math.min(total, Math.max(0, s)); let i = 1; while (i < cum.length - 1 && cum[i] < s) i++; return { i, t: (s - cum[i - 1]) / ((cum[i] - cum[i - 1]) || 1) }; };
  const posAt = s => { const { i, t } = segAt(s); return pts[i - 1].clone().lerp(pts[i], t); };
  const chAt = s => { const { i, t } = segAt(s); return chs[i - 1] + (chs[i] - chs[i - 1]) * t; };
  const sAtCh = ch => { let i = 1; while (i < chs.length - 1 && chs[i] < ch) i++; const t = (ch - chs[i - 1]) / ((chs[i] - chs[i - 1]) || 1); return cum[i - 1] + (cum[i] - cum[i - 1]) * Math.min(1, Math.max(0, t)); };

  const disposables = [];
  const keep = o => { disposables.push(o); return o; };

  const groundColor = new THREE.Color(tokenValue("--ok")).lerp(new THREE.Color(tokenValue("--ink")), 0.55);
  const ground = new THREE.Mesh(keep(new THREE.PlaneGeometry(span * 4, span * 4)), keep(new THREE.MeshLambertMaterial({ color: groundColor })));
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(ctr.x, -3, ctr.z);
  scene.add(ground);
  const grid = new THREE.GridHelper(span * 4, 40, groundColor.clone().multiplyScalar(0.8), groundColor.clone().multiplyScalar(1.15));
  grid.position.set(ctr.x, -2.5, ctr.z);
  scene.add(grid);

  const token = { cancelled: false };
  buildSatelliteGround(D, frame, token).then(r => {
    if (!r || token.cancelled) { onTexture("Plain ground: satellite imagery unavailable (offline or blocked by the tile server)."); return; }
    scene.add(r.mesh); grid.visible = false; keep(r.mesh.geometry); keep(r.mesh.material); keep(r.mesh.material.map);
    onTexture("Satellite imagery draped on flat ground.");
  });

  // road ribbon (rebuilt when the exaggeration changes) + centre line
  const st0 = { exag: 14 };
  const roadMat = keep(new THREE.MeshLambertMaterial({ color: new THREE.Color(tokenValue("--ink")).lerp(new THREE.Color(0xffffff), 0.4), side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2 }));
  const lineMat = keep(new THREE.LineBasicMaterial({ color: new THREE.Color(tokenValue("--signal")) }));
  let road = null, centre = null;
  const buildRoad = exag => {
    if (road) { scene.remove(road); road.geometry.dispose(); }
    road = new THREE.Mesh(ribbonGeometry(pts, 12 * exag), roadMat);
    scene.add(road);
    if (!centre) { centre = new THREE.Line(keep(new THREE.BufferGeometry().setFromPoints(pts.map(p => new THREE.Vector3(p.x, 0.9, p.z)))), lineMat); scene.add(centre); }
  };
  buildRoad(st0.exag);

  A.forEach((a, i) => {
    if (Math.round(a[2]) % 1000 !== 0) return;
    const s = labelSprite(`${Math.floor(a[2] / 1000)}+000`, tokenValue("--primary"), tokenValue("--on-primary"));
    s.position.set(pts[i].x, span * 0.018 + 25, pts[i].z);
    s.scale.set(span * 0.05, span * 0.0125, 1);
    scene.add(s); keep(s.material.map); keep(s.material);
  });

  // beacons: pole + shaped head, one colour per severity
  const beacons = [], hgt = span * 0.05, bw = Math.max(8, span * 0.0032);
  const poleMat = keep(new THREE.MeshLambertMaterial({ color: new THREE.Color(tokenValue("--text-2")) }));
  const sevMats = Object.fromEntries(SEVERITIES.map(s => [s, keep(new THREE.MeshLambertMaterial({ color: sevColor(s) }))]));
  const pinGeo = keep(new THREE.CylinderGeometry(bw * 0.5, bw * 0.5, hgt, 8));
  const bPos = new Map();
  const sideOffset = () => 6 * st0.exag + bw * 3;          // beacons stand beside the (exaggerated) road, not in its lane
  const place = rec => { rec.grp.position.set(rec.base.x + rec.nx * sideOffset(), 0, rec.base.z + rec.nz * sideOffset()); };
  D.pins.forEach(p => {
    const sAt = sAtCh(p.ch_m), base = posAt(sAt), ahead = posAt(sAt + 20), behind = posAt(sAt - 20);
    const tan = ahead.clone().sub(behind).setY(0).normalize();
    const grp = new THREE.Group();
    const pole = new THREE.Mesh(pinGeo, poleMat), head = headFor(p.sev, bw, sevMats[p.sev] || sevMats.Advisory);
    keep(head.geometry);
    pole.position.y = hgt / 2; head.position.y = hgt + bw * 2.4;
    grp.add(pole, head);
    const rec = { grp, base, nx: -tan.z, nz: tan.x };
    place(rec);
    [pole, head].forEach(o => { o.userData.pin = p; beacons.push(o); });
    scene.add(grp); bPos.set(p.id, rec);
  });

  const controls = new OrbitControls(cam, renderer.domElement);
  controls.enableDamping = !reduced; controls.maxPolarAngle = Math.PI / 2.02;
  const st = { view: "orbit", s: 0, speed: 60, playing: false, exag: st0.exag };
  const overview = () => { cam.position.set(ctr.x - span * 0.15, span * 0.55, ctr.z + span * 0.65); controls.target.copy(ctr); controls.update(); };
  overview();

  const nearest = ch => D.pins.reduce((b, p) => (!b || Math.abs(p.ch_m - ch) < Math.abs(b.ch_m - ch) ? p : b), null);
  const currentCh = () => {
    if (st.view !== "orbit") return chAt(st.s);
    let b = 0, d = Infinity;
    pts.forEach((p, i) => { const q = p.distanceToSquared(controls.target); if (q < d) { d = q; b = i; } });
    return chs[b];
  };

  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  let down = null;
  const onDown = e => { down = [e.clientX, e.clientY]; };
  const onUp = e => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 4) return;
    const r = renderer.domElement.getBoundingClientRect();
    mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mouse, cam);
    const hit = ray.intersectObjects(beacons.filter(o => o.parent.visible))[0];
    if (hit) onPick(hit.object.userData.pin);
  };
  renderer.domElement.addEventListener("pointerdown", onDown);
  renderer.domElement.addEventListener("pointerup", onUp);

  const keys = new Set();
  const onKeyDown = e => { keys.add(e.key.toLowerCase()); };
  const onKeyUp = e => keys.delete(e.key.toLowerCase());
  renderer.domElement.addEventListener("keydown", onKeyDown);
  renderer.domElement.addEventListener("keyup", onKeyUp);
  renderer.domElement.addEventListener("blur", () => keys.clear());

  const fwd = new THREE.Vector3(), side = new THREE.Vector3();
  const applyKeys = dt => {
    if (!keys.size) return;
    if (st.view === "orbit") {
      cam.getWorldDirection(fwd); fwd.y = 0; fwd.normalize(); side.set(-fwd.z, 0, fwd.x);
      const v = cam.position.distanceTo(controls.target) * 0.9 * dt;
      const mv = new THREE.Vector3();
      if (keys.has("w") || keys.has("arrowup")) mv.addScaledVector(fwd, v);
      if (keys.has("s") || keys.has("arrowdown")) mv.addScaledVector(fwd, -v);
      if (keys.has("d") || keys.has("arrowright")) mv.addScaledVector(side, v);
      if (keys.has("a") || keys.has("arrowleft")) mv.addScaledVector(side, -v);
      cam.position.add(mv); controls.target.add(mv);
      if (keys.has("+") || keys.has("=")) { cam.position.lerp(controls.target, Math.min(0.9, dt * 1.5)); }
      if (keys.has("-") || keys.has("_")) { cam.position.lerp(controls.target, -Math.min(0.9, dt * 1.5)); }
    } else {
      const jump = Math.max(120, st.speed * 4) * dt;
      if (keys.has("d") || keys.has("arrowright")) st.s = Math.min(total, st.s + jump);
      if (keys.has("a") || keys.has("arrowleft")) st.s = Math.max(0, st.s - jump);
    }
  };

  let raf = 0, last = performance.now(), alive = true, lastHud = 0;
  const loop = now => {
    if (!alive) return;
    raf = requestAnimationFrame(loop);
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    applyKeys(dt);
    if (st.view === "orbit") controls.update();
    else {
      if (st.playing) { st.s += st.speed * dt; if (st.s >= total) { st.s = total; st.playing = false; } }
      const p = posAt(st.s), q = posAt(st.s + (st.view === "drive" ? 60 : 200));
      if (st.view === "drive") { cam.position.set(p.x, 4, p.z); cam.lookAt(q.x, 3, q.z); }
      else { const d = q.clone().sub(p).setY(0).normalize(); cam.position.set(p.x - d.x * 220, 110, p.z - d.z * 220); cam.lookAt(q.x, 0, q.z); }
    }
    renderer.render(scene, cam);
    if (now - lastHud > 120) { lastHud = now; onFrame(state()); }
  };
  raf = requestAnimationFrame(loop);
  const ro = new ResizeObserver(() => { renderer.setSize(W(), H()); cam.aspect = W() / H(); cam.updateProjectionMatrix(); });
  ro.observe(el);

  const state = () => { const ch = currentCh(); return { view: st.view, playing: st.playing, frac: st.s / total, ch, near: nearest(ch), speed: st.speed }; };

  return {
    state,
    totalM: total, startCh: chs[0], endCh: chs[chs.length - 1],
    focus: () => renderer.domElement.focus(),
    setView(v) {
      st.view = v; controls.enabled = v === "orbit";
      if (v === "orbit") { st.playing = false; controls.target.copy(posAt(st.s)); overview(); }
      else st.playing = !reduced;                         // reduced motion: tour starts paused, user presses Play
    },
    play: v => { st.playing = v; },
    setSpeed: v => { st.speed = v; },
    seek: f => { st.s = Math.min(1, Math.max(0, f)) * total; },
    jumpToPin(p) { st.s = sAtCh(p.ch_m); if (st.view === "orbit") { const b = posAt(st.s); controls.target.copy(b); cam.position.set(b.x - 600, 380, b.z + 600); controls.update(); } },
    setExag: v => { st.exag = v; st0.exag = v; buildRoad(v); bPos.forEach(place); },
    setSev: on => { SEVERITIES.forEach(s => bPos.forEach((rec, id) => { const pin = D.pins.find(x => x.id === id); if (pin.sev === s) rec.grp.visible = !!on[s]; })); },
    reset: overview,
    dispose() {
      alive = false; token.cancelled = true; cancelAnimationFrame(raf); ro.disconnect();
      renderer.domElement.removeEventListener("pointerdown", onDown); renderer.domElement.removeEventListener("pointerup", onUp);
      renderer.domElement.removeEventListener("keydown", onKeyDown); renderer.domElement.removeEventListener("keyup", onKeyUp);
      controls.dispose();
      if (road) road.geometry.dispose();
      disposables.forEach(o => o && o.dispose && o.dispose());
      renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove();
    },
  };
}
