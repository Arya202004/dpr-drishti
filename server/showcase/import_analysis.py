"""Import the analyst-verified NH-753B analysis as the pinned, read-only showcase review (v2 schema).

@module   server.showcase.import_analysis
@layer    api
@stability stable

Usage::

    python -m server.showcase.import_analysis <FINAL_ANALYSIS.json> [--alignment alignment_nh753b.geojson]
                                                [--out server/showcase/nh753b.json] [--install]

The input is ``analysis/FINAL_ANALYSIS.json`` (the verified consolidation). The output is one review document in the
v2 schema (see ``ui/src/README_V2.md`` and :mod:`server.reviews`):

* ``observations`` - one per finding, with the system grade and its basis (``grade``), the requirement, the action
  asked of the consultant, legacy ids (RS-nn / DAC-nn) and every evidence item as a :mod:`server.sourceref` ref
  carrying an ``evidence_label`` (what the value is and where it sits, from the analyst-curated
  ``evidence_labels.json`` next to the analysis, else the rule in :func:`evidence_label`), and ``chainage``: the one
  design location the observation names and a cited quote states (:func:`server.corridor.geo.observation_place`),
  else None ("Not placed");
* ``checked_and_ok`` / ``not_checked`` - coverage, kept apart from defects (GLO-60 .. GLO-64);
* ``structures``, ``structure_counts``, ``signs``, ``crosswalk`` - the register, with every source normalised to a ref;
* ``alignment`` - the corridor GeoJSON;
* ``corridor`` - section bands, section widths, realignments, drawing-sheet coverage, positions and links, read once
  from the dataset documents by :func:`server.corridor.build` (Corridor and Register screens);
* ``project`` and ``facts`` - each fact with its refs (R-SRC);
* ``method`` - "analyst-verified review": who, when, steps and limits. The language model never regenerates it.

Counts are **not** stored: every count shown by the API is computed from these lists at request time, and the tests
compare the computed counts with ``summary`` in the input file.

No source document is copied: refs point at document ids whose files are read from ``DRISHTI_DATASET_DIR``.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

from .. import corridor, dataset, fmt, sourceref
from ..corridor import geo

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "nh753b.json"
SHOWCASE_ID = "753b2026a1"
SCHEMA = "v2"
VERSION = 3

#: Keywords that place an observation in the environment volume (Joint Advisor scope; ROLES_AND_TRAIL R5).
_ENV = re.compile(r"\b(forest|wildlife|sanctuary|tree|trees|felling|environment\w*|plantation|CRZ|EC|clearance)\b", re.I)

#: Agreement states of the register with their officer wording (COPY_DECK A2.6).
AGREEMENT_LABELS = {
    "ALL_AGREE": "All sources agree",
    "CH_DIFFERS": "Chainage differs by {delta} m",
    "TYPE_DIFFERS": "Type differs",
    "SIZE_DIFFERS": "Size differs",
    "ONE_SOURCE": "Listed in one source only",
    "PARTIAL": "{n} of {m} sources",
    "NOT_COMPARABLE": "Cannot compare",
    "EXISTING_ONLY": "Existing structure only",
}


#: Analyst-curated evidence labels, keyed ``"<finding id>#<1-based evidence index>"`` (B2).
LABELS_FILE = "evidence_labels.json"

#: Document short name -> the words a label uses for it.
_DOC_WORDS = {"PPT": "presentation", "Curve Rpt": "Curve Report", "Pavement": "pavement report", "Traffic": "traffic report"}
_NUMERIC = re.compile(r"^[\d\s.,+%/:x()-]*$")


class _Refs:
    """Allocates ref ids and keeps the review-level ref index."""

    def __init__(self, docs: Dict[str, Dict[str, Any]]) -> None:
        """Start an empty index over the review's documents (by id)."""
        self.docs = docs
        self.index: Dict[str, Dict[str, Any]] = {}

    def make(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Normalise one source record into a ref with the next ``r_nnnn`` id and add it to the index."""
        rid = f"r_{len(self.index) + 1:04d}"
        ref = sourceref.make(raw, self.docs, rid)
        self.index[rid] = ref
        return ref

    def walk(self, obj: Any) -> Any:
        """Replace every source record (a dict with ``doc_id`` and a quote or locator) by a normalised ref."""
        if isinstance(obj, list):
            return [self.walk(x) for x in obj]
        if isinstance(obj, dict):
            if "doc_id" in obj and ("quote" in obj or "locator" in obj or "page" in obj):
                return self.make(obj)
            return {k: self.walk(v) for k, v in obj.items()}
        return obj


def evidence_label(e: Dict[str, Any]) -> str:
    """Rule-based label of one evidence item when the curated map has none: the analyst's value words (when they
    are words, not only figures) and where the value sits (sheet, slide or document).

    Args:
        e: Evidence record of FINAL_ANALYSIS.json (``value``, ``doc_label``, ``locator``, ``page``).

    Returns:
        A short label such as ``"Forest land, Forest-LA sheet"`` or ``"Value as printed, DPR"``; never only figures.
    """
    words = re.sub(r"[\d.,]+\s*(ha|sqm|m|km|cr|crore|%)?\b", "", str(e.get("value") or ""), flags=re.I)
    words = re.sub(r"\s+", " ", re.sub(r"[;:=()+/]", " ", words)).strip(" -,")
    head = words[:1].upper() + words[1:40] if len(words) >= 4 and not _NUMERIC.match(words) else "Value as printed"
    loc = e.get("locator") or {}
    doc = _DOC_WORDS.get(e.get("doc_label", ""), e.get("doc_label", "") or "document")
    where = f"{loc['sheet'].strip()} sheet" if loc.get("sheet") else f"slide {loc['slide']}" if loc.get("slide") else doc
    return f"{head}, {where}"


def load_labels(analysis: pathlib.Path) -> Dict[str, str]:
    """The curated label map next to ``analysis`` (empty when absent)."""
    p = analysis.with_name(LABELS_FILE)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _documents(fa: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Document list of the review (no file is copied; ``path_relative`` points into the dataset)."""
    out = []
    for d in fa["documents"]:
        out.append(
            {
                "id": d["id"],
                "label": d["label"],
                "name": d["name"],
                "category": d.get("category", ""),
                "kind": dataset.kind_of(d["name"]),
                "pages": d.get("pages"),
                "path_relative": d.get("path_relative", ""),
                "source": "dataset",
            }
        )
    return out


def _volumes(f: Dict[str, Any]) -> List[str]:
    """Volumes an observation belongs to (``environment`` for forest, wildlife and clearance subjects)."""
    text = " ".join([f.get("title", ""), f.get("description", ""), (f.get("requirement") or {}).get("text", "")])
    vols = []
    if _ENV.search(text):
        vols.append("environment")
    return vols


def _observation(f: Dict[str, Any], refs: _Refs, labels: Dict[str, str], extent: Tuple[int, int]) -> Dict[str, Any]:
    """One finding as a v2 observation: grade, requirement, action, labelled evidence refs and its placement.

    Args:
        f: Finding of FINAL_ANALYSIS.json.
        refs: Ref allocator of the review.
        labels: Curated evidence labels (``"F-01#1"`` -> label).
        extent: Design chainage extent ``(from_m, to_m)`` of the project.
    """
    sev = f.get("severity") or {}
    ev_refs = []
    for i, e in enumerate(f.get("evidence", []), 1):
        r = refs.make(e)
        if e.get("from"):
            r["origin"] = e["from"]
        r["evidence_label"] = labels.get(f"{f['id']}#{i}") or evidence_label(e)
        ev_refs.append(r)
    obs = {
        "id": f["id"],
        "title": f["title"],
        "category": f["category"],
        "kind": f.get("kind", ""),
        "description": f.get("description", ""),
        "grade": {
            "system": sev.get("grade"),
            "basis": sev.get("basis", ""),
            "consequence_class": sev.get("consequence_class", ""),
            "magnitude": sev.get("magnitude", ""),
            "why": sev.get("why_this_grade", ""),
            "stage": "Appraisal" if "apprais" in str(sev.get("stage", "")).lower() else sev.get("stage", "Appraisal"),
            "materiality": sev.get("materiality", ""),
            "rules": "Graded by the analyst review against the draft grading rules (SEVERITY_FRAMEWORK); not NHAI policy.",
        },
        "requirement": f.get("requirement") or {},
        "action": f.get("action", ""),
        "legacy_ids": [o["id"] for o in f.get("origins", []) if o.get("id")],
        "origins": f.get("origins", []),
        "refs": ev_refs,
        "evidence_category": "Quote found on the cited page." if f.get("all_quotes_verified") else "Quote not matched on every cited page.",
        "volumes": _volumes(f),
        "source": "analyst",
        "language_model": False,
    }
    obs["chainage"] = geo.observation_place(obs, *extent)
    return obs


def _facts(fa: Dict[str, Any], refs: _Refs) -> List[Dict[str, Any]]:
    """Project facts, each with its source ref (no source = not shown as fact)."""
    p = fa["project"]
    by_value = {r.get("value"): r for r in p.get("source_refs", [])}
    out: List[Dict[str, Any]] = []

    def add(key: str, label: str, value: str, raw: Any) -> None:
        """Append one fact when its source record exists."""
        if raw is None:
            return
        out.append({"key": key, "label": label, "value": value, "refs": [refs.make(raw)]})

    ext = p.get("extent") or {}
    d0, _, d1 = str(ext.get("design", "")).partition(" to ")
    e0, _, e1 = str(ext.get("existing", "")).partition(" to ")
    add("design_extent", "Design chainage", f"Km {d0} to Km {d1}", by_value.get("design extent"))
    add("existing_extent", "Existing chainage", f"Km {e0} to Km {e1} (existing)", by_value.get("existing extent"))
    length = (p.get("length") or {}).get("design_km")
    add("design_length", "Length (design)", f"{length:.3f} km" if length else "", by_value.get("56.230 km"))
    civil = p.get("civil_cost_cr")
    add("civil_cost", "Civil construction cost", fmt.crore(civil), by_value.get("civil cost"))
    add("total_project_cost", "Total project cost", fmt.crore(p.get("total_project_cost_cr")), by_value.get("total project cost"))
    if civil and by_value.get("civil cost"):
        civ_ref = out[[f["key"] for f in out].index("civil_cost")]["refs"][0]
        out.append(
            {
                "key": "materiality",
                "label": "Materiality level",
                "value": f"{fmt.crore(round(civil / 100, 2))} (1% of civil construction cost)",
                "refs": [
                    refs.make(
                        {
                            "doc_id": civ_ref["doc_id"],
                            "kind": "derived",
                            "locator": civ_ref["locator"],
                            "quote": civ_ref["quote"],
                            "value": "1% of civil construction cost",
                        }
                    )
                ],
            }
        )
        out[-1]["refs"][0].update({"kind": "derived", "derived_from": civ_ref["label"], "inputs": [civ_ref["ref_id"]]})
        out[-1]["refs"][0].update(sourceref.label_for(out[-1]["refs"][0]))
    return out


def _extent(p: Dict[str, Any]) -> Tuple[int, int]:
    """Design chainage extent of the project in metres (``"116+670 to 172+900"``)."""
    ends = [dataset.chainage_m(x) for x in str((p.get("extent") or {}).get("design", "")).split(" to ")]
    return (ends[0], ends[1]) if len(ends) == 2 and None not in ends else (0, 10**7)


def _structures(fa: Dict[str, Any], refs: _Refs) -> List[Dict[str, Any]]:
    """Register structures with every source normalised to a ref and the agreement in officer words."""
    out = []
    for s in fa["structures"]:
        s2 = refs.walk(s)
        ag = s2.get("agreement") or {}
        st = ag.get("state", "")
        n_present = len(ag.get("sources_present") or [])
        n_exp = len(ag.get("expected") or [])
        ag["label"] = AGREEMENT_LABELS.get(st, st.replace("_", " ").capitalize()).format(
            delta=ag.get("delta_m", ""), n=n_present, m=n_exp
        )
        out.append(s2)
    return out


def build(fa: Dict[str, Any], alignment: Any = None, root: Optional[pathlib.Path] = None, labels: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Turn FINAL_ANALYSIS.json into the v2 showcase review document (nothing is written).

    Args:
        fa: FINAL_ANALYSIS.json.
        alignment: Corridor GeoJSON, or None.
        root: Dataset folder; when given, the corridor readers read the cited documents once (:mod:`server.corridor`).
        labels: Curated evidence labels (:func:`load_labels`); missing ids fall back to :func:`evidence_label`.
    """
    documents = _documents(fa)
    refs = _Refs({d["id"]: d for d in documents})
    p = fa["project"]
    extent = _extent(p)
    observations = [_observation(f, refs, labels or {}, extent) for f in fa["findings"]]
    coverage_ok = [{"id": f"OK-{i + 1:02d}", "text": c["text"], "from": c.get("from", "")} for i, c in enumerate(fa.get("checked_and_ok", []))]
    not_checked = [{"id": f"NC-{i + 1:02d}", "text": c["text"], "from": c.get("from", "")} for i, c in enumerate(fa.get("not_checked", []))]
    run: Dict[str, Any] = {
        "id": SHOWCASE_ID,
        "schema": SCHEMA,
        "showcase_version": VERSION,
        "pinned": True,
        "showcase": True,
        "source": "analyst",
        "title": "NH-753B GJ/MH Border - Sagbara - Dediapada - Netrang - Draft DPR R1",
        "short_title": "NH-753B Sagbara-Netrang - Draft DPR R1",
        "showcase_title": "NH-753B Sagbara-Netrang - Draft DPR R1",
        "created": fa["method"].get("date", ""),
        "stage": "DPR",
        "draft_final": "draft",
        "stage_label": "Draft DPR",
        "revision": "R1",
        "graded_for": "Appraisal",
        "project": {
            "name": p.get("name", ""),
            "nh": p.get("nh", ""),
            "extent": p.get("extent"),
            "length": p.get("length"),
            "civil_cost_cr": p.get("civil_cost_cr"),
            "total_project_cost_cr": p.get("total_project_cost_cr"),
            "materiality_cr": round(p["civil_cost_cr"] / 100, 2) if p.get("civil_cost_cr") else None,
        },
        "facts": _facts(fa, refs),
        "documents": documents,
        "observations": observations,
        "rejected": fa.get("rejected", []),
        "checked_and_ok": coverage_ok,
        "not_checked": not_checked,
        "structures": _structures(fa, refs),
        "structure_counts": fa.get("structure_counts", {}),
        "signs": refs.walk(fa.get("signs", {})),
        "crosswalk": refs.walk(fa.get("crosswalk", {})),
        "alignment": alignment,
        "method": {
            "kind": "analyst-verified review",
            "note": "This review was prepared by an analyst who re-read every cited page, cell and slide and verified "
            "each quote. The checks did not run on this submission and the language model was not used.",
            **{k: fa["method"].get(k) for k in ("who", "date", "dataset", "verification_steps", "limits", "quote_policy")},
        },
        "refs": refs.index,
        "workflow": None,  # created on install (and on every evaluator copy) by server.reviews.init_workflow
        "trail": [],
    }
    corridor.build(run, root)
    return run


def main(argv: List[str] | None = None) -> int:
    """Command-line entry point (see module docstring)."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("analysis", help="path to FINAL_ANALYSIS.json")
    ap.add_argument("--alignment", help="alignment GeoJSON (default: alignment_nh753b.geojson next to the analysis)")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output review JSON (default: server/showcase/nh753b.json)")
    ap.add_argument("--install", action="store_true", help="also install it into the store now")
    a = ap.parse_args(argv)
    src = pathlib.Path(a.analysis)
    fa = json.loads(src.read_text(encoding="utf-8"))
    al_path = pathlib.Path(a.alignment) if a.alignment else src.with_name("alignment_nh753b.geojson")
    alignment = json.loads(al_path.read_text(encoding="utf-8")) if al_path.exists() else None
    run = build(fa, alignment, dataset.root(), load_labels(src))
    bad = [r["ref_id"] for r in run["refs"].values() if sourceref.resolvable(r) and r["kind"] != "derived"]
    out = pathlib.Path(a.out)
    out.write_text(json.dumps(run, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(
        f"wrote {out} - {len(run['observations'])} observations, {len(run['structures'])} structures, "
        f"{len(run['refs'])} refs ({len(bad)} without a page or cell locator), alignment {'yes' if alignment else 'no'}"
    )
    if a.install:
        from . import install

        print("installed:", install())
    return 0


if __name__ == "__main__":
    sys.exit(main())
