"""Release 1.2 tests: owner-scoped runs, read-only showcase with copy, rate-limit keys, AI allowance, headers, types.

@module   tests.test_access
@layer    api
@stability stable

Real bearer tokens are used throughout (header identity is switched off), because the whole point is that ownership
comes from the signed token. ``VISITOR`` is one person; ``OTHER`` is a second person who picked the same role.
"""

from __future__ import annotations

import pytest

from server import access, auth, config, ratelimit
from server.llm import allowance
from tests.conftest import VISITOR, make_demo_run, token_headers, wait_job

L1, L2, L3, L4 = "piu-manager", "ro-regional-officer-cgm-gm", "hq-gm-cgm-tech", "apex-chairman"
OTHER = "b2" * 16
SHOWCASE_FULL, SHOWCASE_FLOW = "0a11ca5e01", "0a11ca5e02"


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    """Header identity off, generous rate limits, clean AI allowance counters."""
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()
    allowance.reset()
    yield
    ratelimit.reset()
    allowance.reset()


@pytest.fixture()
def me(client):
    """Signed-in visitor, role L1."""
    return token_headers(client, L1, "Visitor One", VISITOR)


@pytest.fixture()
def other(client):
    """A different person who also signed in as L1."""
    return token_headers(client, L1, "Visitor Two", OTHER)


@pytest.fixture()
def mine(client, me):
    """A run owned by ``me``."""
    return make_demo_run(client, me)


# ------------------------------------------------------------------ owner scope
def test_anonymous_cannot_read_an_owned_run(anon_client, mine):
    for path in ("", "/approval", "/approval/timeline", "/report", "/export.csv", "/alignment", "/structures", "/quality"):
        r = anon_client.get(f"/api/runs/{mine}{path}")
        assert r.status_code == 401 and r.json["code"] == "auth_required", path


def test_other_visitor_with_the_same_role_gets_404(client, mine, other):
    assert client.get(f"/api/runs/{mine}", headers=other).status_code == 404
    assert client.patch(f"/api/runs/{mine}/findings/OBS-001", headers=other, json={"decision": "accept"}).status_code == 404
    assert client.delete(f"/api/runs/{mine}", headers=other).status_code == 404
    assert client.post(f"/api/runs/{mine}/clone", headers=other).status_code == 404  # copies are for readable runs only


def test_owner_reads_decides_and_deletes(client, me):
    rid = make_demo_run(client, me)
    assert client.get(f"/api/runs/{rid}", headers=me).status_code == 200
    assert client.patch(f"/api/runs/{rid}/findings/OBS-001", headers=me, json={"decision": "accept"}).status_code == 200
    assert client.delete(f"/api/runs/{rid}", headers=me).status_code == 200
    assert client.get(f"/api/runs/{rid}", headers=me).status_code == 404


def test_lists_show_showcase_to_everyone_and_own_runs_to_the_owner(client, anon_client, me, other, mine):
    ids = lambda r: {x["id"] for x in r.json}
    assert {SHOWCASE_FULL, SHOWCASE_FLOW} <= ids(anon_client.get("/api/runs")) and mine not in ids(anon_client.get("/api/runs"))
    assert mine in ids(client.get("/api/runs", headers=me)) and mine not in ids(client.get("/api/runs", headers=other))
    hist = lambda h: {i["id"] for i in client.get("/api/history?kind=all&limit=100", headers=h).json["items"]}
    assert {SHOWCASE_FULL, SHOWCASE_FLOW} <= hist({}) and mine not in hist({}) and mine not in hist(other)
    assert mine in hist(me)


def test_dashboard_and_notifications_do_not_leak_other_visitors_runs(client, anon_client, me, other, mine):
    shown = lambda h: {r["id"] for r in client.get("/api/dashboard", headers=h).json["runs"]}
    assert mine in shown(me) and mine not in shown(other) and mine not in shown({})
    texts = lambda h: " ".join(n["text"] for n in client.get("/api/notifications", headers=h).json["items"])
    assert "Demo DPR" in texts(me)  # the verdict note for the owner
    assert "Demo DPR" not in texts(other)  # a role-mate does not receive it


def test_queue_only_lists_runs_the_caller_may_open(client, me, other, mine):
    q = lambda h: {i["run_id"] for i in client.get("/api/approval/queue?level=1", headers=h).json["items"]}
    assert mine in q(me) and mine not in q(other)


def test_routed_officers_can_open_and_the_flow_still_works(client, me, other):
    rid = make_demo_run(client, me)
    ids = [f["id"] for f in client.get(f"/api/runs/{rid}", headers=me).json["findings"] if f["severity"] == "Critical"]
    client.post(f"/api/runs/{rid}/findings/bulk", headers=me, json={"ids": ids, "decision": "accept"})
    l2_other = token_headers(client, L2, "Someone at L2", OTHER)
    assert client.get(f"/api/runs/{rid}", headers=l2_other).status_code == 404  # not forwarded yet
    assert client.post(f"/api/runs/{rid}/approval/forward", headers=me, json={"note": "scrutiny done"}).status_code == 200
    assert client.get(f"/api/runs/{rid}", headers=l2_other).status_code == 200  # routed to level 2
    assert client.get(f"/api/runs/{rid}", headers=other).status_code == 404  # a level-1 role-mate is not routed
    assert rid in {i["run_id"] for i in client.get("/api/approval/queue?level=2", headers=l2_other).json["items"]}
    notes = client.get("/api/notifications", headers=l2_other).json["items"]
    assert any(n["run"] == rid for n in notes)
    assert client.post(f"/api/runs/{rid}/approval/forward", headers=l2_other, json={"note": "technical ok"}).status_code == 200
    l3 = token_headers(client, L3, "L3", VISITOR)  # the owner signing in again at another level keeps access
    assert client.get(f"/api/runs/{rid}", headers=l3).status_code == 200
    l4_other = token_headers(client, L4, "Final", "c3" * 16)
    assert client.get(f"/api/runs/{rid}", headers=l4_other).status_code == 200  # level 4 >= current level 3


# ------------------------------------------------------------------ read-only showcase
@pytest.mark.parametrize("rid", [SHOWCASE_FULL, SHOWCASE_FLOW])
def test_showcase_is_readable_by_anyone_and_writable_by_nobody(client, anon_client, me, rid):
    assert anon_client.get(f"/api/runs/{rid}").status_code == 200
    assert anon_client.get(f"/api/runs/{rid}/approval/timeline").status_code == 200
    first = client.get(f"/api/runs/{rid}", headers=me).json["findings"][0]["id"]
    calls = [
        client.patch(f"/api/runs/{rid}/findings/{first}", headers=me, json={"decision": "accept"}),
        client.post(f"/api/runs/{rid}/findings/bulk", headers=me, json={"ids": [first], "decision": "accept"}),
        client.post(f"/api/runs/{rid}/approval", headers=me, json={"stage": 0, "action": "recommend", "comment": "x"}),
        client.post(f"/api/runs/{rid}/approval/forward", headers=me, json={"note": "n"}),
        client.post(f"/api/runs/{rid}/approval/return", headers=me, json={"reason": "n"}),
        client.post(f"/api/runs/{rid}/approval/conclude", headers=me, json={"decision": "reject", "comment": "no"}),
        client.post(f"/api/runs/{rid}/findings/{first}/explain", headers=me),
        client.post(f"/api/runs/{rid}/explain-top", headers=me),
        client.post(f"/api/runs/{rid}/reverify", headers=me),
        client.post(f"/api/runs/{rid}/cross-validate", headers=me),
        client.delete(f"/api/runs/{rid}", headers=me),
    ]
    for r in calls:
        assert r.status_code == 403 and r.json["code"] == "read_only", r.request.path
        assert "Make my copy" in r.json["error"]
    f = client.get(f"/api/runs/{rid}", headers=me).json["findings"][0]
    assert f.get("decision") in (None, "accept", "dismiss", "") and f["id"] == first


def test_every_signed_in_role_is_blocked_from_changing_the_showcase(client):
    for oid in (L1, L2, L3, L4):
        h = token_headers(client, oid, "Role " + oid, VISITOR)
        r = client.post(f"/api/runs/{SHOWCASE_FLOW}/approval/forward", headers=h, json={"note": "n"})
        assert r.status_code == 403, oid


# ------------------------------------------------------------------ clone
def test_clone_needs_a_token(anon_client):
    r = anon_client.post(f"/api/runs/{SHOWCASE_FULL}/clone")
    assert r.status_code == 401


@pytest.mark.parametrize("src", [SHOWCASE_FULL, SHOWCASE_FLOW])
def test_clone_makes_an_owned_editable_unpinned_copy(client, anon_client, me, other, src):
    orig = client.get(f"/api/runs/{src}", headers=me).json
    r = client.post(f"/api/runs/{src}/clone", headers=me)
    assert r.status_code == 200 and r.json["run_id"] != src and r.json["title"].startswith("Copy of ")
    cid = r.json["run_id"]
    c = client.get(f"/api/runs/{cid}", headers=me).json
    assert not c.get("pinned") and not c.get("showcase") and c["cloned_from"] == src and c["owner_key"] == VISITOR
    assert len(c["findings"]) == len(orig["findings"]) and len(c["support"]) == len(orig["support"])
    assert [f["id"] for f in c["findings"]] == [f["id"] for f in orig["findings"]]
    assert any(f.get("ai_observation") for f in c["findings"]) == any(f.get("ai_observation") for f in orig["findings"])
    assert all(not f.get("decision") and f["status"] == "For officer review" for f in c["findings"])
    assert c["approval"]["state"] == "in_progress" and c["approval"]["current"] == 0 and c["approval"]["log"] == []
    # the original is untouched, the copy is private to its owner and fully editable
    assert client.get(f"/api/runs/{src}", headers=me).json["approval"]["log"] == orig["approval"]["log"]
    assert client.get(f"/api/runs/{cid}", headers=other).status_code == 404
    assert anon_client.get(f"/api/runs/{cid}").status_code == 401
    fid = c["findings"][0]["id"]
    assert client.patch(f"/api/runs/{cid}/findings/{fid}", headers=me, json={"decision": "accept"}).status_code == 200
    # the copy is listed for its owner, titled "Copy of ...", and supporting documents still resolve
    item = next(i for i in client.get("/api/history?kind=all&limit=100", headers=me).json["items"] if i["id"] == cid)
    assert item["title"].startswith("Copy of ") and item["showcase"] is False and item["ai_used"] is True
    assert client.get(f"/api/runs/{cid}/alignment", headers=me).status_code == 200
    assert client.delete(f"/api/runs/{cid}", headers=me).status_code == 200
    assert client.get(f"/api/runs/{src}", headers=me).status_code == 200  # deleting the copy never touches the original


def test_copy_can_travel_the_whole_approval_flow(client, me):
    cid = client.post(f"/api/runs/{SHOWCASE_FULL}/clone", headers=me).json["run_id"]
    crit = [f["id"] for f in client.get(f"/api/runs/{cid}", headers=me).json["findings"] if f["severity"] == "Critical"]
    client.post(f"/api/runs/{cid}/findings/bulk", headers=me, json={"ids": crit, "decision": "accept"})
    for oid in (L1, L2, L3):
        h = token_headers(client, oid, "Officer " + oid, VISITOR)
        assert client.post(f"/api/runs/{cid}/approval/forward", headers=h, json={"note": "checked"}).status_code == 200
    h4 = token_headers(client, L4, "Final", VISITOR)
    r = client.post(f"/api/runs/{cid}/approval/conclude", headers=h4, json={"decision": "approve_with_conditions", "conditions": ["Fix the cost basis"], "comment": "Criticals are confirmed; sanction only with the listed conditions."})
    assert r.status_code == 200 and r.json["approval"]["state"] == "approved"


def test_clone_count_is_capped_per_owner(client):
    h = token_headers(client, L1, "Cloner", "d4" * 16)
    from server import clone

    for _ in range(clone.MAX_COPIES_PER_OWNER):
        assert client.post(f"/api/runs/{SHOWCASE_FULL}/clone", headers=h).status_code == 200
    r = client.post(f"/api/runs/{SHOWCASE_FULL}/clone", headers=h)
    assert r.status_code == 409 and r.json["code"] == "clone_limit"


def test_clone_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 1.0)
    ratelimit.reset()
    h = token_headers(client, L1, "Fast", "e5" * 16)
    codes = [client.post(f"/api/runs/{SHOWCASE_FULL}/clone", headers=h).status_code for _ in range(9)]
    assert 429 in codes and codes[0] == 200


def test_seed_sample_uses_the_clone_mechanism(client):
    h = token_headers(client, L3, "Seeded", "f6" * 16)
    a = client.post("/api/approval/seed-sample", headers=h).json
    run = client.get(f"/api/runs/{a['run_id']}", headers=h).json
    assert run["cloned_from"] == SHOWCASE_FULL and not run.get("showcase") and run["seeded"] is True
    assert run["approval"]["current"] == 2 and run["copy_title"].startswith("Sample DPR")
    assert client.post(f"/api/runs/{a['run_id']}/approval/forward", headers=h, json={"note": "recommend"}).status_code == 200


# ------------------------------------------------------------------ rate-limit keys
def _key(app, remote, headers=None):
    with app.test_request_context("/api/login", environ_base={"REMOTE_ADDR": remote}, headers=headers or {}):
        return auth.client_key()


def test_rate_limit_key_uses_forwarded_ip_only_from_the_trusted_proxy(app):
    a = _key(app, "127.0.0.1", {"X-Forwarded-For": "203.0.113.5"})
    b = _key(app, "127.0.0.1", {"X-Forwarded-For": "203.0.113.6"})
    assert a != b and "203.0.113.5" in a
    # a client that talks to us directly cannot choose its own key by sending the header
    c = _key(app, "198.51.100.9", {"X-Forwarded-For": "203.0.113.5"})
    assert "198.51.100.9" in c and "203.0.113.5" not in c
    # a forged leading entry is ignored: Caddy's own (last) entry wins
    d = _key(app, "127.0.0.1", {"X-Forwarded-For": "1.2.3.4, 203.0.113.5"})
    assert d == a


def test_rate_limit_key_separates_visitors_sharing_a_role_and_an_ip(app, client):
    t1 = token_headers(client, L1, "A", VISITOR)["Authorization"]
    t2 = token_headers(client, L1, "B", OTHER)["Authorization"]
    k = lambda t: _key(app, "127.0.0.1", {"Authorization": t, "X-Forwarded-For": "203.0.113.5"})
    assert k(t1) != k(t2)


def test_one_visitor_hitting_the_limit_does_not_throttle_another(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 1.0)
    ratelimit.reset()
    ip = {"X-Forwarded-For": "203.0.113.50"}
    hit = [client.post("/api/login", headers=ip, json={"id": "nobody", "name": "x"}).status_code for _ in range(22)]
    assert 429 in hit
    other_ip = client.post("/api/login", headers={"X-Forwarded-For": "203.0.113.51"}, json={"id": L1, "name": "x"})
    assert other_ip.status_code == 200


# ------------------------------------------------------------------ AI allowance
def test_visitor_allowance_blocks_one_visitor_only(client, me, other):
    rid = make_demo_run(client, me)
    crit = next(f["id"] for f in client.get(f"/api/runs/{rid}", headers=me).json["findings"] if f["severity"] == "Critical")
    allowance.spend(VISITOR, None, config.AI_CALLS_PER_TOKEN_DAY)
    r = client.post(f"/api/runs/{rid}/findings/{crit}/explain", headers=me)
    assert r.status_code == 429 and r.json["code"] == "ai_allowance" and "allowance" in r.json["error"]
    st = client.get("/api/system/status", headers=me).json["ai"]["visitor"]
    assert st["state"] == "allowance_used" and st["remaining"] == 0 and st["allowance"] == config.AI_CALLS_PER_TOKEN_DAY
    assert client.get("/api/system/status", headers=other).json["ai"]["visitor"]["state"] == "ok"
    r2 = client.post(f"/api/runs/{make_demo_run(client, other)}/explain-top", headers=other)
    assert r2.status_code == 200


def test_global_reserve_pauses_visitors_but_not_the_review(client, me, monkeypatch):
    rid = make_demo_run(client, me)
    from server.llm import budget

    b = budget.get_budget()
    monkeypatch.setattr(b, "used_today", lambda: b.daily_cap - config.AI_RESERVE_CALLS)
    r = client.post(f"/api/runs/{rid}/explain-top", headers=me)
    assert r.status_code == 429 and r.json["code"] == "ai_reserve"
    assert client.get("/api/system/status", headers=me).json["ai"]["visitor"]["state"] == "reserve"
    assert client.get(f"/api/runs/{rid}", headers=me).status_code == 200  # rules-only review is unaffected


def test_analysis_budget_is_capped_by_the_remaining_allowance(client, me, monkeypatch):
    from server.api import state

    allowance.spend(VISITOR, None, config.AI_CALLS_PER_TOKEN_DAY - 3)
    with client.application.test_request_context("/api/verify", headers=me):
        assert state.llm_from_req().budget == 3
    allowance.spend(VISITOR, None, 3)
    with client.application.test_request_context("/api/verify", headers=me):
        assert state.llm_from_req().budget == 0


def test_settle_charges_only_live_calls(client, me):
    from server.api import state

    with client.application.test_request_context("/api/verify", headers=me):
        g = state.llm_from_req()
        g.calls = 4
        state.settle_ai(g)
        state.settle_ai(g)  # idempotent
    assert allowance.status(VISITOR, None)["used"] == 4


# ------------------------------------------------------------------ headers, upload types, heartbeat
def test_security_headers_on_pages_and_api(client, anon_client):
    for path in ("/", "/api/health"):
        h = anon_client.get(path).headers
        csp = h["Content-Security-Policy"]
        assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
        assert "server.arcgisonline.com" in csp and "tile.openstreetmap.org" in csp and "blob:" in csp
        assert "'unsafe-inline'" in csp.split("style-src")[1].split(";")[0]
        assert "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]  # no inline scripts
        assert h["X-Content-Type-Options"] == "nosniff" and h["Referrer-Policy"] == "same-origin"
        assert h["X-Frame-Options"] == "DENY" and "geolocation=()" in h["Permissions-Policy"]


def test_status_exposes_allowed_upload_types_and_they_match_the_server(client, me, tmp_path):
    lim = client.get("/api/system/status").json["limits"]
    assert lim["allowed_types"]["dpr"] == ["pdf", "docx", "xlsx"]
    assert "pptx" not in lim["allowed_types"]["dpr"] and "csv" in lim["allowed_types"]["schedules"]
    import io

    for ext in lim["allowed_types"]["dpr"]:
        r = client.post("/api/verify", headers=me, data={"files": (io.BytesIO(b"x"), "a." + ext)}, content_type="multipart/form-data")
        assert "not accepted" not in (r.json.get("error") or ""), ext  # accepted by the type check (may fail later on content)
    r = client.post("/api/verify", headers=me, data={"files": (io.BytesIO(b"PK.."), "deck.pptx")}, content_type="multipart/form-data")
    assert r.status_code == 400 and "not accepted" in r.json["error"]


def test_privacy_statement_is_exact_and_marks_ai_optional(client):
    p = client.get("/api/system/status").json["privacy"]
    assert p["ai_optional"] is True and p["send_images"] is False
    text = " ".join(p["sent_to_gemini"] + p["not_sent"] + [p["note"]]).lower()
    assert "text excerpts" in text and "nothing at all is sent" in text and "ai_send_images=1" in text


def test_heartbeat_is_in_memory_only(client, me):
    import time

    f = config.STORE / "activity.json"
    before = f.stat().st_mtime_ns if f.exists() else None
    t = time.time()
    for _ in range(20):
        assert client.post("/api/heartbeat", headers=me, json={"run": None, "view": "home"}).json == {"ok": True}
    assert (f.stat().st_mtime_ns if f.exists() else None) == before
    assert time.time() - t < 2
    board = client.get("/api/dashboard", headers=me).json["officers"]
    assert next(o for o in board if o["id"] == L1)["online"] is True


def test_run_meta_cache_follows_file_changes(client, me):
    rid = make_demo_run(client, me)
    assert access.meta(rid)["forwarded"] is False
    ids = [f["id"] for f in client.get(f"/api/runs/{rid}", headers=me).json["findings"] if f["severity"] == "Critical"]
    client.post(f"/api/runs/{rid}/findings/bulk", headers=me, json={"ids": ids, "decision": "accept"})
    client.post(f"/api/runs/{rid}/approval/forward", headers=me, json={"note": "go"})
    assert access.meta(rid)["forwarded"] is True and access.meta(rid)["current"] == 1
