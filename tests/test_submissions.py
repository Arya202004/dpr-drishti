"""Submission receipt: validation, the check job on the bundled sample files, grading basis and the Inbox.

@module   tests.test_submissions
@layer    api
@stability stable
"""

from __future__ import annotations

import datetime as dt
import io
import pathlib
import time

import pytest

from server import config, grading, ratelimit
from tests.conftest import token_headers

DEMO = pathlib.Path(__file__).resolve().parent.parent / "server" / "demo"


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()


def pd(client):
    return token_headers(client, "piu-pd", "Receiving Officer", "f1" * 16)


def form(files, roles, **over):
    data = {"nh": "NH-48", "section": "Km 0 to Km 30", "stage": "DPR", "draft_final": "draft", "revision": "R1",
            "received": (dt.date.today() - dt.timedelta(days=2)).isoformat(), "efile_no": "F-1/2026"}
    data.update(over)
    data["files"] = [(io.BytesIO((DEMO / f).read_bytes()), f) for f in files]
    data["roles"] = roles
    return data


def test_options_and_window(client):
    h = pd(client)
    o = client.get("/api/v2/submissions/options", headers=h).json
    assert {s["id"] for s in o["stages"]} >= {"DPR"} and o["max_files"] == 12
    assert next(s for s in o["stages"] if s["id"] == "DPR")["windows"] == {"draft": 30, "final": 7}
    today = dt.date.today().isoformat()
    w = client.get(f"/api/v2/submissions/window?stage=DPR&draft_final=final&received={today}", headers=h).json
    assert w["days"] == 7 and w["basis"] == "RFP 2017, page 125"
    assert client.get("/api/v2/submissions/window?stage=Zzz&draft_final=final&received=" + today, headers=h).status_code == 400
    tomorrow = (dt.date.today() + dt.timedelta(days=2)).isoformat()
    assert client.get(f"/api/v2/submissions/window?stage=DPR&draft_final=final&received={tomorrow}", headers=h).json["code"] == "bad_date"


def test_only_the_project_director_may_record_receipt(client):
    h = token_headers(client, "ro-ro", "R", "f2" * 16)
    assert client.get("/api/v2/submissions/options", headers=h).status_code == 403
    assert client.post("/api/v2/submissions", headers=h).status_code == 403


@pytest.mark.parametrize("over,roles,code", [
    ({}, ["schedules"], "dpr_required"),
    ({"stage": "Nope"}, ["dpr_main"], "bad_stage"),
    ({"received": "2999-01-01"}, ["dpr_main"], "bad_date"),
    ({}, ["dpr_main", "dpr_main"], "bad_request"),
])
def test_receipt_errors(client, over, roles, code):
    h = pd(client)
    r = client.post("/api/v2/submissions", headers=h, data=form(["demo_dpr.pdf"], roles, **over), content_type="multipart/form-data")
    assert r.status_code == 400 and r.json["code"] == code


def test_a_renamed_file_is_refused(client):
    h = pd(client)
    d = form(["demo_dpr.pdf"], ["dpr_main"])
    d["files"] = [(io.BytesIO(b"MZ not a pdf"), "x.pdf")]
    r = client.post("/api/v2/submissions", headers=h, data=d, content_type="multipart/form-data")
    assert r.status_code == 400 and r.json["code"] == "bad_file"


def test_upload_flow_gives_a_graded_review_in_the_inbox(client):
    h = pd(client)
    r = client.post("/api/v2/submissions", headers=h, content_type="multipart/form-data",
                    data=form(["demo_dpr.pdf", "demo_schedule.xlsx"], ["dpr_main", "schedules"]))
    assert r.status_code == 202, r.json
    sid = r.json["submission_id"]
    assert r.json["window"]["days"] == 30 and [d["role"] for d in r.json["documents"]] == ["dpr_main", "schedules"]
    t0, p = time.time(), None
    while time.time() - t0 < 180:
        p = client.get(f"/api/v2/submissions/{sid}/progress", headers=h).json
        if p["state"] in ("done", "failed"):
            break
        time.sleep(0.2)
    assert p["state"] == "done", p
    assert p["stage"]["of"] == 6 and [s["state"] for s in p["stages"]] == ["done"] * 6 and p["pct"] == 1.0
    assert client.get(f"/api/v2/submissions/{sid}/progress", headers=token_headers(client, "piu-pd", "Other", "f3" * 16)).status_code == 404
    rid = p["review_id"]
    rv = client.get(f"/api/v2/reviews/{rid}", headers=h).json
    assert rv["stage"] == "DPR" and rv["project"]["nh"] == "NH-48" and "not_checked" in rv
    assert all(o["grade"]["basis"] == "Rule-based check" and o["grade"]["provisional_basis"] for o in client.get(f"/api/v2/reviews/{rid}/observations", headers=h).json["items"])
    desk = client.get("/api/v2/me/desk", headers=h).json
    assert rid in [i["id"] for i in desk["table"]["items"]]
    hist = client.get(f"/api/v2/reviews/{rid}/history", headers=h).json
    assert hist["events"][0]["what"] == "receipt_recorded" and hist["record_check"]["ok"]


def test_materiality_is_one_percent_of_civil_cost():
    assert grading.materiality_cr(790.08) == 7.9
    assert grading.materiality_cr(None) is None
    assert grading.tier(0.1, 7.9) == "Trivial" and grading.tier(1.0, 7.9) == "Small" and grading.tier(3.0, 7.9) == "Material" and grading.tier(8.0, 7.9) == "Gross"
    cost = grading.cost_of([{"key": "project_cost", "value": 900, "unit": "Rs crore"}, {"key": "civil_cost", "value": 790.08, "unit": "Rs crore", "page": 4}])
    assert cost["cr"] == 790.08 and cost["key"] == "civil_cost"
    proj = grading.project_record("NH-1", "x", cost)
    ex = grading.grade_extras(proj, {"delta_cr": 8.0})
    assert ex["materiality_cr"] == 7.9 and ex["delta_tier"] == "Gross" and ex["provisional_basis"]
    assert "1% of the civil cost" in ex["materiality"]
