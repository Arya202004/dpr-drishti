"""Review workspace server support: page images with ETag and render cache, role lens, conditional and gzip JSON.

@module   tests.test_v2_workspace
@layer    api
@stability stable

Real bearer tokens are used (header identity off). Tests that change anything act on an evaluator's own copy of the
sample. Page-image tests need the NH-753B dataset folder and are skipped without it.
"""

from __future__ import annotations

import gzip
import json

import pytest

from server import config, dataset, lens, pagecache, ratelimit

needs_dataset = pytest.mark.skipif(dataset.root() is None, reason="NH-753B dataset folder not available")


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()
    yield
    ratelimit.reset()


def evaluator(client, visitor="e1" * 16):
    """Sign in as an evaluator; return (headers, own sample review id)."""
    r = client.post("/api/login", json={"id": "evaluator", "visitor": visitor})
    assert r.status_code == 200, r.json
    return {"Authorization": "Bearer " + r.json["token"]}, r.json["sample"]["review_id"]


def act_as(client, h, role):
    r = client.post("/api/v2/act-as", headers=h, json={"role": role})
    assert r.status_code == 200, r.json
    return {"Authorization": "Bearer " + r.json["token"]}


# ------------------------------------------------------------------ page cache (unit)
def test_page_cache_is_lru_bounded_by_items_and_bytes():
    c = pagecache.PageCache(max_items=2, max_bytes=10)
    k1, png = c.get_or_render("d", 1, 900, None, lambda: b"aaaa")
    assert png == b"aaaa" and c.stats()["misses"] == 1
    calls = []
    k1b, _ = c.get_or_render("d", 1, 900, None, lambda: calls.append(1) or b"x")
    assert k1b == k1 and not calls and c.stats()["hits"] == 1  # served from the cache, no render
    c.put("k2", b"bbbb")
    c.put("k3", b"cccc")  # third item: the least recently used (k1) goes
    assert c.get(k1) is None and c.get("k3") == b"cccc"
    c.put("big", b"z" * 11)  # larger than the whole budget: not stored
    assert c.get("big") is None and c.stats()["bytes"] <= 10


def test_page_key_changes_with_every_pixel_input():
    base = pagecache.page_key(("d_dpr", 1.0), 27, 900, [{"box": [1, 2, 3, 4], "role": "quote"}])
    assert base != pagecache.page_key(("d_dpr", 2.0), 27, 900, [{"box": [1, 2, 3, 4], "role": "quote"}])
    assert base != pagecache.page_key(("d_dpr", 1.0), 28, 900, [{"box": [1, 2, 3, 4], "role": "quote"}])
    assert base != pagecache.page_key(("d_dpr", 1.0), 27, 600, [{"box": [1, 2, 3, 4], "role": "quote"}])
    assert base != pagecache.page_key(("d_dpr", 1.0), 27, 900, None)
    assert len(base) == 40


# ------------------------------------------------------------------ page route
def test_page_route_refuses_documents_outside_the_review_and_anonymous_readers(client, anon_client):
    h, rid = evaluator(client)
    r = client.get(f"/api/v2/reviews/{rid}/pages/not_a_doc/1", headers=h)
    assert r.status_code == 404 and r.json["code"] == "not_found"
    assert anon_client.get(f"/api/v2/reviews/{rid}/pages/d_dpr/1").status_code in (401, 404)
    # the pinned showcase is readable without sign-in, its source pages are not (M6)
    shown = anon_client.get("/api/v2/reviews/753b2026a1/pages/d_dpr/27?w=900")
    assert shown.status_code == 401 and shown.json["code"] == "auth_required"


@needs_dataset
def test_page_widths_snap_to_buckets_and_uncached_renders_are_limited(client, monkeypatch):
    pagecache.CACHE.clear()
    h, rid = evaluator(client)
    url = f"/api/v2/reviews/{rid}/pages/d_dpr/27"
    a, b = client.get(f"{url}?w=801", headers=h), client.get(f"{url}?w=900", headers=h)
    assert a.status_code == 200 and a.headers["ETag"] == b.headers["ETag"]  # 801 -> 900: one render serves both
    assert a.headers["Cache-Control"] == "private, max-age=3600"
    monkeypatch.setattr(ratelimit, "RENDER_RULE", ("page_render", 1, 60))
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 1.0)
    ratelimit.reset()
    assert client.get(f"{url}?w=900", headers=h).status_code == 200  # cached: not counted
    assert client.get(f"{url}?w=600", headers=h).status_code == 200
    over = client.get(f"{url}?w=1200", headers=h)
    assert over.status_code == 429 and over.json["code"] == "rate_limited" and over.headers["Retry-After"]


@needs_dataset
def test_page_route_boxes_the_quote_and_answers_repeats_with_304(client):
    pagecache.CACHE.clear()
    h, rid = evaluator(client)
    o = client.get(f"/api/v2/reviews/{rid}/observations/F-02", headers=h).json
    ref = next(r for r in o["refs"] if r["kind"] == "pdf" and r.get("bbox"))
    url = f"/api/v2/reviews/{rid}/pages/{ref['doc_id']}/{ref['page']}?w=600&hl={ref['ref_id']}"
    r1 = client.get(url, headers=h)
    assert r1.status_code == 200 and r1.mimetype == "image/png" and r1.data[:4] == b"\x89PNG"
    assert r1.headers["ETag"] and "max-age" in r1.headers["Cache-Control"]
    plain = client.get(f"/api/v2/reviews/{rid}/pages/{ref['doc_id']}/{ref['page']}?w=600", headers=h)
    assert plain.headers["ETag"] != r1.headers["ETag"] and plain.data != r1.data  # the box changes the pixels
    misses = pagecache.CACHE.stats()["misses"]
    again = client.get(url, headers=h)
    assert again.data == r1.data and pagecache.CACHE.stats()["misses"] == misses  # cache hit, no new render
    r304 = client.get(url, headers={**h, "If-None-Match": r1.headers["ETag"]})
    assert r304.status_code == 304 and not r304.data
    bad = client.get(f"/api/v2/reviews/{rid}/pages/{ref['doc_id']}/9999", headers=h)
    assert bad.status_code == 400 and bad.json["code"] == "bad_request"


@needs_dataset
def test_page_route_ignores_refs_from_other_pages(client):
    h, rid = evaluator(client)
    o = client.get(f"/api/v2/reviews/{rid}/observations/F-02", headers=h).json
    pdf = [r for r in o["refs"] if r["kind"] == "pdf" and r.get("bbox")]
    other = next(r for r in pdf if r["page"] != pdf[0]["page"])
    a = client.get(f"/api/v2/reviews/{rid}/pages/{pdf[0]['doc_id']}/{pdf[0]['page']}?w=400", headers=h)
    b = client.get(f"/api/v2/reviews/{rid}/pages/{pdf[0]['doc_id']}/{pdf[0]['page']}?w=400&hl={other['ref_id']}", headers=h)
    assert a.headers["ETag"] == b.headers["ETag"]


# ------------------------------------------------------------------ JSON: ETag, 304, gzip
def test_bundle_is_conditional_and_compressed(client, monkeypatch):
    from server import trail

    h, rid = evaluator(client)
    r = client.get(f"/api/v2/reviews/{rid}", headers=h)
    assert r.status_code == 200 and r.headers["ETag"].startswith('W/"') and r.headers["Cache-Control"] == "private, no-cache"
    assert r.headers["Vary"] == "Accept-Encoding, Authorization"
    later = trail.now_utc() + __import__("datetime").timedelta(seconds=75)
    monkeypatch.setattr(trail, "now_utc", lambda: later)  # the record check is stamped later: not a change of data
    again = client.get(f"/api/v2/reviews/{rid}", headers={**h, "If-None-Match": r.headers["ETag"]})
    assert again.status_code == 304 and not again.data and again.headers["Vary"] == "Accept-Encoding, Authorization"
    z = client.get(f"/api/v2/reviews/{rid}", headers={**h, "Accept-Encoding": "gzip"})
    assert z.headers["Content-Encoding"] == "gzip"
    body = json.loads(gzip.decompress(z.data))
    assert body["id"] == rid and len(z.data) < len(r.data) / 4
    assert z.headers["ETag"] == r.headers["ETag"]  # weak: one validator for both encodings


def test_bundle_etag_and_lens_follow_the_acting_role(client):
    h, rid = evaluator(client)
    pd = client.get(f"/api/v2/reviews/{rid}", headers=h)
    de_h = act_as(client, h, "hq-de")
    de = client.get(f"/api/v2/reviews/{rid}", headers={**de_h, "If-None-Match": pd.headers["ETag"]})
    assert de.status_code == 200 and de.headers["ETag"] != pd.headers["ETag"]
    assert (pd.json["lens"]["role"], de.json["lens"]["role"]) == ("piu-pd", "hq-de") and de.json["lens"]["id"] == "structures"
    c1 = client.get(f"/api/v2/reviews/{rid}/corridor", headers=h)
    c2 = client.get(f"/api/v2/reviews/{rid}/corridor", headers={**de_h, "If-None-Match": c1.headers["ETag"]})
    assert c2.status_code == 200 and c2.json["lens"]["id"] == "structures" and c1.json["lens"]["id"] == "all"


def test_a_decision_changes_the_bundle_etag(client):
    h, rid = evaluator(client)
    e1 = client.get(f"/api/v2/reviews/{rid}", headers=h).headers["ETag"]
    assert client.post(f"/api/v2/reviews/{rid}/observations/F-09/decision", headers=h, json={"action": "accept"}).status_code == 200
    r = client.get(f"/api/v2/reviews/{rid}", headers={**h, "If-None-Match": e1})
    assert r.status_code == 200 and r.headers["ETag"] != e1


# ------------------------------------------------------------------ lens
def test_lens_in_the_bundle_follows_the_role(client):
    h, rid = evaluator(client)
    pd = client.get(f"/api/v2/reviews/{rid}", headers=h).json["lens"]
    assert pd["mode"] == "decide" and pd["first"] == "tasks" and pd["filter"] == {"status": "to_decide"} and pd["tab"] == "observations"
    assert pd["next_level"] == "RO vetting" and pd["level"] == 1
    to = client.get(f"/api/v2/reviews/{rid}", headers=act_as(client, h, "piu-to")).json["lens"]
    assert to["mode"] == "propose"
    fin = client.get(f"/api/v2/reviews/{rid}", headers=act_as(client, h, "l4-fin")).json["lens"]
    assert fin["mode"] == "remark" and fin["first"] == "brief" and fin["filter"] == {} and fin["tab"] == "overview" and fin["id"] == "appraisal"


def _obs(oid, grade="Major", decisions=None, volumes=(), officer=None, status="to_decide"):
    return {"id": oid, "volumes": list(volumes), "decisions": decisions or {},
            "grade": {"system": grade, "officer": officer}, "status": {"code": status}}


def test_lens_scope_referred_dismissed_and_countersign_insights():
    bundle = {
        "permissions": {"actions": ["decide", "countersign", "remark"]},
        "position": {"with_you": True},
        "observations": [
            _obs("F-01", "Critical", {"1": {"what": "refer"}}),
            _obs("F-02", "Critical", {"1": {"what": "dismiss"}}),
            _obs("F-03", "Minor", {"1": {"what": "dismiss"}}),
            _obs("F-04", "Major", officer={"provisional": True, "countersigned": None, "level": 1}),
            _obs("F-05", "Major", {"1": {"what": "refer"}, "2": {"what": "accept"}}, status="accepted"),
        ],
    }
    out = lens.review(bundle, {"level": 2, "scope": None})
    assert out["_ids"]["referred"] == ["F-01"]  # F-05 is already decided at level 2
    assert out["_ids"]["dismissed_earlier"] == ["F-02"]  # Minor dismissals are not raised again
    assert out["countersign_ids"] == ["F-04"]
    assert "_ids" not in lens.public(out)
    assert [i["key"] for i in out["insights"]] == ["referred", "dismissed_earlier", "countersign"]
    assert out["insights"][0]["text"].startswith("1 observation referred")
    bundle["observations"][0]["volumes"] = ["environment"]
    ja = lens.review({**bundle, "permissions": {"actions": ["decide", "put_up"]}}, {"level": 2, "scope": "environment"})
    assert ja["_ids"]["in_scope"] == ["F-01"] and ja["filter"] == {"status": "to_decide", "volume": "environment"}
    assert ja["insights"][-1]["text"] == "1 observation in the environment volume; 1 to decide."
    anon = lens.review({"observations": []}, None)
    assert anon["mode"] == "read" and anon["first"] == "facts" and anon["insights"] == []
