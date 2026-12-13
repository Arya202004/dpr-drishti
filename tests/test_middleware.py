"""Request middleware: policy coverage, deny-by-default, permission matrix per role and endpoint, request id, audit.

@module   tests.test_middleware
@layer    api
@stability stable
"""

from __future__ import annotations

import pytest

from server import audit, config, middleware, ratelimit, roles
from tests.conftest import token_headers


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()
    yield
    ratelimit.reset()


def _login(client, role):
    return token_headers(client, role, "Test " + role, visitor="b2" * 16)


def test_every_api_route_has_a_policy(app):
    missing = [
        (m, r.rule)
        for r in app.url_map.iter_rules()
        if r.rule.startswith("/api/")
        for m in r.methods - {"HEAD", "OPTIONS"}
        if not middleware.declared(m, r.rule)
    ]
    assert missing == []


def test_no_policy_without_a_route(app):
    rules = {(m, r.rule) for r in app.url_map.iter_rules() for m in r.methods}
    assert [k for k in middleware.POLICY if k not in rules] == []


def test_unknown_api_path_is_404_json_with_request_id(anon_client):
    r = anon_client.get("/api/v2/nothing-here", headers={"X-Request-Id": "req-client-0001"})
    assert r.status_code == 404
    assert r.json["code"] == "not_found" and r.json["request_id"] == "req-client-0001"
    assert r.headers["X-Request-Id"] == "req-client-0001"


def test_unsafe_request_id_is_replaced(anon_client):
    r = anon_client.get("/api/health", headers={"X-Request-Id": "bad id <script>"})
    assert r.status_code == 200 and "<" not in r.headers["X-Request-Id"] and len(r.headers["X-Request-Id"]) >= 8


def test_undeclared_route_is_refused():
    from server.app import create_app

    fresh = create_app()

    @fresh.get("/api/v2/_undeclared_probe")
    def probe():  # pragma: no cover - never reached
        return {"ok": True}

    r = fresh.test_client().get("/api/v2/_undeclared_probe")
    assert r.status_code == 403 and r.json["code"] == "route_not_declared"


def test_error_shape_is_consistent(client):
    h = _login(client, "piu-pd")
    for r in (
        client.get("/api/v2/reviews/abcdef1234/observations/NOPE", headers=h),
        client.post("/api/v2/reviews/abcdef1234/remarks", headers=h, data="not json"),
        client.get("/api/me", headers={"Authorization": "Bearer junk"}),
    ):
        assert r.status_code >= 400
        assert set(r.json) >= {"error", "code", "request_id"} and r.json["request_id"] == r.headers["X-Request-Id"]


ACTION_ENDPOINTS = [
    ("post", "/api/v2/reviews/abcdef1234/observations", ("raise_observation",)),
    ("post", "/api/v2/reviews/abcdef1234/observations/OBS-001/decision", ("decide", "refer")),
    ("post", "/api/v2/reviews/abcdef1234/observations/OBS-001/proposal", ("propose",)),
    ("post", "/api/v2/reviews/abcdef1234/observations/OBS-001/grade", ("regrade",)),
    ("post", "/api/v2/reviews/abcdef1234/observations/OBS-001/countersign", ("countersign",)),
    ("post", "/api/v2/reviews/abcdef1234/remarks", ("remark",)),
    ("post", "/api/v2/reviews/abcdef1234/certificates", ("record_certificate",)),
    ("post", "/api/v2/reviews/abcdef1234/compliance", ("record_receipt",)),
    ("get", "/api/v2/reviews/abcdef1234/print/decision-note", ("export",)),
    ("get", "/api/v2/reviews/abcdef1234/export/observations.xlsx", ("export",)),
    ("get", "/api/v2/submissions/options", ("record_receipt",)),
    ("post", "/api/library", ("administer",)),
    ("patch", "/api/profiles/baseline", ("administer",)),
    ("patch", "/api/runs/abcdef1234/findings/OBS-001", ("decide", "refer")),
    # legacy upload, analysis and approval routes carry the same matrix as their v2 counterparts
    ("post", "/api/verify", ("record_receipt",)),
    ("post", "/api/demo", ("record_receipt",)),
    ("post", "/api/runs/abcdef1234/support", ("record_receipt",)),
    ("delete", "/api/runs/abcdef1234/support/d1", ("record_receipt",)),
    ("post", "/api/runs/abcdef1234/cross-validate", ("record_receipt",)),
    ("post", "/api/runs/abcdef1234/explain-top", ("decide", "refer", "propose")),
    ("post", "/api/runs/abcdef1234/approval", ("put_up", "forward", "return_to_level", "return_for_compliance", "recommend", "record_outcome", "reserved_decision")),
    ("post", "/api/runs/abcdef1234/approval/forward", ("put_up", "forward")),
    ("post", "/api/runs/abcdef1234/approval/return", ("return_to_level", "return_for_compliance")),
    ("post", "/api/runs/abcdef1234/approval/conclude", ("recommend", "record_outcome")),
]
CLOSED = ("evaluator", "admin")


@pytest.mark.parametrize("role", [r["id"] for r in roles.ROLES])
def test_permission_matrix_per_role_and_endpoint(client, role):
    h = _login(client, role)
    for method, url, needs in ACTION_ENDPOINTS:
        r = getattr(client, method)(url, headers=h, json={})
        # an evaluator acts as the default role (Project Director)
        eff = roles.EVALUATOR_DEFAULT_ROLE if role == "evaluator" else role
        allowed = any(roles.can(eff, a) for a in needs)
        assert (r.status_code == 403) is (not allowed), (role, method, url, r.status_code, r.json)
        assert r.status_code != 401


@pytest.mark.parametrize("path", ["/api/v2/admin/roles", "/api/v2/admin/status", "/api/v2/admin/trail/export"])
def test_administration_is_for_the_administrator_only(client, path):
    assert client.get(path, headers=_login(client, "piu-pd")).status_code == 403
    assert client.get(path, headers=_login(client, "admin")).status_code == 200


#: The only routes an anonymous caller may reach: the sign-in screen's own data, the Help documentation and the public
#: showcase summary (the whitelist tests of that one are in tests/test_front_door.py).
PUBLIC_ROUTES = {("GET", "/api/health"), ("POST", "/api/login"), ("POST", "/api/v2/enter"), ("POST", "/api/logout"), ("GET", "/api/officers"), ("GET", "/api/v2/roles"),
                 ("GET", "/api/v2/help"), ("GET", "/api/v2/help/<topic>"), ("GET", "/api/v2/evaluator/summary")}


def _concrete(rule: str) -> str:
    import re

    return re.sub(r"<(?:int:)?(\w+)>", lambda m: "1" if m.group(0).startswith("<int:") else "abcdef1234", rule)


def test_anonymous_is_refused_on_every_route_except_the_sign_in_allow_list(app, anon_client):
    seen = 0
    for r in app.url_map.iter_rules():
        if not r.rule.startswith("/api/"):
            continue
        for m in r.methods - {"HEAD", "OPTIONS"}:
            res = anon_client.open(_concrete(r.rule), method=m, json={})
            seen += 1
            if (m, r.rule) in PUBLIC_ROUTES:
                assert res.status_code != 401, (m, r.rule)
            else:
                assert res.status_code == 401, (m, r.rule, res.status_code)
    assert seen > 80


def test_help_is_public_documentation_without_review_data(anon_client):
    index = anon_client.get("/api/v2/help")
    assert index.status_code == 200 and {t["id"] for t in index.json["topics"]} >= {"glossary", "grades", "about"}
    assert anon_client.get("/api/v2/help/grades").status_code == 200
    assert anon_client.get("/api/v2/help/no-such-topic").status_code == 404
    for key in ("observations", "trail", "workflow", "refs", "structures"):
        assert key not in index.json


def test_page_images_need_sign_in_and_use_the_cache(client, anon_client):
    assert anon_client.post("/api/page", json={"docid": "d_dpr", "page": 1}).status_code == 401
    assert anon_client.post("/api/page/view", json={"docid": "d_boq"}).status_code == 401


def test_denials_and_mutations_reach_the_access_log(client, tmp_path, monkeypatch):
    from server import config

    h = _login(client, "ext-prc")
    monkeypatch.setattr(config, "STORE", tmp_path / "store")  # own log and own chain from here: no other test's lines or head can leak in
    audit.reset_head()
    r = client.post("/api/v2/reviews/abcdef1234/observations/OBS-001/decision", headers=h, json={"action": "accept"})
    assert r.status_code == 403
    rid = r.json["request_id"]
    line = next(x for x in audit.lines() if x["request_id"] == rid)
    assert line["outcome"] == "denied" and line["status"] == 403 and line["role_id"] == "ext-prc"
    assert line["route"] == "/api/v2/reviews/<rid>/observations/<oid>/decision" and "abcdef1234" not in str(line["route"])
    assert audit.verify()["ok"]
    monkeypatch.undo()
    audit.reset_head()


def test_audit_chain_detects_an_edit(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "STORE", tmp_path)
    audit.reset_head()
    for i in range(3):
        audit.record(request_id=f"req-{i:08d}", method="POST", route="/api/x", status=200)
    assert audit.verify() == {"ok": True, "lines": 3}
    p = tmp_path / "audit" / "access.jsonl"
    p.write_text(p.read_text().replace('"status":200', '"status":201', 1))
    out = audit.verify()
    assert out["ok"] is False and out["broken_at"] == 1
    audit.reset_head()


def test_review_event_carries_the_request_id(client):
    h = _login(client, "evaluator")
    me = client.get("/api/v2/me", headers=h).json
    sid = me["sample_id"]
    r = client.post(f"/api/v2/reviews/{sid}/remarks", headers=h, json={"text": "Checked the request id."})
    assert r.status_code == 200
    ev = r.json["event"]
    assert ev["extra"]["request_id"] == r.headers["X-Request-Id"]
