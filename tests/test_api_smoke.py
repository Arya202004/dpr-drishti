"""API smoke tests through Flask's test client: every main route answers with the documented shape.

@module   tests.test_api_smoke
@layer    api
@stability stable
"""

import io

from tests.conftest import HEADERS_L1, wait_job


def test_health_and_system_status(client):
    assert client.get("/api/health").json["ok"] is True
    s = client.get("/api/system/status").json
    assert s["ai"]["state"] in ("ok", "degraded", "exhausted")
    assert {"runs", "mb"} <= set(s["store"]) and {"max_upload_mb", "max_jobs"} <= set(s["limits"])
    assert "key" not in str(s).lower().replace("api key", "")  # nothing secret is exposed


def test_run_list_and_get(client, demo_rid):
    items = client.get("/api/runs").json
    assert any(i["id"] == demo_rid for i in items)
    run = client.get(f"/api/runs/{demo_rid}").json
    assert run["verdict"]["state"] in ("valid", "revise", "not_valid") and run["findings"]


def test_unknown_run_is_404_not_500(client):
    assert client.get("/api/runs/deadbeef00").status_code == 404
    assert client.get("/api/runs/..%2f..%2fx").status_code in (404, 400)


def test_jobs_unknown_is_404(client):
    assert client.get("/api/jobs/nope").status_code == 404


def test_decision_and_bulk(client, fresh_rid):
    run = client.get(f"/api/runs/{fresh_rid}").json
    fid = run["findings"][0]["id"]
    assert client.patch(f"/api/runs/{fresh_rid}/findings/{fid}", headers=HEADERS_L1, json={"decision": "accept", "note": "n"}).json["ok"]
    f = next(x for x in client.get(f"/api/runs/{fresh_rid}").json["findings"] if x["id"] == fid)
    assert f["decision"] == "accept" and f["status"] == "Accepted by officer" and f["decided_at"] > 0
    assert client.post(f"/api/runs/{fresh_rid}/findings/bulk", headers=HEADERS_L1, json={"ids": [fid], "decision": "bogus"}).status_code == 400


def test_page_image(client, demo_run):
    e = demo_run["findings"][0]["evidence"][0]
    r = client.post("/api/page", json={"docid": e["docid"], "page": e["page"], "boxes": [{"box": e["loc"]["box"], "role": "target"}]})
    assert r.status_code == 200 and r.data[:4] == b"\x89PNG"


def test_report_and_exports(client, demo_rid):
    rep = client.get(f"/api/runs/{demo_rid}/report").json
    assert rep["verdict"]["label"] and rep["ai_summary"] is None
    for fmt, magic in (("xlsx", b"PK"), ("docx", b"PK"), ("report", b"PK"), ("summary", b"PK"), ("json", b"{")):
        r = client.get(f"/api/runs/{demo_rid}/export.{fmt}")
        assert r.status_code == 200 and r.data.startswith(magic), fmt
    assert client.get(f"/api/runs/{demo_rid}/export.pdf").status_code == 404
    assert client.get(f"/api/runs/{demo_rid}/extraction.xlsx").status_code == 200
    assert client.get(f"/api/runs/{demo_rid}/extraction").json[0]["id"]


def test_structures_quality_alignment(client, demo_rid):
    assert client.get(f"/api/runs/{demo_rid}/structures").json["summary"]["total"] > 0
    assert client.get(f"/api/runs/{demo_rid}/quality").json["benchmark"]["found"] == 11
    a = client.get(f"/api/runs/{demo_rid}/alignment").json
    assert a["available"] and a["pins"]
    k = client.get(f"/api/runs/{demo_rid}/observations.kmz")
    assert k.status_code == 200 and k.mimetype == "application/vnd.google-earth.kmz"
    assert client.get("/api/runs/zzzz/alignment").status_code == 400


def test_login_flow_and_notifications(client, demo_rid):
    assert client.post("/api/login", json={"id": "nobody", "name": "x"}).status_code == 400
    r = client.post("/api/login", json={"id": "piu-pd", "name": "Asha"})
    assert r.json["name"] == "Asha"
    assert client.post("/api/heartbeat", headers=HEADERS_L1, json={"run": demo_rid, "view": "review"}).json["ok"]
    n = client.get("/api/notifications", headers=HEADERS_L1).json
    assert "items" in n and "unread" in n
    assert client.get("/api/dashboard").json["officers"]


def test_library_template_and_profiles(client):
    assert client.get("/api/library/template.xlsx").data[:2] == b"PK"
    assert client.get("/api/library").status_code == 200
    assert any(p["id"] == "baseline" for p in client.get("/api/profiles").json)


def test_support_upload_rejects_bad_type(client, demo_rid):
    r = client.post(f"/api/runs/{demo_rid}/support", headers=HEADERS_L1, data={"category": "other", "files": (io.BytesIO(b"x"), "evil.exe")}, content_type="multipart/form-data")
    assert r.status_code == 400 and "cannot be used as" in r.json["error"] and r.json["code"] == "bad_file"


def test_support_upload_and_cross_validate(client, fresh_rid):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["S.No", "Chainage", "Type of structure"])
    ws.append([1, "10+250", "Box culvert"])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    r = client.post(f"/api/runs/{fresh_rid}/support", headers=HEADERS_L1, data={"category": "other", "files": (buf, "extra_register.xlsx")}, content_type="multipart/form-data")
    assert wait_job(client, r.json["job"])["error"] is None
    run = client.get(f"/api/runs/{fresh_rid}").json
    added = next(s for s in run["support"] if s["name"] == "extra_register.xlsx")
    assert run["cross_stale"] is True
    assert wait_job(client, client.post(f"/api/runs/{fresh_rid}/cross-validate", headers=HEADERS_L1).json["job"])["error"] is None
    assert client.get(f"/api/runs/{fresh_rid}").json["cross_stale"] is False
    assert client.delete(f"/api/runs/{fresh_rid}/support/{added['id']}", headers=HEADERS_L1).json["ok"]


def test_explain_uses_offline_double(client, fresh_rid):
    fid = next(f["id"] for f in client.get(f"/api/runs/{fresh_rid}").json["findings"] if f["severity"] == "Critical")
    r = client.post(f"/api/runs/{fresh_rid}/findings/{fid}/explain", headers=HEADERS_L1)
    assert r.status_code == 200 and r.json.get("ai_observation")
    assert client.get("/api/history?kind=dpr").json["items"]


def test_delete_archives_logs_and_keeps_the_record(client, fresh_rid):
    """DELETE archives (ROLES_AND_TRAIL 2.4: suspend, never delete): the file stays, an event is logged, lists drop it."""
    r = client.delete(f"/api/runs/{fresh_rid}", headers=HEADERS_L1)
    assert r.status_code == 200 and r.json["archived"] is True and r.json["event"]["what"] == "archived"
    assert client.get(f"/api/runs/{fresh_rid}").status_code == 200  # the record is kept
    assert all(i["id"] != fresh_rid for i in client.get("/api/history?kind=all&limit=100").json["items"])
    assert client.delete(f"/api/runs/{fresh_rid}", headers=HEADERS_L1).status_code == 400  # already archived


def test_delete_refuses_showcase_and_forwarded_reviews(client, fresh_rid):
    from server.showcase.import_analysis import SHOWCASE_ID

    assert client.delete(f"/api/runs/{SHOWCASE_ID}", headers=HEADERS_L1).status_code == 403
    run = client.get(f"/api/runs/{fresh_rid}").json
    for f in run["findings"]:
        if f["severity"] == "Critical":
            client.patch(f"/api/runs/{fresh_rid}/findings/{f['id']}", headers=HEADERS_L1, json={"decision": "accept"})
    assert client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={"note": "checked"}).status_code == 200
    r = client.delete(f"/api/runs/{fresh_rid}", headers=HEADERS_L1)
    assert r.status_code == 403 and "forwarded" in r.json["error"]
