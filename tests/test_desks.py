"""Role desks: every role has a desk, insights agree with the NH753B analysis, caching and filters behave.

@module   tests.test_desks
@layer    domain
@stability stable
"""

from __future__ import annotations

import json

import pytest

from server import config, desks, ratelimit, roles
from server.desks import registry, snapshot
from tests.conftest import token_headers
from tests.test_v2_reviews import act_as, evaluator


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()
    yield
    ratelimit.reset()


def desk(client, h, **q):
    r = client.get("/api/v2/me/desk", headers=h, query_string=q)
    assert r.status_code == 200, r.json
    return r.json


def test_every_role_has_exactly_one_desk_and_desks_name_known_roles():
    ids = {r["id"] for r in roles.ROLES}
    assert ids - set(registry.BY_ROLE) == {"evaluator"}
    assert set(registry.BY_ROLE) <= ids
    assert sum(len(d.roles) for d in registry.DESKS.values()) == len(registry.BY_ROLE)


def test_insight_functions_are_documented():
    for d in registry.DESKS.values():
        for fn in d.insights:
            assert (fn.__doc__ or "").strip(), fn.__name__


def test_pd_desk_on_nh753b_matches_the_analysis(client):
    h, sid = evaluator(client, "d1" * 16)
    p = desk(client, h)
    assert p["desk"]["id"] == "pd" and p["counts"]["inbox"] == 1 and p["table"]["caption_n"] == 1
    item = p["table"]["items"][0]
    assert item["id"] == sid and item["observations"] == 87
    ins = {i["key"]: i for i in p["insights"]}
    assert ins["critical_undecided"]["value"] == 3
    assert ins["certificates_missing"]["value"] == 2
    assert ins["window_left"]["source"]["status"] == "verified"
    assert p["evaluator"]["act_as"] == "piu-pd" and p["evaluator"]["sample_id"] == sid
    for t in p["tiles"]:
        assert desk(client, h, tile=t["id"])["table"]["caption_n"] == t["value"]


def test_unknown_view_tile_or_domain_is_a_400(client):
    h, _ = evaluator(client, "d2" * 16)
    for q in ({"view": "x"}, {"tile": "nope"}, {"domain": "nope"}):
        assert client.get("/api/v2/me/desk", headers=h, query_string=q).status_code == 400


@pytest.mark.parametrize("role", [r["id"] for r in roles.ROLES if r["id"] != "evaluator"])
def test_every_role_desk_is_served_with_no_decorative_figures(client, role):
    if role == "admin":
        h = token_headers(client, "admin", "Admin", "d3" * 16)
    else:
        h = act_as(client, evaluator(client, "d3" * 16)[0], role)
    p = desk(client, h)
    assert p["role"]["id"] == role and p["desk"]["question"]
    assert all(t["value"] > 0 for t in p["tiles"])
    for i in p["insights"]:
        assert i["source"]["definition"] and i["source"]["data"] and i["source"]["status"] in ("computed", "verified", "interpreted")
    assert len(json.dumps(p)) < 60_000


def test_appraisal_member_note_and_chairman_empty_state(client):
    h, _ = evaluator(client, "d4" * 16)
    assert desk(client, act_as(client, h, "l4-secy"))["desk"]["note_id"] == "INB-MEM-06"
    assert desk(client, act_as(client, h, "l4-member"))["desk"]["note_id"] is None
    c = desk(client, act_as(client, h, "chairman"))
    assert c["table"]["items"] == [] and c["empty"]["id"] == "INB-CHR-02"


def test_appraisal_desk_shows_a_file_that_has_reached_level_4(client):
    """Gate 2C #2: an L4 desk never claims a file with it while its own row says "Not yet at this level"."""
    h, sid = evaluator(client, "6d" * 16)
    p = desk(client, act_as(client, h, "l4-member"))
    row = p["table"]["items"][0]
    assert row["level"] == 4 and row["with_you"] and row["id"] != sid
    cells = row["cells"]
    assert cells["put_up_by"] != "Not yet at this level" and cells["readiness"] != "Not yet at this level"
    assert p["counts"]["inbox"] == 1


def test_appraisal_readiness_names_undecided_critical_first():
    from server.desks.appraisal import _readiness
    from server.desks.base import RV

    class Snap:
        obs = [{"grade": {"gate": "Critical"}, "status": {"code": c}} for c in ("to_decide", "to_decide", "accepted")] + [{"grade": {"gate": "Major"}, "status": {"code": "to_decide"}}]

    rv = RV.__new__(RV)
    rv.snap, rv.row = Snap(), {"level": 4}
    assert _readiness(rv, None) == "2 Critical to decide; 1 Critical accepted, not complied"
    Snap.obs = [{"grade": {"gate": "Critical"}, "status": {"code": "dismissed"}}]
    assert _readiness(rv, None) == "No Critical observation open"


def test_desk_payload_carries_no_who_line(client):
    h, _ = evaluator(client, "d7" * 16)
    p = desk(client, h)
    assert "who" not in p["desk"] and "who_basis" not in p["desk"]


def test_technical_division_band_is_interpreted_and_materiality_is_one_percent(client):
    h, _ = evaluator(client, "d5" * 16)
    td = act_as(client, h, "hq-td")
    p = desk(client, td)
    if not p["table"]["items"]:
        pytest.skip("copy is not yet at Level 3")
    m = {i["key"]: i for i in p["insights"]}["materiality"]
    assert m["value"] == 7.9 and m["source"]["status"] == "interpreted"


def test_cached_payload_and_etag_per_role(client):
    h, _ = evaluator(client, "6d" * 16)
    r1 = client.get("/api/v2/me/desk", headers=h)
    tag = r1.headers["ETag"]
    r2 = client.get("/api/v2/me/desk", headers={**h, "If-None-Match": tag})
    assert r2.status_code == 304
    other = client.get("/api/v2/me/desk", headers=act_as(client, h, "ro-ro"))
    assert other.headers["ETag"] != tag


def test_snapshot_follows_the_review_version(client):
    h, sid = evaluator(client, "d7" * 16)
    a = snapshot.get(sid)
    assert snapshot.get(sid) is a
    client.post(f"/api/v2/reviews/{sid}/observations/{a.obs[0]['id']}/decision", headers=h, json={"action": "accept", "reason_code": "ACC-01", "reason_text": "Confirmed on the cited page."})
    assert snapshot.get(sid) is not a


def test_evaluator_route(client):
    h, sid = evaluator(client, "d8" * 16)
    r = client.get("/api/v2/evaluator/route", headers=h).json
    assert r["current_level"] == 1 and r["current_step"] == 1 and r["steps"][0]["role_id"] == "piu-pd"
    assert [s["n"] for s in r["steps"]] == list(range(1, r["total"] + 1))
    assert client.get("/api/v2/evaluator/route", headers=act_as(client, h, "ro-ro")).status_code == 200
    assert client.get("/api/v2/evaluator/route", headers=token_headers(client, "piu-pd", "P", "d9" * 16)).status_code == 403


def test_standards_help_and_admin(client):
    h, _ = evaluator(client, "da" * 16)
    s = client.get("/api/v2/standards", headers=h).json
    sm = s["summary"]
    assert sm["in_use"] + sm["held"] + sm["not_available"] == sm["documents"] == len(client.get("/api/v2/standards", headers=h).json["items"])
    gate = next(g for g in s["version_gates"] if g["rule_id"] == "R065")
    assert gate["applies_from"] == "2027-01-01" and gate["status"] == "announced"
    assert client.get("/api/v2/standards?status=bogus", headers=h).status_code == 400
    first = s["items"][0]["id"]
    assert client.get(f"/api/v2/standards/{first}", headers=h).status_code == 200
    assert client.get("/api/v2/standards/none", headers=h).status_code == 404
    hp = client.get("/api/v2/help", headers=h).json
    assert hp["materiality"]["materiality_cr"] == 7.9 and {g["grade"] for g in hp["grades"]} == {"Critical", "Major", "Minor", "Advisory"}
    assert client.get("/api/v2/help/grades", headers=h).status_code == 200 and client.get("/api/v2/help/zzz", headers=h).status_code == 404
    assert client.get("/api/v2/admin/roles", headers=h).status_code == 403
    ad = token_headers(client, "admin", "Admin", "db" * 16)
    roles_ = client.get("/api/v2/admin/roles", headers=ad).json
    assert roles_["read_only"] and len(roles_["roles"]) == len(roles.ROLES)
    st = client.get("/api/v2/admin/status", headers=ad).json
    assert st["record_check"]["altered"] == [] and st["record_check"]["reviews"] >= 1
    ex = client.get("/api/v2/admin/trail/export?scope=reviews&fmt=csv", headers=ad)
    assert ex.status_code == 200 and b"review_id" in ex.data and ex.headers["Cache-Control"] == "private, no-store"
    assert client.get("/api/v2/admin/trail/export?fmt=xml", headers=ad).status_code == 400


@pytest.mark.parametrize("role", [r["id"] for r in roles.ROLES if r["id"] not in ("evaluator", "admin")])
def test_signing_in_as_a_role_gives_the_sample_at_that_level(client, role, monkeypatch):
    """A new visitor who clicks a role directly sees the NH-753B review at that role's level; counts equal the data."""
    monkeypatch.setattr(config, "KEEP_RUNS", 10_000)  # sixteen copies must not push the session fixtures out of the retention window
    visitor = (role.replace("-", "") + "0" * 16)[:16].encode().hex()[:32]
    h = token_headers(client, role, "Visitor", visitor)
    p = desk(client, h)
    r = roles.get(role)
    if role == "chairman":  # only what is reserved to the Authority; else the honest empty state
        assert p["table"]["items"] == [] and p["empty"]["id"] == "INB-CHR-02"
        return
    mine = [i for i in p["table"]["items"] if i["sample_copy"]]  # other tests of the session may have left forwarded reviews in the store
    assert len(mine) == 1, p["counts"]
    item = mine[0]
    assert item["level"] == r["level"] and item["observations"] == 87 and item["to_decide"] == 87 and item["critical_to_decide"] == 3
    bundle = client.get(f"/api/v2/reviews/{item['id']}", headers=h).json
    assert sum(1 for o in bundle["observations"] if o["status"]["code"] == "to_decide") == item["to_decide"]
    ev = client.get(f"/api/v2/reviews/{item['id']}/history", headers=h).json["events"]
    demo = [e for e in ev if e["extra"].get("demonstration")]
    assert len(demo) >= (r["level"] or 1) - 1 and all("demonstration record" in e["sentence"] for e in demo)
    assert not any(e["what"] in ("accept", "dismiss", "refer", "grade_change") for e in ev)  # no invented decisions
    # signing in again does not rewrite or duplicate the owned copy
    h2 = token_headers(client, role, "Visitor", visitor)
    assert [i["id"] for i in desk(client, h2)["table"]["items"] if i["sample_copy"]] == [item["id"]]


def test_empty_inbox_is_never_blank_for_a_role_without_a_copy(client):
    h = token_headers(client, "chairman", "C", "ab" * 16)
    p = desk(client, h)
    assert p["empty"] and p["empty"]["id"] == "INB-CHR-02"
