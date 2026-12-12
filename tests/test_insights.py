"""Tests for the drawing-pins and chainage-timeline endpoints and their pure functions.

@module   tests.test_insights
@layer    report
@stability stable
"""

from server import insights


def test_normalise_box():
    loc = {"box": [59.5, 84.2, 297.5, 421.0], "page_w": 595.0, "page_h": 842.0}
    b = insights.normalise_box(loc)
    assert b == [0.1, 0.1, 0.5, 0.5] and all(0 <= v <= 1 for v in b)
    assert insights.normalise_box(None) is None and insights.normalise_box({"box": [1, 2, 3, 4]}) is None
    assert insights.normalise_box({"box": [-5, 0, 900, 900], "page_w": 600, "page_h": 800})[2] == 1.0  # clamped


def test_drawing_pins_endpoint(client, demo_rid, demo_run):
    r = client.get(f"/api/runs/{demo_rid}/drawing-pins")
    assert r.status_code == 200
    P = r.json
    assert P["totals"]["pins"] > 0 and P["totals"]["with_bbox"] > 0
    docids = {d["id"] for d in demo_run["docs"]}
    for d in P["documents"]:
        assert d["docid"] in docids
        for pg in d["pages"]:
            assert pg["page"] >= 1 and pg["pins"]
            for pin in pg["pins"]:
                assert pin["finding_id"] and pin["severity"]
                if pin["bbox"] is not None:
                    assert len(pin["bbox"]) == 4 and all(0 <= v <= 1 for v in pin["bbox"])


def test_drawing_pins_filters(client, demo_rid):
    drawings = client.get(f"/api/runs/{demo_rid}/drawing-pins?category=drawings").json["documents"]
    assert drawings and all(d["category"] == "drawings" for d in drawings)
    assert client.get(f"/api/runs/{demo_rid}/drawing-pins?category=boq").json["documents"] != drawings
    first = client.get(f"/api/runs/{demo_rid}/drawing-pins").json["documents"][0]["docid"]
    only = client.get(f"/api/runs/{demo_rid}/drawing-pins?docid={first}").json["documents"]
    assert [d["docid"] for d in only] == [first]


def test_page_level_pin_without_bbox():
    run = {
        "docs": [{"id": "d1", "name": "x", "category": "drawings", "kind": "dxf", "npages": 2}],
        "findings": [{"id": "F1", "severity": "Minor", "title": "t", "evidence": [{"docid": "d1", "page": 2, "loc": None, "quote": "q"}]}],
    }
    P = insights.drawing_pins(run)
    assert P["documents"][0]["pages"][0]["pins"][0]["bbox"] is None and P["totals"]["with_bbox"] == 0


def test_timeline_bins_and_totals(client, demo_rid, demo_run):
    T = client.get(f"/api/runs/{demo_rid}/timeline?bin=500").json
    assert T["bin_m"] == 500 and T["total"] == len(demo_run["findings"])
    assert T["located"] + T["unlocated"] == T["total"]
    assert sum(b["total"] for b in T["bins"]) == T["located"]
    starts = [b["start_m"] for b in T["bins"]]
    assert starts == sorted(starts) and all(b["end_m"] - b["start_m"] == 500 for b in T["bins"])
    assert set(T["bins"][0]["counts"]) == {"Critical", "Major", "Minor", "Advisory"}


def test_timeline_bin_clamped_and_empty():
    assert insights.chainage_timeline({"findings": []}, bin_m=1)["bin_m"] == 50
    assert insights.chainage_timeline({"findings": []})["bins"] == []
