"""Precision guards of the rule engine, on small synthetic fixtures (no real document text or numbers).

@module    tests.test_engine_precision
@layer     verify
@stability stable

Each test builds a tiny document by hand, runs one check, and asserts that a pattern that used to be reported as
a Critical / Major finding on a real DPR (GST line read as civil cost, side-specific lengths, existing against
proposed registers, ...) is now either absent or reported as "needs officer check" at Minor or below, while the
genuine version of the same defect is still reported at its full severity.
"""

from __future__ import annotations

from typing import Any, Dict, List

from server.intel.params import lex_facts
from server.verify import checks_integrity as I
from server.verify import cross as X
from server.verify.checks_integrity import length_matches
from server.verify.common import Ctx, add, ev
from server.verify.schedule_match import doc_scope, match_registers, register_items, schedule_letter, table_scope

RANK = {"Critical": 0, "Major": 1, "Minor": 2, "Advisory": 3}


def make_doc(name: str, tables: List[Dict[str, Any]], text: str = "", did: str = "d1", pages: int = 1) -> Dict[str, Any]:
    """A minimal spreadsheet-like document with one page that holds the given tables."""
    page = {"n": 1, "label": "1", "flags": [], "text": text, "body": text, "tables": tables, "lines": []}
    return {"id": did, "name": name, "kind": "xlsx", "npages": pages, "category": "dpr", "pages": [page]}


def table(rows: List[List[str]], caption: str = "") -> Dict[str, Any]:
    return {"rows": rows, "caption": caption, "method": "ruled"}


def run(check, docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ctx = Ctx({}, docs, {d["id"]: {"facts": []} for d in docs})
    check(ctx)
    return ctx.findings


def loud(findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Critical and Major findings."""
    return [f for f in findings if RANK[f["severity"]] <= 1]


def test_weak_finding_is_capped_and_marked() -> None:
    """A finding added with ``weak=`` is at most Minor, low confidence, tagged and carries the reason."""
    ctx = Ctx({}, [make_doc("a.xlsx", [])], {"d1": {"facts": []}})
    f = add(ctx, "x.y", "Consistency", "Critical", "t", "d.", [ev(ctx.docs[0], 1, "q")], conf=0.9, weak="reason here.")
    assert f["severity"] == "Minor" and f["confidence"] <= 0.4
    assert "needs-officer-check" in f["tags"] and "reason here." in f["description"]
    assert f["status"] == "For officer review"
    g = add(ctx, "x.y", "Consistency", "Critical", "t", "d.", [ev(ctx.docs[0], 1, "q")])
    assert g["severity"] == "Critical" and "needs-officer-check" not in g["tags"]


def test_levy_line_is_not_read_as_cost() -> None:
    """'GST @ 18% on Civil Cost Rs ...' yields no civil-cost fact; the plain total line does."""
    text = "Total Civil Cost: Rs. 800 crore. GST @ 18% on Civil Cost Rs. 144 crore. Labour Cess @ 1% on civil cost Rs. 8 crore."
    doc = make_doc("r.pdf", [], text=text)
    vals = sorted(f["value"] for f in lex_facts(doc) if f["key"] == "civil_cost")
    assert vals == [800.0]


def test_two_subtotals_on_one_buildup_page_are_not_a_critical() -> None:
    """Two formula-labelled totals on the same page are sub-totals of one build-up: Minor, needs officer check."""
    text = (
        "Total Estimated Project Cost (A+ii+iii+iv): Rs. 1000 crore. "
        "Total Project Cost (B+C+D+E): Rs. 1250 crore."
    )
    doc = make_doc("r.pdf", [], text=text)
    facts = [f for f in lex_facts(doc) if f["key"] == "project_cost"]
    assert len(facts) == 2
    ctx = Ctx({}, [doc], {"d1": {"facts": facts}})
    I.check_consistency(ctx)
    assert ctx.findings and not loud(ctx.findings)
    assert "needs-officer-check" in ctx.findings[0]["tags"]


def test_cost_conflict_in_two_chapters_stays_loud() -> None:
    """The same defect in two different chapters (no formula labels) keeps its severity."""
    docs = [make_doc("r.pdf", [], did="d1"), make_doc("s.pdf", [], did="d2")]
    for d, v in zip(docs, (500.0, 900.0)):
        d["facts"] = [{"key": "civil_cost", "value": v, "page": 1, "plabel": "1", "quote": f"Civil cost Rs {v} crore", "unit": "Rs crore"}]
    ctx = Ctx({}, docs, {d["id"]: {"facts": d["facts"]} for d in docs})
    I.check_consistency(ctx)
    assert [f["severity"] for f in ctx.findings] == ["Major"] or [f["severity"] for f in ctx.findings] == ["Critical"]
    assert not any("needs-officer-check" in f["tags"] for f in ctx.findings)


def test_length_matches_sides_and_units() -> None:
    """Length explained by one figure, by the sum of the first two, in km or in m."""
    assert length_matches(650, [0.4, 0.25])
    assert length_matches(650, [650.0])
    assert length_matches(650, [0.65, 0.0])
    assert not length_matches(650, [0.4, 2.0])
    assert not length_matches(650, [])


def _chain_table(rows: List[List[str]]) -> Dict[str, Any]:
    return table([["Sl", "From", "To", "Length"]] + rows, caption="Reaches")


def test_two_side_lengths_are_not_a_mismatch() -> None:
    """A row giving a left and a right length that add up to the reach is consistent."""
    rows = [["1", "10+000", "10+500", "0.5"], ["2", "10+500", "11+000", "0.5"], ["3", "11+000", "11+650", "0.4", "0.25"]]
    out = run(I.check_chainage, [make_doc("r.xlsx", [_chain_table(rows)])])
    assert not [f for f in out if f["check"] == "chainage.length_mismatch"]


def test_real_length_slip_is_still_reported() -> None:
    """One wrong length among rows that agree is reported at Major, not marked weak."""
    rows = [["1", "10+000", "10+500", "0.5"], ["2", "10+500", "11+000", "0.5"], ["3", "11+000", "11+500", "0.5"], ["4", "11+500", "12+000", "0.9"]]
    out = [f for f in run(I.check_chainage, [make_doc("r.xlsx", [_chain_table(rows)])]) if f["check"] == "chainage.length_mismatch"]
    assert len(out) == 1 and out[0]["severity"] == "Major" and "needs-officer-check" not in out[0]["tags"]


def test_side_specific_lengths_table_is_not_trusted() -> None:
    """A table whose length column mostly disagrees with the chainages (lengths on one side) yields no mismatch."""
    rows = [["1", "10+000", "10+600", "400"], ["2", "11+000", "11+800", "500"], ["3", "12+000", "12+240", "460"], ["4", "13+000", "13+500", "500"]]
    out = run(I.check_chainage, [make_doc("r.xlsx", [_chain_table(rows)])])
    assert not [f for f in out if f["check"] == "chainage.length_mismatch"]


def test_repeated_length_on_one_row_is_weak() -> None:
    """In a mostly consistent table a row whose length repeats (side and total) is marked weak, not Major."""
    rows = [["1", "10+000", "10+500", "500"], ["2", "10+500", "11+000", "500"], ["3", "11+000", "11+500", "500"], ["4", "11+500", "12+100", "400", "400"]]
    out = [f for f in run(I.check_chainage, [make_doc("r.xlsx", [_chain_table(rows)])]) if f["check"] == "chainage.length_mismatch"]
    assert out and not loud(out) and "needs-officer-check" in out[0]["tags"]


def test_gap_in_a_partly_continuous_list_is_weak() -> None:
    """Separate reaches that only sometimes touch: a gap is not reported above Minor."""
    rows = [["1", "10+000", "10+300", "300"], ["2", "10+300", "10+600", "300"], ["3", "10+600", "10+900", "300"], ["4", "11+000", "11+300", "300"], ["5", "11+300", "11+600", "300"], ["6", "11+700", "12+000", "300"]]
    out = [f for f in run(I.check_chainage, [make_doc("r.xlsx", [_chain_table(rows)])]) if f["check"] == "chainage.gap_overlap"]
    assert out and not loud(out)


def test_gap_in_a_gapless_run_is_still_major() -> None:
    """A single break in an otherwise gapless run of five reaches keeps Major."""
    rows = [["%d" % i, "%d+000" % (10 + i), "%d+000" % (11 + i), "1000"] for i in range(4)]
    rows.append(["5", "14+100", "15+000", "900"])
    out = [f for f in run(I.check_chainage, [make_doc("r.xlsx", [_chain_table(rows)])]) if f["check"] == "chainage.gap_overlap"]
    assert out and out[0]["severity"] == "Major"


def _sum_table(total_label: str, total: str) -> Dict[str, Any]:
    rows = [["Sl", "Item", "Qty"], ["1", "a", "10"], ["2", "b", "20"], ["3", "c", "30"], ["", total_label, total]]
    return table(rows, caption="Cost abstract")


def test_plain_total_that_is_wrong_is_reported() -> None:
    """A plain 'Total' row that is not the sum of the rows above is still a finding (not weak)."""
    out = [f for f in run(I.check_arithmetic, [make_doc("c.xlsx", [_sum_table("Total", "75")])]) if f["check"] == "arith.column_total"]
    assert out and "needs-officer-check" not in out[0]["tags"]


def test_qualified_total_is_weak() -> None:
    """A subtotal for a subset ('Total Lined Drain') is not a column total: weak, never Major."""
    out = [f for f in run(I.check_arithmetic, [make_doc("c.xlsx", [_sum_table("Total Lined Drain :", "40")])]) if f["check"] == "arith.column_total"]
    assert not out or (not loud(out) and "needs-officer-check" in out[0]["tags"])


def test_schedule_scope_from_name_and_header() -> None:
    """Schedule A is the existing site; B and C are proposed; others unknown."""
    assert schedule_letter({"name": "Schedule A (X).pdf", "pages": []}) == "A"
    assert doc_scope({"name": "Schedule A.pdf", "pages": []}) == "existing"
    assert doc_scope({"name": "schedule_b.pdf", "pages": []}) == "proposed"
    assert doc_scope({"name": "x.pdf", "pages": [{"text": "SCHEDULE - A (See Clause 10.1)"}]}) == "existing"
    assert doc_scope({"name": "x.pdf", "pages": [{"text": "Introduction"}]}) == "unknown"
    assert table_scope({"caption": "Existing culverts", "rows": []}) == "existing"
    assert table_scope({"caption": "Proposed bridges", "rows": []}) == "proposed"


def _reg_doc(name: str, rows: List[List[str]], caption: str, did: str) -> Dict[str, Any]:
    return make_doc(name, [table([["No", "Chainage", "Type", "Span"]] + rows, caption=caption)], did=did)


def test_range_row_matches_a_point_inside_it() -> None:
    """A flyover listed as a reach agrees with another document placing it inside the reach."""
    sched = _reg_doc("Schedule B.pdf", [["1", "20+000", "20+000", "Pipe Culvert", "1x1"], ["7", "10+000", "11+200", "Flyover"]], "Proposed", "s")
    other = _reg_doc("dpr.pdf", [["1", "10+500", "Flyover", "9x30"], ["2", "20+005", "Pipe Culvert", "1x1"]], "Table", "o")
    S, O = register_items(sched), register_items(other)
    m = match_registers(S, O)
    assert not m["missing"] and not m["extra"] and not m["shift"]
    assert any(s["cls"] == "flyover" for s, _ in m["same"])


def test_existing_schedule_is_not_the_anchor() -> None:
    """With Schedule A (existing) and B (proposed) supplied, a pipe culvert that exists only in A is not 'missing'."""
    a = _reg_doc("Schedule A.pdf", [[str(i), "%d+100" % (10 + i), "Pipe Culvert", "1x1"] for i in range(6)], "Existing structures", "a")
    b = _reg_doc("Schedule B.pdf", [[str(i), "%d+500" % (10 + i), "Pipe Culvert", "1x1"] for i in range(6)], "Proposed structures", "b")
    dpr = _reg_doc("dpr.pdf", [[str(i), "%d+500" % (10 + i), "Pipe Culvert", "1x1"] for i in range(6)], "Proposed structures", "p")
    dpr["category"] = "dpr"
    ctx = Ctx({}, [dpr], {d["id"]: {"facts": []} for d in (a, b, dpr)})
    info: Dict[str, Any] = {}
    X.cross_schedule(ctx, [dpr], [(a, "schedules"), (b, "schedules")], info)
    assert not [f for f in ctx.findings if f["check"].startswith("schedule.") and RANK[f["severity"]] <= 1]
    assert info["existing_schedules"] == ["Schedule A.pdf"]


def test_missing_with_poor_pairing_is_weak() -> None:
    """When a document lists a different set of structures, 'missing' is a question, not a Major."""
    b = _reg_doc("Schedule B.pdf", [[str(i), "%d+000" % (10 + 3 * i), "Pipe Culvert", "1x1"] for i in range(8)], "Proposed", "b")
    dpr = _reg_doc("dpr.pdf", [[str(i), "%d+000" % (60 + 3 * i), "Pipe Culvert", "1x1"] for i in range(4)], "Proposed", "p")
    ctx = Ctx({}, [dpr], {d["id"]: {"facts": []} for d in (b, dpr)})
    X.cross_schedule(ctx, [dpr], [(b, "schedules")], {})
    miss = [f for f in ctx.findings if f["check"] in ("schedule.missing", "schedule.extra")]
    assert miss and not loud(miss) and all("needs-officer-check" in f["tags"] for f in miss)


def test_register_count_skips_existing_against_proposed() -> None:
    """Culvert counts of an existing-site schedule and a proposed schedule are not compared."""
    a = _reg_doc("Schedule A.pdf", [[str(i), "%d+100" % (10 + i), "Pipe Culvert", "1x1"] for i in range(9)], "Existing", "a")
    b = _reg_doc("Schedule B.pdf", [[str(i), "%d+100" % (10 + i), "Pipe Culvert", "1x1"] for i in range(5)], "Proposed", "b")
    out = run(I.check_register, [a, b])
    assert not [f for f in out if f["check"] == "register.count"]
    c = _reg_doc("other.pdf", [[str(i), "%d+100" % (10 + i), "Pipe Culvert", "1x1"] for i in range(5)], "Proposed", "c")
    out2 = run(I.check_register, [a.copy() | {"name": "plan.pdf"}, c])
    assert [f for f in out2 if f["check"] == "register.count"]


def test_boq_total_matches_either_dpr_cost() -> None:
    """A workbook total that equals the DPR's civil cost is not reported against the DPR's project cost."""
    dpr = make_doc("dpr.pdf", [], did="d")
    boq = make_doc("boq.xlsx", [], did="b")
    boq["category"] = "boq"
    dpr_facts = [
        {"key": "project_cost", "value": 1250.0, "page": 1, "plabel": "1", "quote": "Project cost Rs 1250 crore", "unit": "Rs crore", "klass": "project"},
        {"key": "civil_cost", "value": 800.0, "page": 1, "plabel": "1", "quote": "Civil cost Rs 800 crore", "unit": "Rs crore", "klass": "project"},
    ]
    boq_facts = [{"key": "project_cost", "value": 800.5, "page": 1, "plabel": "1", "quote": "Total estimated project cost 800.5", "unit": "Rs crore", "klass": "project"}]
    ctx = Ctx({}, [dpr, boq], {"d": {"facts": dpr_facts}, "b": {"facts": boq_facts}})
    X.cross_facts(ctx, [dpr], [(boq, "boq")], [])
    assert not [f for f in ctx.findings if f["check"] == "cross.fact.project_cost"]
    boq_facts[0]["value"] = 400.0
    X.cross_facts(ctx, [dpr], [(boq, "boq")], [])
    assert [f for f in ctx.findings if f["check"] == "cross.fact.project_cost"]


def test_cost_on_another_basis_is_not_read_as_the_cost() -> None:
    """'Civil Construction Cost with GST (A+i): Rs ...' is the cost on another basis and yields no fact."""
    text = (
        "Total Civil Cost: Rs. 800 crore. Total Estimated Civil Construction Cost with GST (A+i): Rs. 990 crore. "
        "Civil Cost + Utility Shifting + Labour Cess + GST Rs. 995 crore."
    )
    vals = sorted(f["value"] for f in lex_facts(make_doc("r.pdf", [], text=text)) if f["key"] == "civil_cost")
    assert vals == [800.0]


def test_ambiguous_type_row_gives_weak_type_mismatch() -> None:
    """A schedule row naming two structure types ('Underpass/Flyover') gives a weak type mismatch, never Major."""
    sched = _reg_doc("Schedule B.pdf", [[str(i), "%d+100" % (10 + 2 * i), "Pipe Culvert", "1x1"] for i in range(5)] + [["9", "30+000", "Underpass/Flyover", "1x12"]], "Proposed", "b")
    dpr = _reg_doc("dpr.pdf", [[str(i), "%d+100" % (10 + 2 * i), "Pipe Culvert", "1x1"] for i in range(5)] + [["9", "30+010", "LVUP", "1x12"]], "Proposed", "p")
    ctx = Ctx({}, [dpr], {d["id"]: {"facts": []} for d in (sched, dpr)})
    X.cross_schedule(ctx, [dpr], [(sched, "schedules")], {})
    typ = [f for f in ctx.findings if f["check"] == "schedule.type_mismatch"]
    assert typ and not loud(typ) and "needs-officer-check" in typ[0]["tags"]


def _xlsx_with_error(sheet: str) -> Dict[str, Any]:
    doc = make_doc("c.xlsx", [])
    doc["pages"][0]["label"] = sheet
    doc["meta"] = {"issues": {"errors": [{"sheet": sheet, "row": 3, "err": "#REF!", "hidden": False}], "hidden_sheets": [], "external_links": [], "hardcoded": []}}
    return doc


def test_formula_errors_keep_their_finding_and_are_critical_only_in_the_top_summary() -> None:
    """A #REF! in an item abstract is Major; in the recap / summary sheet it stays Critical."""
    item = [f for f in run(I.check_office, [_xlsx_with_error("ABS Wall")]) if f["check"] == "xlsx.errors"]
    top = [f for f in run(I.check_office, [_xlsx_with_error("RECAP")]) if f["check"] == "xlsx.errors"]
    assert [f["severity"] for f in item] == ["Major"] and [f["severity"] for f in top] == ["Critical"]


def test_several_wrong_lengths_in_one_table_are_still_reported() -> None:
    """Three wrong lengths out of five (two rows agree) are all reported: the table is not discarded as 'one side only'."""
    rows = [["1", "10+000", "14+200", "4200"], ["2", "14+200", "18+600", "4000"], ["3", "18+600", "22+000", "3400"], ["4", "16+800", "19+300", "1800"], ["5", "12+000", "13+500", "900"]]
    out = [f for f in run(I.check_chainage, [make_doc("r.xlsx", [_chain_table(rows)])]) if f["check"] == "chainage.length_mismatch"]
    assert len(out) == 3 and all(f["severity"] == "Major" for f in out)
