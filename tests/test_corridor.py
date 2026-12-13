"""Corridor data: document readers, chainage geometry, links, role lens and the compact corridor endpoint.

@module   tests.test_corridor
@layer    api
@stability stable

Reader and geometry tests use small hand-made inputs, so they run without the dataset. The shipped showcase review
(server/showcase/nh753b.json) carries the corridor block built at import time; its values are checked against the
NH-753B documents as read by the analyst (TCS-1 widths on TCS page 2, the 6.40 km realignment and 1.60 km Dediapada
bypass of Schedule B pages 5-6, FOB 119+700 / BOQ 119+630). The last test re-reads the documents when the dataset
and PyMuPDF are available.
"""

from __future__ import annotations

import gzip
import json
import os
import pathlib

import pytest

from server import corridor, sourceref
from server.corridor import extract, geo, lens
from tests.conftest import token_headers

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOWCASE = json.loads((ROOT / "server" / "showcase" / "nh753b.json").read_text(encoding="utf-8"))
RID = "753b2026a1"
FOB = "nh753b:FOB:119700:1"


# --------------------------------------------------------------------------------------------------- readers


def test_tcs_rows_parse_with_wrapped_descriptions():
    tokens = ["From", "To", "1", "116+670", "117+240", "570", "TCS-1", "Four-Lane Carriageway with NJCB", "in Median",
              "2", "117+240", "118+850", "1600", "TCS-12", "Depressed Median"]
    rows = extract.parse_tcs_rows(tokens)
    assert [r["tcs"] for r in rows] == ["TCS-1", "TCS-12"]
    assert rows[0]["description"] == "Four-Lane Carriageway with NJCB in Median"
    assert rows[0]["from_m"] == 116670 and rows[0]["to_m"] == 117240 and "length_differs" not in rows[0]
    assert rows[1]["length_differs"] is True  # 118+850 - 117+240 = 1610, printed 1600: kept and flagged


def test_partial_chainage_is_rejected():
    assert extract.ch_m("121+") is None and extract.ch_m("124+07") is None and extract.ch_m("119+700") == 119700


def test_section_solves_earthen_shoulder_only_when_printed():
    tcs1 = extract.solve_section([7000, 7000, 1610, 1500, 1500, 1000, 1000, 2000, 20610, 30000], "MEDIAN PAVED EARTHEN")
    assert tcs1 == {"carriageway": 7000, "prow": 30000, "median": 1610, "paved_shoulder": 1500, "formation": 20610, "earthen_shoulder": 1000, "closes": True}
    no_es = extract.solve_section([7000, 1610, 1500, 20610, 30000], "MEDIAN")
    assert "earthen_shoulder" not in no_es and no_es["closes"] is False  # 1000 not printed -> not stated, never invented
    built_up = extract.solve_section([7000, 1610, 1500, 1000, 2500, 20610, 30000], "DRAIN FOOTPATH")
    assert built_up["footpath_drain"] == 2500


def test_axis_fit_accepts_a_straight_row_and_rejects_a_scattered_one():
    row = [(118000 + 20 * i, 117 + 18.9 * i) for i in range(10)]
    ax = extract.fit_axis(row, 1191)
    assert ax and abs((ax["a"] * 118500 + ax["b"]) * 1191 - (117 + 18.9 * 25)) < 1
    assert extract.fit_axis([(118000, 100), (118100, 90), (118200, 300), (118300, 400)], 1191) is None
    assert extract.fit_axis([(118000, 100), (118100, 200)], 1191) is None


def test_realignment_and_bypass_tables():
    toks = ["2.3.3 Realignments:", "Sr. No.", "From", "To", "01", "133+560", "139+960", "131+300", "137+700", "6.40"]
    assert extract.parse_stretches(toks, "Realignments") == [
        {"name": None, "existing_from_m": 133560, "existing_to_m": 139960, "from_m": 131300, "to_m": 137700, "length_km": 6.4, "design_from_ch": "131+300"}
    ]
    toks = ["Greenfield Bypass", "01", "Dediapada", "149+000", "150+500", "146+700", "148+300", "1.60"]
    assert extract.parse_stretches(toks, "Greenfield Bypass")[0]["name"] == "Dediapada"


# --------------------------------------------------------------------------------------------------- geometry and links


def _line(n_km: int = 3):
    """A straight east-west line with a chainage point every kilometre (1 km ~ 0.009 deg of longitude at 0 deg)."""
    k = 1000 / (6371008.8 * 3.141592653589793 / 180)
    coords = [[73.0 + i * k / 10, 0.0] for i in range(n_km * 10 + 1)]
    pts = [{"type": "Feature", "properties": {"name": f"{100 + i}+000"}, "geometry": {"type": "Point", "coordinates": [73.0 + i * k, 0.0]}} for i in range(n_km + 1)]
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"source": "test.kmz"}, "geometry": {"type": "LineString", "coordinates": coords}}, *pts]}


def test_axis_and_locate_follow_the_chainage_points():
    ax = geo.axis(_line(), step=50)
    assert ax["from_m"] == 100000 and ax["to_m"] == 103000 and ax["points"][1][0] == 100050
    p = geo.locate(ax, 101500)
    assert abs(p["lon"] - (73.0 + 1.5 * (ax["points"][-1][2] - 73.0) / 3)) < 1e-5 and p["err_m"] < 1
    assert geo.locate(ax, 99000) is None and geo.axis(None) is None


def test_observation_chainage_is_read_from_words_never_guessed():
    lo, hi = 116670, 172900
    assert geo.observation_chainage({"title": "FOB at 119+700 lump sum", "description": ""}, lo, hi) == 119700
    assert geo.observation_chainage({"title": "x", "description": "Sch A existing 124+330 only"}, lo, hi) is None
    assert geo.observation_chainage({"title": "x", "description": "outside this project (116+670 to 172+900)"}, lo, hi) is None
    assert geo.observation_chainage({"title": "x", "description": "bridge at 162+850 closed"}, lo, hi, existing=[162850], design=[162855]) is None
    assert geo.observation_chainage({"title": "No chainage here", "description": ""}, lo, hi) is None


def test_close_culverts_stay_separate_and_links_match_printed_chainages():
    structures = [
        {"id": f"c{m}", "design_ch": f"136+{m % 1000:03d}", "agreement": {"state": "ALL_AGREE"}, "sources": []} for m in (136440, 136470, 136500)
    ]
    obs = [{"id": "F-1", "title": "Culvert at 136+470 missing", "description": ""}, {"id": "F-2", "title": "BOQ row 136440", "description": ""}]
    assert geo.links(structures, obs, [s["id"] for s in structures]) == {"c136440": ["F-2"], "c136470": ["F-1"]}
    near = geo.neighbours([(s["id"], int(s["id"][1:])) for s in structures])
    assert near["c136470"] == ["c136440", "c136500"]


# --------------------------------------------------------------------------------------------------- role lens


def test_lens_follows_role_attributes():
    from server import roles

    obs = [{"id": "F-1", "volumes": ["environment"], "grade": {"display": "Major"}, "status": {"code": "to_decide"}},
           {"id": "F-2", "volumes": [], "grade": {"display": "Minor"}, "status": {"code": "to_decide"}},
           {"id": "F-3", "volumes": [], "grade": {"display": "Critical"}, "status": {"code": "dismissed"}}]
    st = [{"id": "s1"}, {"id": "s2"}]
    links = {"s1": ["F-1"], "s2": ["F-2", "F-3"]}
    land = lens.for_actor(roles.get("ro-ja"), st, obs, links)
    assert land["id"] == "land" and land["observations"] == ["F-1"] and land["tracks"]["land"]
    ap = lens.for_actor(roles.get("l4-member"), st, obs, links)
    assert ap["id"] == "appraisal" and ap["observations"] == ["F-1"] and ap["structures"] == ["s1"]  # F-3 dismissed: not open
    assert lens.for_actor(roles.get("hq-de"), st, obs, links)["diff_only"] is True
    assert lens.for_actor(roles.get("piu-pd"), st, obs, links)["id"] == "all"
    assert lens.for_actor(None, st, obs, links)["id"] == "all"


# --------------------------------------------------------------------------------------------------- shipped block


def test_shipped_corridor_block_is_sourced():
    c = SHOWCASE["corridor"]
    assert c["version"] == corridor.VERSION and c["read"] == {"bands": "TCS Sch", "sections": "TCS", "stretches": "Sch B"}
    assert len(c["bands"]) == 126 and c["bands"][0]["tcs"] == "TCS-1" and c["bands"][-1]["to_m"] == 172900
    tcs1 = {k: v["mm"] for k, v in c["sections"]["TCS-1"]["elements"].items()}
    assert tcs1 == {"carriageway": 7000, "prow": 30000, "median": 1610, "paved_shoulder": 1500, "formation": 20610, "earthen_shoulder": 1000}
    assert [(s["kind"], s["from_m"], s["to_m"]) for s in c["stretches"]] == [("realignment", 131300, 137700), ("bypass", 146700, 148300)]
    assert len(c["sheets"]["PnP"]) >= 56 and all(s["axis"] for s in c["sheets"]["PnP"][:5])
    assert c["obs_ch"]["F-30"] == 119700 and c["links"][FOB] == ["F-09", "F-30"]
    refs = SHOWCASE["refs"]
    used = [b["ref"] for b in c["bands"]] + [s["ref"] for s in c["stretches"]] + [e["ref"] for sec in c["sections"].values() for e in sec["elements"].values()]
    for rid in used:
        r = refs[rid]
        assert sourceref.resolvable(r) is None and r["quote"] and r["bbox"], rid


# --------------------------------------------------------------------------------------------------- API


def test_corridor_endpoint_is_compact_cached_and_role_aware(client):
    h = token_headers(client, "hq-de", "D. Expert", "d1" * 16)
    r = client.get(f"/api/v2/reviews/{RID}/corridor", headers={**h, "Accept-Encoding": "gzip"})
    assert r.status_code == 200 and r.headers["Content-Encoding"] == "gzip"
    assert len(r.data) < 150_000  # VIZ_SPEC 14: first open of a visual <= 150 KB compressed
    body = json.loads(gzip.decompress(r.data))
    assert body["lens"]["id"] == "structures" and body["extent"] == {"from_m": 116670, "to_m": 172900}
    fob = next(s for s in body["structures"] if s["id"] == FOB)
    assert fob["st"] == "CH_DIFFERS" and fob["d"] == 70 and fob["cls"] == "FOB" and fob["geo"]
    boq = next(x for x in fob["src"] if x["doc"] == "BOQ")
    assert boq["m"] == 119630 and body["refs"][boq["ref"]]["locator"]["sheet"] == "Grade Separator"
    assert all(x["ref"] in body["refs"] for s in body["structures"] for x in s["src"])
    assert sum(1 for s in body["structures"] if s["geo"]) == 195 and body["crosswalk"]["knots"]
    again = client.get(f"/api/v2/reviews/{RID}/corridor", headers={**h, "If-None-Match": r.headers["ETag"]})
    assert again.status_code == 304
    pd = client.get(f"/api/v2/reviews/{RID}/corridor", headers=token_headers(client, "piu-pd", "K. Patel", "d2" * 16)).json
    assert pd["lens"]["id"] == "all"
    c_ref = body["bands"][0]["ref"]
    assert client.get(f"/api/v2/reviews/{RID}/refs/{c_ref}", headers=h).json["doc_label"] == "TCS Sch"  # deep links work


def test_copy_without_block_borrows_the_showcase_reading():
    run = {k: v for k, v in SHOWCASE.items() if k != "corridor"}
    block = corridor.stored(run)
    assert block["bands"] == SHOWCASE["corridor"]["bands"] and block["obs_ch"] == SHOWCASE["corridor"]["obs_ch"]
    other = {**run, "documents": [{"id": "d_x", "label": "DPR", "name": "x.pdf", "kind": "pdf"}]}
    assert corridor.stored(other)["bands"] == []  # another submission: its documents were not read, nothing borrowed


@pytest.mark.skipif(not os.environ.get("DRISHTI_DATASET_DIR"), reason="needs the NH-753B dataset (DRISHTI_DATASET_DIR)")
def test_readers_reproduce_the_shipped_block_from_the_documents():
    pytest.importorskip("pymupdf")
    run = {k: v for k, v in SHOWCASE.items() if k not in ("corridor",)}
    run["refs"] = {k: v for k, v in SHOWCASE["refs"].items() if not k.startswith("c_")}
    block = corridor.build(run, pathlib.Path(os.environ["DRISHTI_DATASET_DIR"]))
    for key in ("bands", "sections", "stretches", "sheets", "obs_ch", "links"):
        assert block[key] == SHOWCASE["corridor"][key], key
