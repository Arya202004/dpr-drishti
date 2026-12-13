/**
 * @module   features/corridor/scene3d
 * @layer    ui
 * @stability stable
 *
 * Builds the 3D view's scene from the corridor payload: what the documents say the proposed road is, between
 * `centre - half` and `centre + half` metres of design chainage (COPY_DECK B7.3; VIZ_SPEC 7: never fake).
 *
 *   buildScene({data, ix, centre, half, sel, palette}) -> {scene, anchors, notes, sections, inWindow}
 *
 * - Road: one segment per TCS band in the window; its elements (carriageway, median with crash barrier, paved and
 *   earthen shoulders, footpath-cum-drain) take the widths printed on that band's TCS sheet. An element the sheet
 *   does not state is left out and listed in `notes` (RPV-08); PROW is drawn as dashed lines.
 * - Heights are schematic and say so: 1.5 m for "embankment <= 3 m", 3.5 m for "> 3 m", 0.3 m in cutting.
 * - Structures at their design chainage; a document that places a structure elsewhere adds a dashed ghost there
 *   with a dimension line (the "position in another source" of mockup 08).
 * - Anchors: world points for the HTML callouts (structures, ghosts, section change, PROW, formation, observations).
 */
import { chainageShort } from "../../app/format";
import { inWindow } from "./model";

const PART_KEYS = [
  ["footpath_drain", "Footpath-cum-drain", "footpath"],
  ["earthen_shoulder", "Earthen shoulder", "earthen"],
  ["paved_shoulder", "Paved shoulder", "paved"],
  ["carriageway", "Carriageway", "carriageway"],
];
const OPENING = { CULVERT_BOX: 2.0, CULVERT_PIPE: 1.2, CANAL_SYPHON: 2.0, VUP: 5.5, LVUP: 4.0, SVUP: 4.0, PUP: 3.0 };

/** Section elements of a TCS type in metres, and what is not stated. */
export function sectionParts(sec) {
  const el = (sec && sec.elements) || {};
  const mm = k => (el[k] ? el[k].mm / 1000 : null);
  const missing = [];
  const half = [];
  PART_KEYS.forEach(([k, label, cls]) => {
    if (mm(k)) half.push({ key: k, w: mm(k), label, kind: cls, ref: el[k].ref });
    else if (k !== "footpath_drain") missing.push(label);
  });
  const median = mm("median");
  if (!median) missing.push("Median");
  return { half, median, medianRef: el.median?.ref, prow: mm("prow"), prowRef: el.prow?.ref, formation: mm("formation"), formationRef: el.formation?.ref, sideRoad: mm("side_road"), missing };
}

const heightOf = desc => (/cutting/i.test(desc || "") ? 0.3 : />\s*3\s*m/i.test(desc || "") ? 3.5 : 1.5);

/**
 * Build the 3D scene of the window [centre - half, centre + half] from the corridor payload.
 * @param {{data: object, ix: object, centre: number, half: number, sel?: string, palette: object}} args
 * @returns {{scene: object, anchors: object[], sections: string[], inWindow: object[], current: object|null, notes: string[]}}
 */
export function buildScene({ data, ix, centre, half, sel, palette }) {
  const z0 = -half, z1 = half;
  const a = centre - half, b = centre + half;
  const segs = [];
  const notes = new Set();
  const shown = [];
  (data.bands || []).filter(r => r.to_m > a && r.from_m < b).forEach(r => {
    const sec = data.sections?.[r.tcs];
    const p = sectionParts(sec);
    shown.push(r.tcs);
    p.missing.forEach(m => notes.add(`${r.tcs}: ${m.toLowerCase()} not stated`));
    const cw = p.half.find(x => x.key === "carriageway");
    if (!cw) return;
    const outer = [...p.half].reverse();
    const parts = [
      ...p.half.map(x => ({ w: x.w, fill: palette[x.kind], kind: x.kind })),
      ...(p.median ? [{ w: p.median, fill: palette.median, kind: "median", barrier: p.median >= 1.2 ? 0.61 : 0 }] : []),
      ...outer.map(x => ({ w: x.w, fill: palette[x.kind], kind: x.kind })),
    ];
    const total = parts.reduce((t, x) => t + x.w, 0);
    segs.push({ z0: Math.max(r.from_m, a) - centre, z1: Math.min(r.to_m, b) - centre, h: heightOf(r.description), parts, total, prow: p.prow, band: r, sec: p });
  });
  const hAt = z => (segs.find(s => s.z0 <= z && z <= s.z1) || segs[0] || { h: 1.5 }).h;
  const halfAt = z => (segs.find(s => s.z0 <= z && z <= s.z1) || segs[0] || { total: 20 }).total / 2;
  const prowAt = z => (segs.find(s => s.z0 <= z && z <= s.z1) || segs[0] || {}).prow || 30;

  const structures = [];
  const water = [];
  const zdims = [];
  const anchors = [];
  const win = inWindow(ix.placed, a, b);
  win.forEach(s => {
    const z = s.m - centre;
    const h = hAt(z);
    const add = (zz, ghost) => {
      if (s.cls === "FOB") structures.push({ kind: "fob", z: zz, base: h, clear: 5.5, len: prowAt(zz), ghost });
      else if (OPENING[s.cls]) structures.push({ kind: "opening", z: zz, h, half: halfAt(zz), size: OPENING[s.cls], ghost });
      else structures.push({ kind: "deck", z: zz, h, half: halfAt(zz), len: 12, ghost });
    };
    add(z, false);
    if (s.cls === "CANAL_SYPHON" || s.lane === 0) water.push({ z, w: 6 });
    anchors.push({ id: s.id, type: "structure", s, at: [s.cls === "FOB" ? 0 : -halfAt(z) - 2 * h, s.cls === "FOB" ? h + 6.4 : h, z], selected: s.id === sel });
    s.src.forEach(x => {
      if (x.facet !== "proposed" || x.m == null || Math.abs(x.m - s.m) <= 2) return;
      const gz = x.m - centre;
      if (gz < z0 || gz > z1) return;
      add(gz, true);
      zdims.push({ x: halfAt(z) + 3, y: h + 0.1, za: Math.min(z, gz), zb: Math.max(z, gz) });
      anchors.push({ id: `${s.id}:${x.ref}`, type: "ghost", s, src: x, at: [s.cls === "FOB" ? -prowAt(gz) / 2 : -halfAt(gz), h + (s.cls === "FOB" ? 6.4 : 0.5), gz] });
    });
  });
  const changes = [];
  segs.forEach((sg, i) => {
    if (i && sg.band.tcs !== segs[i - 1].band.tcs) {
      changes.push({ z: sg.z0, half: sg.total / 2, h: sg.h });
      anchors.push({ id: `chg${sg.band.ref}`, type: "change", from: segs[i - 1].band, to: sg.band, at: [-sg.total / 2, sg.h, sg.z0] });
    }
  });
  const cs = segs.find(s => s.z0 <= 0 && 0 <= s.z1) || segs[0];
  if (cs) {
    if (cs.prow) anchors.push({ id: "prow", type: "prow", seg: cs, at: [cs.prow / 2, 0, Math.min(cs.z1, 60)] });
    anchors.push({ id: "formation", type: "formation", seg: cs, at: [cs.total / 2, cs.h, Math.max(cs.z0, -60)] });
  }
  const ticks = [];
  for (let m = Math.ceil(a / 100) * 100; m <= b; m += 100) ticks.push({ at: [-halfAt(m - centre) - 1, hAt(m - centre) + 0.1, m - centre], t: chainageShort(m) });
  const H = cs ? cs.h : 1.5;
  const views = {
    oblique: { pos: [half * 0.3, half * 0.3, -half * 0.72], target: [0, 0, half * 0.02], fov: 38 },
    driver: { pos: [-5.25, H + 1.2, -Math.min(half, 250) * 0.5], target: [-5.25, H + 1.0, half], fov: 55 },
    overhead: { pos: [0, half * 1.6, -half * 0.05], target: [0, 0, 0], fov: 50 },
    section: { pos: [0, H + 3, -45], target: [0, H, 0], fov: 46 },
  };
  return {
    scene: { z0, z1, segments: segs, structures, water, zdims, changes, ticks, views, palette },
    anchors,
    notes: [...notes],
    sections: [...new Set(shown)],
    inWindow: win,
    current: cs ? cs.band : null,
  };
}
