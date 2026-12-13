"""Corridor data of a review: computed once at import time, served compactly to the Corridor and Register screens.

@module   server.corridor
@layer    domain
@stability stable

:func:`build` runs when a review is imported (:mod:`server.showcase.import_analysis`). It reads the submission's own
documents once (:mod:`server.corridor.extract`) and the review's alignment and register (:mod:`server.corridor.geo`)
and stores ``run["corridor"]``::

    {
      "version": 1,
      "axis":     {points: [[m, lat, lon]], err: [[from_m, to_m, err_m]], from_m, to_m, source},
      "bands":    [{from_m, to_m, tcs, description, sr, ref}],              # TCS Schedule (LND-03)
      "sections": {"TCS-1": {elements: {carriageway: {mm, ref}, ...}, closes, ref}},   # TCS sheets (RPV-05/06)
      "stretches":[{kind: realignment|bypass, name, from_m, to_m, existing_from_m, existing_to_m, length_km, ref}],
      "sheets":   {"PnP": [{page, sheet_no, from_m, to_m, axis, doc_id, ref}], "RFD": [...]},   # LND-10, B7.4
      "geo":      {structure_id: [lat, lon, err_m]},                       # positions derived from chainage
      "links":    {structure_id: [observation_id, ...]},                  # ENT-06
      "near":     {structure_id: [previous_id, next_id]},                  # ENT-07
      "read":     {"bands": "TCS Sch", "sections": "TCS", "stretches": "Sch B"}   # which document each part came from
    }

Every value read from a document is a SourceRef id (``c_nnnn``) added to ``run["refs"]``, so deep links ``?src=`` work.
Observation positions are *not* part of this block: each observation carries its own ``chainage`` (set at import by
:func:`server.corridor.geo.observation_place`), the one field the Overview, the Observations list, the Line
Diagram, the map and the 3D view all read.

:func:`payload` turns a stored review into the compact response of ``GET /api/v2/reviews/<rid>/corridor``: one row
per structure with only what the Line Diagram, the map, the 3D view, the Sheet view and the Register draw, the refs
those rows cite, sign groups and counts, and the corridor projection of the caller's role lens (:mod:`server.lens`).
A review imported before this block existed (or an engine run) gets the parts that need no document reading, plus the
document-read parts of the shipped showcase - and the refs those parts cite - when it is a copy of it (same
document ids).
"""

from __future__ import annotations

import pathlib
import re
from typing import Any, Dict, List, Optional

from .. import sourceref
from . import geo

VERSION = 2

#: Structure class -> officer words (COPY_DECK REG-23 "Type and span").
CLASS_WORDS = {
    "MAJOR_BRIDGE": "Major bridge",
    "MINOR_BRIDGE": "Minor bridge",
    "CULVERT_BOX": "Box culvert",
    "CULVERT_PIPE": "Pipe culvert",
    "CANAL_SYPHON": "Canal syphon",
    "FLYOVER": "Flyover",
    "VUP": "VUP",
    "LVUP": "LVUP",
    "SVUP": "SVUP",
    "PUP": "PUP",
    "FOB": "FOB",
}
#: Lane of the Line Diagram (LND-05): 0 bridges, 1 grade separators and underpasses, 2 culverts and syphons.
LANE = {"MAJOR_BRIDGE": 0, "MINOR_BRIDGE": 0, "FLYOVER": 1, "VUP": 1, "LVUP": 1, "SVUP": 1, "PUP": 1, "FOB": 1}
PROPOSAL_WORDS = {
    "new": "New construction",
    "reconstruct": "Reconstruction",
    "widen": "Widening",
    "retain": "Retain",
    "dismantle": "Dismantle",
    "dismantle_or_abandon": "Dismantle or abandon",
    "abandoned_on_realignment/bypass": "Abandoned on realignment or bypass",
    "unknown": "Not stated",
}
#: Source columns of the Register, in the mockup's order; other documents follow.
SOURCE_ORDER = ["Sch B", "DPR", "BOQ", "PnP", "Sch A", "PPT"]
_DOC_KEYS = {"schB": "Sch B", "schA": "Sch A", "boq": "BOQ", "pnp": "PnP", "dpr": "DPR", "ppt": "PPT"}
_EMPTY_READ = {"bands": [], "sections": {}, "stretches": [], "sheets": {}, "read": {}}


class _Refs:
    """Ref allocator for corridor values (ids ``c_0001`` ..), merged into the review's ref index."""

    def __init__(self, docs: Dict[str, Dict[str, Any]], index: Dict[str, Any]):
        """Continue numbering after the ``c_`` refs already in ``index``."""
        self.docs = docs
        self.index = index
        self.n = sum(1 for k in index if k.startswith("c_"))

    def make(self, raw: Dict[str, Any]) -> str:
        """Add one ref built from an extractor source record; returns its id."""
        self.n += 1
        rid = f"c_{self.n:04d}"
        self.index[rid] = sourceref.make(raw, self.docs, rid)
        return rid


def _doc_path(d: Dict[str, Any], root: Optional[pathlib.Path]) -> Optional[pathlib.Path]:
    """File of document ``d`` under the dataset folder (by relative path, else by file name); None when absent."""
    if not root:
        return None
    rel = d.get("path_relative")
    p = root / rel if rel else None
    if p and p.is_file():
        return p
    return next((h for h in root.rglob("*") if h.is_file() and h.name == d.get("name")), None)


def _find_doc(docs: List[Dict[str, Any]], *patterns: str) -> Optional[Dict[str, Any]]:
    """First PDF document whose label or file name matches one of ``patterns`` (case-insensitive regex)."""
    for pat in patterns:
        rx = re.compile(pat, re.I)
        for d in docs:
            if d.get("kind", "pdf") == "pdf" and (rx.search(d.get("label", "")) or rx.search(d.get("name", ""))):
                return d
    return None


def _read_documents(run: Dict[str, Any], root: Optional[pathlib.Path], refs: _Refs) -> Dict[str, Any]:
    """Document-read parts (bands, sections, stretches, sheets) with refs; empty parts when a document is absent."""
    out: Dict[str, Any] = {k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in _EMPTY_READ.items()}
    try:
        import pymupdf
    except ImportError:  # the import tool needs PyMuPDF; the server never reads documents on a request
        return out
    from . import extract

    docs = run.get("documents") or []

    def open_doc(*pats: str):
        """The first matching document and its opened PDF (None when the file is absent)."""
        d = _find_doc(docs, *pats)
        p = _doc_path(d, root) if d else None
        return (d, pymupdf.open(str(p))) if p else (d, None)

    d, pdf = open_doc(r"^TCS Sch$", r"TCS Schedule")
    if pdf:
        rows = extract.tcs_bands(pdf, d["id"])
        keep = ("from_m", "to_m", "tcs", "description", "sr")
        out["bands"] = [{k: r[k] for k in keep} | {"ref": refs.make(r["src"])} for r in rows]
        out["read"]["bands"] = d["label"]
    d, pdf = open_doc(r"^TCS$", r"\bTCS\b -")
    if pdf and out["bands"]:
        secs = extract.tcs_sections(pdf, d["id"], {b["tcs"] for b in out["bands"]})
        out["sections"] = {
            k: {
                "elements": {e: {"mm": x["mm"], "ref": refs.make(x["src"])} for e, x in v["elements"].items()},
                "closes": v["closes"],
                "ref": refs.make(v["src"]),
            }
            for k, v in secs.items()
        }
        out["read"]["sections"] = d["label"]
    d, pdf = open_doc(r"^Sch B$", r"Schedule B")
    if pdf:
        out["stretches"] = [{k: v for k, v in s.items() if k != "src"} | {"ref": refs.make(s["src"])} for s in extract.realignments(pdf, d["id"])]
        out["read"]["stretches"] = d["label"]
    sets = (((r"^PnP$", r"Plan\s*&\s*Profile"), ("TRUCK LAY BYE PLAN AND PROFILE",)), ((r"^RFD$", r"Road Furniture"), ()))
    for pats, exclude in sets:
        d, pdf = open_doc(*pats)
        if pdf:
            rows = extract.sheet_coverage(pdf, d["id"], exclude)
            out["sheets"][d["label"]] = [{k: v for k, v in s.items() if k != "src"} | {"doc_id": d["id"], "ref": refs.make(s["src"])} for s in rows]
    return out


def _derived(run: Dict[str, Any]) -> Dict[str, Any]:
    """Parts that need no document reading: axis, structure positions, links and neighbours."""
    ax = geo.axis(run.get("alignment"))
    structures = run.get("structures") or []
    pos = {}
    for s in structures:
        p = geo.locate(ax, s.get("design_m"))
        if p:
            pos[s["id"]] = [p["lat"], p["lon"], p["err_m"]]
    obs = run.get("observations") or []
    return {
        "axis": ax,
        "geo": pos,
        "links": geo.links(structures, obs, [s["id"] for s in structures]),
        "near": geo.neighbours([(s["id"], s.get("design_m")) for s in structures]),
    }


def build(run: Dict[str, Any], root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """Compute ``run["corridor"]`` (and add its refs to ``run["refs"]``). Called by the importer, never per request.

    Args:
        run: The review document being imported (v2 schema).
        root: Folder of the submission's documents (``DRISHTI_DATASET_DIR``); None skips the document readers.

    Returns:
        The corridor block (also stored on ``run``).
    """
    run.setdefault("refs", {})
    refs = _Refs({d["id"]: d for d in run.get("documents") or []}, run["refs"])
    block = {"version": VERSION, **_read_documents(run, root, refs), **_derived(run)}
    run["corridor"] = block
    return block


def stored(run: Dict[str, Any]) -> Dict[str, Any]:
    """The corridor block of a review: the stored one, else one derived now (document parts borrowed when possible).

    A copy of the showcase made before the block existed borrows the showcase's document-read parts (its documents
    are the same files) together with the ``c_`` refs they cite (``borrowed_refs``), so no value is shown without
    its source; any other review gets empty document parts, which the screens show as "not read".
    """
    if (run.get("corridor") or {}).get("version") == VERSION:
        return run["corridor"]
    block: Dict[str, Any] = dict(_EMPTY_READ)
    from .. import showcase

    src = showcase.source()
    same_docs = src and [d["id"] for d in src.get("documents", [])] == [d["id"] for d in run.get("documents", [])]
    if same_docs and src.get("corridor"):
        block = {k: src["corridor"][k] for k in _EMPTY_READ}
        block["borrowed_refs"] = {k: v for k, v in (src.get("refs") or {}).items() if k.startswith("c_")}
    return {"version": VERSION, **block, **_derived(run)}


# --------------------------------------------------------------------------------------------------- payload


def label(s: Dict[str, Any]) -> str:
    """Type and span in officer words: ``"Box culvert 1 x 6 m"``, ``"Flyover 4 x 35 + 8 x 30 m"``, ``"FOB"``."""
    cls = str(s.get("class", "")).replace("X-", "")
    words = CLASS_WORDS.get(cls, cls.replace("_", " ").capitalize())
    span = ""
    m = re.search(r"(\d[\dx.+ ]*\d)\s*$", str(s.get("label") or ""))
    if m and "x" in m.group(1):
        span = " + ".join(" x ".join(p.strip() for p in part.split("x")) for part in m.group(1).split("+")) + " m"
    return f"{words} {span}".strip()


def _source_rows(s: Dict[str, Any], used: Dict[str, Any], index: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Per-document rows of one structure (Register "Sources"), in the mockup's column order; cited refs -> ``used``."""
    rows = []
    for src in s.get("sources") or []:
        ref = src.get("ref") or {}
        rid = ref.get("ref_id")
        if not rid:
            continue
        used[rid] = index.get(rid) or ref
        rows.append({"doc": ref.get("doc_label", ""), "facet": src.get("facet"), "m": src.get("chainage_m"), "ref": rid})
    order = {d: i for i, d in enumerate(SOURCE_ORDER)}
    rows.sort(key=lambda r: (order.get(r["doc"], 99), r["facet"] != "proposed"))
    return rows


def _structure(s: Dict[str, Any], block: Dict[str, Any], used: Dict[str, Any], index: Dict[str, Any]) -> Dict[str, Any]:
    """One compact structure row of the payload (short keys: what the four views and the Register draw)."""
    ag = s.get("agreement") or {}
    cls = str(s.get("class", ""))
    pos = block["geo"].get(s["id"])
    row = {
        "id": s["id"],
        "cls": cls,
        "lane": LANE.get(cls, 2),
        "label": label(s),
        "m": s.get("design_m"),
        "ex": s.get("existing_m"),
        "basis": s.get("canon_basis"),
        "prop": PROPOSAL_WORDS.get(str(s.get("proposal") or "unknown"), str(s.get("proposal") or "").replace("_", " ").capitalize()),
        "st": ag.get("state", ""),
        "al": ag.get("label", ""),
        "d": ag.get("delta_m"),
        "tier": ag.get("tier"),
        "expected": [_DOC_KEYS.get(k, k) for k in ag.get("expected") or []],
        "silent": [_DOC_KEYS.get(k, k) for k in ag.get("silent_expected") or []],
        "flags": [f.split(":")[0] for f in s.get("flags") or []],
        "src": _source_rows(s, used, index),
        "obs": block["links"].get(s["id"], []),
        "near": block["near"].get(s["id"], [None, None]),
        "geo": pos,
    }
    if s.get("design_m") is None:
        row["unplaced"] = "existing chainage with no conversion" if s.get("existing_m") else "no chainage in the documents"
    elif not pos:
        row["unplaced"] = "chainage outside the alignment file"
    return row


_PRINTED_KEY = re.compile(r"^(Sch [A-D]|DPR|PPT|BOQ)\b.*?\b[ps](\d+)(?:-\d+)?\b")


def _counts(run: Dict[str, Any]) -> Dict[str, Any]:
    """Counts by class (B8.1): rows found per source and printed totals, each printed total with its page ref."""
    sc = run.get("structure_counts") or {}
    docs = {d["label"]: d for d in run.get("documents") or []}
    printed: Dict[str, List[Dict[str, Any]]] = {}
    refs: Dict[str, Any] = {}
    for cls, cols in (sc.get("printed_totals") or {}).items():
        out = []
        for key, val in cols.items():
            m = _PRINTED_KEY.match(key)
            ref_id = None
            if m and m.group(1) in docs:
                d = docs[m.group(1)]
                ref_id = f"t_{cls}_{len(refs) + 1}"
                raw: Dict[str, Any] = {"doc_id": d["id"], "page": int(m.group(2)), "quote": f"{key}: {val}"}
                if d.get("kind") == "pptx":
                    raw["locator"] = {"slide": int(m.group(2))}
                refs[ref_id] = sourceref.make(raw, {d["id"]: d}, ref_id) | {"evidence_line": "Count as printed on the cited page."}
            out.append({"source": key, "n": val, "ref": ref_id})
        printed[cls] = out
    return {"rows_found": sc.get("rows_found_in_register") or {}, "printed": printed, "refs": refs}


def _signs(run: Dict[str, Any], used: Dict[str, Any]) -> Dict[str, Any]:
    """Sign groups (B8.3) and located signs (Line Diagram track) with ref ids only."""
    sg = run.get("signs") or {}

    def cell(c: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """``{n, ref}`` of one count cell (its ref recorded in ``used``)."""
        if not c:
            return None
        ref = c.get("ref") or {}
        if ref.get("ref_id"):
            used[ref["ref_id"]] = ref
        return {"n": c.get("n"), "ref": ref.get("ref_id")}

    rows = [
        {"type": r.get("sign_type", ""), "schC": cell(r.get("schC")), "boq": cell(r.get("boq_sign_boards")), "state": r.get("state", "")}
        for r in sg.get("per_type_comparison") or []
    ]
    cats = [{"type": k, "schC": cell(v.get("schC")), "boq": cell(v.get("boq_sign_boards"))} for k, v in (sg.get("counts_by_category") or {}).items()]
    rules = []
    for r in sg.get("rule_checks") or []:
        for ref in r.get("refs") or []:
            used[ref["ref_id"]] = ref
        rules.append({k: r.get(k) for k in ("rule", "given", "applicable", "state", "basis")} | {"refs": [x["ref_id"] for x in r.get("refs") or []]})
    located = []
    for x in sg.get("located_signs") or []:
        ref = x.get("ref") or {}
        if ref.get("ref_id") and x.get("design_m_approx") is not None:
            used[ref["ref_id"]] = ref
            located.append([x["design_m_approx"], x.get("sign", ""), ref["ref_id"], x.get("err_m_est")])
    detected = {k: v.get("n") for k, v in (sg.get("rfd_detected_token_counts") or {}).items()}
    return {"rows": rows, "categories": cats, "rules": rules, "located": located, "located_note": sg.get("located_signs_note", ""), "detected": detected}


def payload(run: Dict[str, Any], lens: Dict[str, Any], block: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Compact response of ``GET /api/v2/reviews/<rid>/corridor`` (also read by the Register).

    Args:
        run: Stored review (v2 view, see :func:`server.reviews.adapt`).
        lens: Corridor projection of the caller's role lens (:func:`server.lens.corridor`).
        block: The corridor block when the caller already has it (else :func:`stored`).

    Returns:
        ``{extent, axis, bands, sections, stretches, sheets, read, structures, crosswalk, counts, signs, refs,
        lens, documents_used, withheld}``.
    """
    block = block or stored(run)
    index = {**(block.get("borrowed_refs") or {}), **(run.get("refs") or {})}
    used: Dict[str, Any] = {}
    structures = [_structure(s, block, used, index) for s in run.get("structures") or []]
    for part in ("bands", "stretches"):
        for r in block.get(part) or []:
            used[r["ref"]] = index.get(r["ref"])
    for sec in (block.get("sections") or {}).values():
        used[sec["ref"]] = index.get(sec["ref"])
        for e in sec["elements"].values():
            used[e["ref"]] = index.get(e["ref"])
    for rows in (block.get("sheets") or {}).values():
        for r in rows:
            used[r["ref"]] = index.get(r["ref"])
    counts = _counts(run)
    signs = _signs(run, used)
    cw = run.get("crosswalk") or {}
    for ref in cw.get("source_refs") or []:
        used[ref["ref_id"]] = ref
    used.update(counts.pop("refs"))
    ax = block.get("axis")
    ends = [s["m"] for s in structures if s["m"] is not None]
    ends += [v for b in block.get("bands") or [] for v in (b["from_m"], b["to_m"])]
    ends += [ax["from_m"], ax["to_m"]] if ax else []
    extent = {"from_m": min(ends), "to_m": max(ends)} if ends else None
    return {
        "version": VERSION,
        "extent": extent,
        "axis": ax,
        "bands": block.get("bands") or [],
        "sections": block.get("sections") or {},
        "stretches": block.get("stretches") or [],
        "sheets": block.get("sheets") or {},
        "read": block.get("read") or {},
        "structures": structures,
        "crosswalk": {
            "knots": cw.get("knots_existing_to_design_m") or [],
            "method": cw.get("method", ""),
            "not_mapped": cw.get("not_mapped", ""),
            "refs": [r["ref_id"] for r in cw.get("source_refs") or []],
        },
        "counts": counts,
        "signs": signs,
        "refs": {k: v for k, v in used.items() if v},
        "documents_used": sorted({r["doc"] for s in structures for r in s["src"]}),
        "withheld": sum(1 for s in run.get("structures") or [] if not s.get("sources")),
        "lens": lens,
    }
