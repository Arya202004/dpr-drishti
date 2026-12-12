"""The list of defects planted in the sample project (the ground truth for the sample benchmark).

@module   server.demo.ground_truth
@layer    api
@stability stable

:func:`planted_defects` is called by :mod:`server.demo.make_demo` and serialised to ``ground_truth.json``.
Each record says what was planted, where, what a careful reviewer would rate it, and how
:mod:`server.demo.score` recognises that the review found it (``detect``).

``core`` marks the original eleven defects (the historical "11 of 11" figure). The others were added with the
richer BOQ and drawing files. Three defects are *known misses*: the engine is not expected to find them
today, and they stay in the list so that the benchmark does not flatter the tool.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


def _d(id_: str, title: str, kind: str, docs: List[Dict[str, Any]], ch: Optional[str], sev: str, cat: str,
       detect: Dict[str, Any], core: bool = False, known_miss: bool = False, note: str = "") -> Dict[str, Any]:
    """Build one ground-truth record (``chainage_m`` is derived from the ``km+mmm`` label)."""
    m = None
    if ch:
        a, b = ch.split("+")
        m = int(a) * 1000 + int(b)
    return {
        "id": id_, "title": title, "kind": kind, "documents": docs,
        "chainage": ch, "chainage_m": m, "expected_severity": sev, "category": cat,
        "detect": detect, "core": core, "known_miss": known_miss, "note": note,
    }


def planted_defects(boq_facts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return every planted defect.

    Args:
        boq_facts: Records returned by ``_files.write_boq`` (stated and recomputed totals).

    Returns:
        List of ground-truth records, original eleven first.
    """
    f = {b["key"]: b for b in boq_facts}
    dpr, sch, boq, drw = "demo_dpr.pdf", "demo_schedule.xlsx", "demo_boq.xlsx", "demo_drawings.pdf"
    sb = "Schedule B - Structures"
    total = f["boq_total_summary"]
    return [
        _d("D01", "Design speed: 100 km/h in the summary vs 80 km/h in Chapter 3", "internal",
           [{"file": dpr, "page": 3}, {"file": dpr, "page": 6}], None, "Major", "Consistency",
           {"regex": r"design speed[^:]*: two different values"}, core=True),
        _d("D02", "Project length: 12.000 km stated vs 11.200 km by chainage (ends 21+200)", "internal",
           [{"file": dpr, "page": 3}, {"file": dpr, "page": 4}], "21+200", "Major", "Consistency",
           {"regex": r"project extent|different chainages"}, core=True),
        _d("D03", "Carriageway width: 7.5 m in the summary vs 7.0 m in Chapter 3", "internal",
           [{"file": dpr, "page": 3}, {"file": dpr, "page": 6}], None, "Major", "Consistency",
           {"regex": r"carriageway[^:]*: two different values"}, core=True),
        _d("D04", "Design life: 20 years in the summary vs 15 years for traffic", "internal",
           [{"file": dpr, "page": 3}, {"file": dpr, "page": 5}], None, "Major", "Consistency",
           {"regex": r"design life[^:]*: two different values"}, core=True),
        _d("D05", "Subgrade CBR: 8 % adopted vs 6 % in test results", "internal",
           [{"file": dpr, "page": 7}], "16+000", "Major", "Consistency",
           {"regex": r"\bcbr\b[^:]*: two different values"}, core=True),
        _d("D06", "Minor bridge chainage: 15+600 in the DPR vs 15+400 in the schedule", "cross-document",
           [{"file": dpr, "page": 8}, {"file": sch, "sheet": sb}], "15+600", "Major", "Cross-document",
           {"structures": "differs"}, core=True),
        _d("D07", "Box culvert at 20+300 in the schedule, BOQ and drawings but not in the DPR", "cross-document",
           [{"file": sch, "sheet": sb}, {"file": dpr, "page": 8}], "20+300", "Major", "Cross-document",
           {"structures": "partial"}, core=True),
        _d("D08", "Civil cost: Rs 185 crore stated vs Rs 34 crore total", "internal",
           [{"file": dpr, "page": 3}, {"file": dpr, "page": 10}], None, "Major", "Consistency",
           {"regex": r"civil construction cost[^:]*: conflicting values"}, core=True),
        _d("D09", "Line amount differs from quantity x rate (granular sub-base, Rs 85,000,000 vs 81,000,000)",
           "internal", [{"file": dpr, "page": 10}], "14+200", "Critical", "Arithmetic",
           {"regex": r"quantity . rate|quantity × rate", "scope": "dpr"}, core=True),
        _d("D10", "Column total does not equal the sum of items (cost abstract, Rs 340,000,000 vs 331,850,000)",
           "internal", [{"file": dpr, "page": 10}], None, "Critical", "Arithmetic",
           {"regex": r"column total", "scope": "dpr"}, core=True),
        _d("D11", "Widening length does not match the chainage difference (3 reaches)", "internal",
           [{"file": dpr, "page": 9}], "14+200", "Major", "Arithmetic",
           {"regex": r"length . chainage difference"}, core=True),
        _d("D12", "Curve 5: length of curve 520 m stated, pi x R x delta / 180 gives 460 m", "internal",
           [{"file": dpr, "page": 6}], "16+860", "Major", "Technical validation",
           {"regex": r"curves?: length"}),
        _d("D13", "Construction period: 30 months in Chapter 6 vs 24 months in Chapter 7", "internal",
           [{"file": dpr, "page": 10}, {"file": dpr, "page": 11}], None, "Major", "Consistency",
           {"regex": r"construction period[^:]*: conflicting values"}),
        _d("D14", "BOQ Reach A: dense bituminous macadam amount is Rs 39.6 lakh above quantity x rate", "internal",
           [{"file": boq, "sheet": "Reach A 10+000-14+200"}], "10+000", "Critical", "Arithmetic",
           {"regex": r"quantity . rate|quantity × rate", "scope": "supporting"}),
        _d("D15", "BOQ Reach B: stated total exceeds the sum of its lines by Rs 1.25 crore", "internal",
           [{"file": boq, "sheet": "Reach B 14+200-18+600"}], "14+200", "Major", "Arithmetic",
           {"regex": r"column total", "scope": "supporting", "also": r"reach b"}),
        _d("D16", f"BOQ summary: total civil cost stated Rs {total['stated']:,} but the components add up to "
                  f"Rs {total['sum']:,}", "internal", [{"file": boq, "sheet": "Summary"}], None, "Major",
           "Arithmetic", {"regex": r"column total", "scope": "supporting", "also": r"summary"},
           note="Reported as an Advisory today: a subtotal structure could explain the gap."),
        _d("D17", "BOQ lists a pipe culvert at 11+010; the schedule has it at 11+100", "cross-document",
           [{"file": boq, "sheet": "Bridges and Culverts"}, {"file": sch, "sheet": sb}], "11+100", "Major",
           "Cross-document",
           {"regex": r"structure\(s\) in .*bill of quantities.* (are not in|not found)|not found in .*bill of "
                     r"quantities|different chainage in the schedule and in .*bill of quantities", "scope": "cross"}),
        _d("D18", "Drawing DRG-PP-02 shows the pipe culvert at 17+880; the schedule has it at 17+800",
           "cross-document", [{"file": drw, "page": 2}, {"file": sch, "sheet": sb}], "17+800", "Major",
           "Cross-document",
           {"regex": r"shown on drawings.*not in the technical schedule", "scope": "cross",
            "text_also": r"pipe culvert at 17\+880"}),
        _d("D19", "Box culvert at 18+900 (scheduled) is not annotated on drawing DRG-PP-02", "cross-document",
           [{"file": drw, "page": 2}, {"file": sch, "sheet": sb}], "18+900", "Minor", "Completeness",
           {"regex": r"scheduled structure\(s\) within the sheet ranges", "scope": "cross",
            "text_also": r"box culvert at 18\+900"}),
        _d("D20", "Drawing sheets leave 16+000 to 16+400 uncovered (a pipe culvert at 16+300 falls in the gap)",
           "cross-document", [{"file": drw, "page": 1}, {"file": drw, "page": 2}], "16+000", "Major",
           "Completeness", {"regex": r"chainage gap\(s\) between drawing sheets", "scope": "cross"}),
        _d("D21", "Bridge GAD shows 2 x 25 m at 12+350; the DPR and schedule say 2 x 30 m", "cross-document",
           [{"file": drw, "page": 3}, {"file": dpr, "page": 8}, {"file": sch, "sheet": sb}], "12+350", "Major",
           "Cross-document", {"regex": r"major bridge[^.]*(span|size|dimension)", "scope": "cross"},
           known_miss=True, note="Span text on a drawing is not compared with the schedule yet."),
        _d("D22", "Executive summary counts 6 pipe culverts; Chapter 5 lists 7", "internal",
           [{"file": dpr, "page": 3}, {"file": dpr, "page": 8}], None, "Minor", "Consistency",
           {"regex": r"pipe culverts?[^:]*: (two different values|count)"}, known_miss=True,
           note="Counts written in prose are not compared with register rows yet."),
        _d("D23", "Right of way: 45 m in Chapter 3 vs 60 m in Chapter 9", "internal",
           [{"file": dpr, "page": 6}, {"file": dpr, "page": 13}], None, "Major", "Consistency",
           {"regex": r"right of way[^:]*: two different values"}, known_miss=True,
           note="Only a difference from the reference DPR is raised, not the conflict between the chapters."),
    ]
