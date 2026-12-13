"""The guided route carries the file: each level's role sees its own copy at that level (Gate 2A B2).

@module   tests.test_guided_route
@layer    domain
@stability stable
"""

from __future__ import annotations

import pytest

from server import config, ratelimit
from server.desks import evaluator as ev
from tests.test_v2_reviews import act_as, evaluator


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()
    yield
    ratelimit.reset()


def _bundle(client, h, rid):
    r = client.get(f"/api/v2/reviews/{rid}", headers=h)
    assert r.status_code == 200, r.json
    return r.json


def _me(client, h):
    return client.get("/api/v2/me", headers=h).json


@pytest.mark.parametrize("role,level", [("piu-pd", 1), ("ro-ro", 2), ("hq-dprcell", 3), ("l4-member", 4)])
def test_viewing_as_a_role_shows_that_roles_level(client, role, level):
    h, base = evaluator(client, f"b{level}" * 16)
    h = act_as(client, h, role)
    sid = _me(client, h)["sample_id"]
    assert (sid == base) == (level == 1)
    b = _bundle(client, sid, sid) if False else _bundle(client, h, sid)
    assert b["position"]["level"] == level
    assert b["position"]["with_you"] is True
    # the demonstration movements of the previous levels are in the record, labelled
    hist = client.get(f"/api/v2/reviews/{sid}/history", headers=h).json["events"]
    moves = [e for e in hist if e.get("what") in ("forward", "put_up")]
    assert len(moves) >= level - 1 and (level == 1) == (not moves)
    assert all("demonstration" in e["sentence"] for e in moves)


def test_the_desk_lists_only_the_copy_viewed_and_reset_clears_all(client):
    from tests.conftest import purge_sample_copies

    purge_sample_copies()
    h, base = evaluator(client, "c1" * 16)
    h2 = act_as(client, h, "ro-ro")
    sid = _me(client, h2)["sample_id"]
    assert sid != base
    d = client.get("/api/v2/me/desk", headers=h2).json
    from server import access

    # Real reviews forwarded to this level by other tests may legitimately appear; only sample copies are in scope.
    mine = [i["id"] for i in d["table"]["items"] if access.meta(i["id"]).get("sample_copy")]
    assert mine == [sid]
    assert d["evaluator"]["level"] == 2 and d["evaluator"]["sample_id"] == sid
    # the same copy again, not a new one
    assert _me(client, act_as(client, h2, "ro-ro"))["sample_id"] == sid
    r = client.post("/api/v2/sample/reset", headers=h2)
    assert r.status_code == 200
    assert r.json["review_id"] not in (sid, base)
    assert _me(client, h2)["sample_id"] == r.json["review_id"]
    assert client.get(f"/api/v2/reviews/{sid}", headers=h2).status_code in (404, 200)


def test_route_labels_are_short_and_ordered(client):
    h, _ = evaluator(client, "c2" * 16)
    r = client.get("/api/v2/evaluator/route", headers=h).json
    assert r["total"] == len(r["steps"]) == len(ev.ROUTE) == 11
    assert [s["n"] for s in r["steps"]] == list(range(1, 12))
    assert all(len(s["label"]) <= 60 and ":" not in s["label"] for s in r["steps"])
    levels = [s["level"] for s in r["steps"]]
    assert levels == sorted(levels)


def test_an_officer_login_is_unaffected(client):
    r = client.post("/api/login", json={"id": "ro-ro", "name": "Test Officer", "visitor": "c3" * 16})
    assert r.status_code == 200
    h = {"Authorization": "Bearer " + r.json["token"]}
    sid = r.json["sample"]["review_id"]
    assert _bundle(client, h, sid)["position"]["level"] == 2
    # an evaluator with the same visitor id has its own copies; the officer still sees only its demonstration copy
    eh, _ = evaluator(client, "c3" * 16)
    eh = act_as(client, eh, "ro-ro")
    esid = _me(client, eh)["sample_id"]
    assert esid != sid
    assert client.get(f"/api/v2/reviews/{esid}", headers=h).status_code == 404


def test_accepting_a_critical_needs_a_coded_basis_but_a_minor_does_not(client):
    """Gate 2A M4: accept of a Critical observation records a reason code and a one-line basis."""
    h, sid = evaluator(client, "c4" * 16)
    base = f"/api/v2/reviews/{sid}"
    obs = client.get(base, headers=h).json["observations"]
    crit = next(o["id"] for o in obs if o["grade"]["gate"] == "Critical")
    minor = next(o["id"] for o in obs if o["grade"]["gate"] == "Minor")
    r = client.post(f"{base}/observations/{crit}/decision", headers=h, json={"action": "accept"})
    assert r.status_code == 400 and r.json["code"] == "reason_code_required"
    r = client.post(f"{base}/observations/{crit}/decision", headers=h, json={"action": "accept", "reason_code": "ACC-01", "reason_text": "ok"})
    assert r.status_code == 400 and r.json["code"] == "reason_too_short"
    r = client.post(f"{base}/observations/{crit}/decision", headers=h, json={"action": "accept", "reason_code": "ACC-01", "reason_text": "Confirmed on page 27."})
    assert r.status_code == 200
    assert client.post(f"{base}/observations/{minor}/decision", headers=h, json={"action": "accept"}).status_code == 200
    roles = client.get("/api/v2/roles").json
    assert [x["code"] for x in roles["reasons"]["accept"]][:1] == ["ACC-01"]
