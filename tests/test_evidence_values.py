"""Evidence correctness of the NH-753B analysis (Gate 1 re-check R1): a value must be in its own quote.

@module   tests.test_evidence_values
@layer    data
@stability stable

Every evidence ``value`` that holds figures must show them in its ``quote`` (digits, decimals, commas, chainage
``a+b``), unless the analyst marks the value ``derived`` (computed, with ``value_note``) or ``page`` (printed on the
same page outside the quoted words; checked against the PDF when ``DRISHTI_DATASET_DIR`` is set).
"""

from __future__ import annotations

import json
import os
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FA = json.loads((ROOT / "data" / "nh753b" / "FINAL_ANALYSIS.json").read_text(encoding="utf-8"))

#: Reference labels ("TCS-8B", "Table 6-2", "HS-2") whose digits are names, not values.
_LABEL = re.compile(r"\b(?:HS|TCS|RA|Table|Sch|Clause|Annex|Slide|slide)[- ]?\d+(?:[-.]\d+)*[A-Za-z]?\b")
_VAGUE = {"", "title", "requirement", "conversion rule", "wrong cross-reference"}


def figures(text: str) -> list:
    """Numbers of ``text`` as floats; ``a+b`` chainages as metres; commas removed."""
    out = [int(a) * 1000 + float(b) for a, b in re.findall(r"(\d+)\+(\d+(?:\.\d+)?)", text)]
    rest = re.sub(r"\d+\+\d+(?:\.\d+)?", " ", text)
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?|\.\d+", rest):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def present(pool: list, x: float, scales=(1, 1000, 0.001)) -> bool:
    """Whether ``x`` is in ``pool`` allowing unit scale (mm/m) and the rounding of printed decimals."""
    return any(abs(y * s - x) <= max(1e-9, abs(x) * 1e-6) or abs(round(y * s, 2) - x) < 0.006 for y in pool for s in scales)


def items():
    for f in FA["findings"]:
        for i, e in enumerate(f["evidence"], 1):
            yield f["id"], i, e


def test_numeric_values_are_in_their_quote_unless_marked():
    bad = []
    for fid, i, e in items():
        if e.get("value_basis") in ("derived", "page"):
            continue
        miss = [x for x in figures(_LABEL.sub(" ", str(e.get("value") or ""))) if not present(figures(e.get("quote", "")), x)]
        if miss:
            bad.append((fid, i, e["value"], miss))
    assert not bad, bad


def test_marked_values_say_why_and_vague_values_are_gone():
    for fid, i, e in items():
        if e.get("value_basis"):
            assert e["value_basis"] in ("derived", "page") and e.get("value_note"), (fid, i)
        assert str(e.get("value") or "").strip().lower() not in _VAGUE, (fid, i, e.get("value"))


def test_every_pdf_quote_is_verified_and_boxed():
    for fid, i, e in items():
        assert e.get("quote_verified") is True, (fid, i)
        if "bbox_method" in e:
            assert e.get("bbox") and e.get("page_size"), (fid, i)
    s = FA["summary"]
    assert s["evidence_items"] == sum(len(f["evidence"]) for f in FA["findings"])
    assert s["pdf_evidence_with_bbox"] == sum(1 for _, _, e in items() if e.get("bbox"))


def test_bus_shelter_finding_cites_the_schedule_c_list_not_toll_text():
    f = next(x for x in FA["findings"] if x["id"] == "F-18")
    text = " ".join(e["quote"] for e in f["evidence"])
    assert "MLFF" not in text and "ETC" not in text
    sch = [e for e in f["evidence"] if e["doc_id"] == "d_schC"]
    assert any("21 162+250 RHS" in e["quote"] and e["page"] == 18 for e in sch)
    assert any("Truck Lay-bye" in e["quote"] and e["page"] == 17 for e in sch)


@pytest.mark.skipif(not os.environ.get("DRISHTI_DATASET_DIR"), reason="needs the NH-753B dataset (DRISHTI_DATASET_DIR)")
def test_page_values_are_printed_on_their_page():
    fitz = pytest.importorskip("pymupdf")
    root = pathlib.Path(os.environ["DRISHTI_DATASET_DIR"])
    docs = {d["id"]: root / d["path_relative"] for d in FA["documents"]}
    opened = {}
    for fid, i, e in items():
        if "bbox_method" not in e:
            continue
        pdf = opened.setdefault(e["doc_id"], fitz.open(docs[e["doc_id"]]))
        text = re.sub(r"\s+", " ", pdf[e["page"] - 1].get_text().replace("\n", " "))
        assert re.sub(r"\s+", " ", e["quote"].replace(" | ", " ")) in text, (fid, i)
        if e.get("value_basis") == "page":
            pool = figures(text)
            assert all(present(pool, x) for x in figures(_LABEL.sub(" ", e["value"]))), (fid, i, e["value"])
