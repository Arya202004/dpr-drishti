"""Per-document analysis orchestrator (outline, facts, codes, formulae) with a disk cache.

@module    server.intel.analyze
@layer     intel
@stability stable

Input: an ingested ``doc``. Output: ``{outline, facts, codes, formulae[, rules, tables, catalogue]}``. The
analysis is deterministic for a given file, hence cached by document id.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional

import re, collections
from .structure import build_outline, chapter_of
from .params import collect_facts, LEXMAP, canonical_key
from .codes import extract_codes, summarize_codes
from .norms import boilerplate, extract_rules, extract_formulae, code_catalogue, standard_tables


def analyze_doc(
    doc: Dict[str, Any], rules: bool = False, progress: Optional[Callable[..., None]] = None
) -> Dict[str, Any]:
    """Derive outline, facts, citations and formulae for one document.

    Args:
        doc: Ingested document.
        rules: Also mine normative rules, standards tables and the code catalogue (used for reference
            documents).
        progress: Called after the structure step.

    Returns:
        Analysis dict.
    """
    boilerplate(doc)
    out = {"outline": build_outline(doc)}
    if progress:
        progress("structure")
    out["facts"] = collect_facts(doc, out["outline"])
    out["codes"] = extract_codes(doc)
    out["formulae"] = extract_formulae(doc)
    if rules:
        out["rules"] = extract_rules(doc, out["outline"])
        out["tables"] = standard_tables(doc, out["outline"])
        out["catalogue"] = code_catalogue(doc)
    return out


def content_mix(doc: Dict[str, Any]) -> Dict[str, int]:
    """Count pages by content type (drawing, scanned, figure, table, office, text).

    Args:
        doc: Ingested document.

    Returns:
        Page count per content type.
    """
    c = collections.Counter()
    for p in doc["pages"]:
        v = p.get("visual", {}) or {}
        if "drawing-sheet" in p["flags"]:
            c["drawing"] += 1
        elif "ocr" in p["flags"] or "image-only" in p["flags"]:
            c["scanned"] += 1
        elif v.get("figures"):
            c["figure"] += 1
        elif p.get("tables"):
            c["table"] += 1
        elif "sheet" in p["flags"] or "slide" in p["flags"]:
            c["office"] += 1
        else:
            c["text"] += 1
    return dict(c)


KEYWORD_KEYS = [
    ("gradient", "max_gradient"),
    ("super", "max_superelevation"),
    ("camber", "camber"),
    ("cbr", "subgrade_cbr"),
    ("radius", "min_radius"),
    ("design speed", "design_speed"),
    ("right of way", "row_width"),
    ("vertical clearance", "vertical_clearance"),
    ("design life", "design_life"),
    ("median", "median_width"),
    ("shoulder", "paved_shoulder"),
    ("carriageway", "carriageway_width"),
    ("side slope", "embankment_slope"),
]


def key_for_rule(r: Dict[str, Any]) -> Optional[str]:
    """Map a normative rule to a lexicon parameter key by keyword, or None.

    Args:
        r: Rule with subject and text.

    Returns:
        Lexicon key.
    """
    s = (r["subject"] + " " + r["text"][:90]).lower()
    for kw, key in KEYWORD_KEYS:
        if kw in s:
            return key
    return canonical_key(r["subject"])


def visual_dna(doc: Dict[str, Any], outline: Dict[str, Any]) -> Dict[str, Any]:
    """Summarise the visual make-up of a document per chapter (figures, drawings, tables).

    Args:
        doc: Ingested document.
        outline: Document outline.

    Returns:
        Per-chapter visual counts.
    """
    per = {}
    for p in doc["pages"]:
        ch = chapter_of(outline, p["n"])
        k = ch["num"] if ch else "0"
        d = per.setdefault(
            k,
            {
                "chapter": k,
                "title": ch["title"] if ch else "Front matter",
                "pages": 0,
                "figures": 0,
                "tables": 0,
                "scanned": 0,
            },
        )
        d["pages"] += 1
        d["figures"] += len((p.get("visual") or {}).get("figures", [])) + (
            1 if (p.get("visual") or {}).get("images") and not (p.get("visual") or {}).get("figures") else 0
        )
        d["tables"] += len(p.get("tables", []))
        d["scanned"] += 1 if "ocr" in p["flags"] else 0
    return sorted(per.values(), key=lambda d: [int(x) if x.isdigit() else 0 for x in [d["chapter"]]])


def analyze_cached(doc: Dict[str, Any], rules: bool = False) -> Dict[str, Any]:
    """Disk-cached :func:`analyze_doc` (analysis is deterministic for a given file).

    Args:
        doc: Ingested document.
        rules: See analyze_doc.

    Returns:
        Analysis dict.
    """
    import json, gzip
    from .. import config

    f = config.STORE / "cache" / f"an_{doc['id']}_{int(rules)}_v3.json.gz"
    if f.exists():
        try:
            with gzip.open(f, "rt", encoding="utf8") as h:
                return json.load(h)
        except Exception:
            pass
    a = analyze_doc(doc, rules=rules)
    try:
        with gzip.open(f, "wt", encoding="utf8") as h:
            json.dump(a, h, default=float)
    except Exception:
        pass
    return a
