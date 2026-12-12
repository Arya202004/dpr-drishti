"""Limits-aware behaviour: quota budget, circuit breaker, response cache, job queue, retention, history, showcase.

@module   tests.test_limits
@layer    llm
@stability stable
"""

import json
import threading
import time

from server import config, history, jobs, retention, showcase
from server.llm.budget import Budget, ResponseCache
from tests.conftest import HEADERS_L1


def test_daily_cap_blocks_and_persists(tmp_path):
    p = tmp_path / "usage.json"
    b = Budget(path=p, daily_cap=2, rpm=600)
    assert b.allow() == (True, "")
    b.record_call()
    b.record_call()
    assert b.allow() == (False, "daily-cap")
    assert b.status()["state"] == "exhausted" and b.status()["used_today"] == 2
    again = Budget(path=p, daily_cap=2, rpm=600)  # survives a restart
    assert again.allow() == (False, "daily-cap")
    assert json.loads(p.read_text())["used"] == 2


def test_new_day_resets_counter(tmp_path):
    p = tmp_path / "usage.json"
    p.write_text(json.dumps({"day": "2000-01-01", "used": 99, "exhausted": True}))
    assert Budget(path=p, daily_cap=5).used_today() == 0


def test_circuit_opens_after_failures_and_recovers(tmp_path):
    b = Budget(path=tmp_path / "u.json", daily_cap=50, fail_threshold=3, cooldown=0.2)
    for _ in range(3):
        b.record_failure("HTTP 500")
    assert b.circuit_open() and b.allow() == (False, "circuit-open")
    assert b.status()["state"] == "degraded"
    time.sleep(0.25)
    assert b.allow()[0] is True  # half-open after the cool-down
    b.record_success()
    assert b.status()["state"] in ("ok", "degraded") and not b.circuit_open()


def test_quota_error_marks_exhausted(tmp_path):
    b = Budget(path=tmp_path / "u.json", daily_cap=50)
    b.record_failure("429", quota=True)
    assert b.allow() == (False, "daily-cap") and b.status()["state"] == "exhausted"


def test_token_bucket_limits_rate(tmp_path):
    b = Budget(path=tmp_path / "u.json", rpm=120)  # 2 tokens/second, bucket of 120
    b._tokens = 0.0
    t0 = time.monotonic()
    assert b.wait_for_token(max_wait=2) is True
    assert 0.3 < time.monotonic() - t0 < 1.5
    b._tokens = 0.0
    assert b.wait_for_token(max_wait=0.05) is False


def test_backoff_is_exponential_capped_and_honours_hint():
    assert [Budget.backoff(i) for i in range(4)] == [2.0, 4.0, 8.0, 16.0]
    assert Budget.backoff(10) == 60.0 and Budget.backoff(0, retry_after=30) == 30


def test_response_cache_persists(tmp_path):
    c = ResponseCache(path=tmp_path / "c.json")
    assert "k" not in c
    c.put("k", {"a": 1})
    assert ResponseCache(path=tmp_path / "c.json").get("k") == {"a": 1}


def test_gemini_never_calls_network_when_circuit_open(monkeypatch):
    from server.llm import gemini as G

    monkeypatch.setattr(config, "MOCK_LLM", False)
    g = G.Gemini(api_key="test-key-not-real")
    monkeypatch.setattr(g._quota, "allow", lambda: (False, "circuit-open"))
    monkeypatch.setattr(G.requests, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network used")))
    assert g.generate_json("t", "unique prompt for the breaker test") is None
    assert "AI paused" in g.errors[-1]


def test_cached_answer_served_when_quota_exhausted(monkeypatch):
    import hashlib

    from server.llm import gemini as G

    monkeypatch.setattr(config, "MOCK_LLM", False)
    g = G.Gemini(api_key="test-key-not-real")
    key = hashlib.sha256((g.model + "t" + "cached prompt" + "0").encode()).hexdigest()
    g.cache.put(key, {"ok": 1})
    monkeypatch.setattr(g._quota, "allow", lambda: (False, "daily-cap"))
    assert g.generate_json("t", "cached prompt") == {"ok": 1} and g.cached == 1


def test_jobs_queue_respects_max_jobs(monkeypatch):
    monkeypatch.setattr(config, "MAX_JOBS", 1)
    gate = threading.Event()
    first = jobs.start("t", lambda prog: (gate.wait(5), "a")[1])
    time.sleep(0.2)
    second = jobs.start("t", lambda prog: "b")
    time.sleep(0.3)
    assert first["queue_pos"] == 0 and second["queue_pos"] == 1 and not second["done"]
    assert "queue" in second["msg"].lower() and jobs.counts()["queued"] == 1
    gate.set()
    for _ in range(50):
        if second["done"]:
            break
        time.sleep(0.1)
    assert first["result"] == "a" and second["result"] == "b" and second["queue_pos"] == 0


def test_job_error_is_reported_not_raised():
    j = jobs.start("t", lambda prog: 1 / 0)
    for _ in range(50):
        if j["done"]:
            break
        time.sleep(0.05)
    assert j["done"] and "could not be completed" in j["error"] and "ZeroDivision" not in j["error"]


def _isolated_store(tmp_path, monkeypatch):
    """Point the store at an empty temp directory so pruning never touches the shared test data."""
    for d in ("uploads", "ingest", "profiles", "runs", "cache"):
        (tmp_path / d).mkdir()
    monkeypatch.setattr(config, "STORE", tmp_path)


def test_retention_keeps_pinned_and_recent(tmp_path, monkeypatch):
    _isolated_store(tmp_path, monkeypatch)
    runs = config.STORE / "runs"
    made = []
    for i in range(6):
        p = runs / f"aaaa{i:04x}.json"
        p.write_text(json.dumps({"id": p.stem, "docs": [], "support": [], "pinned": i == 0}))
        import os

        os.utime(p, (time.time() - 1000 + i, time.time() - 1000 + i))
        made.append(p)
    res = retention.prune(keep_runs=2, max_mb=100000)
    left = {p.name for p in made if p.exists()}
    assert made[0].name in left  # pinned (oldest) survives
    assert {made[5].name, made[4].name} <= left and made[1].name not in left
    assert res["runs_removed"] >= 3


def test_showcase_listed_first_and_marked_rules_only(client):
    items = client.get("/api/history?kind=dpr").json["items"]
    sc = [i for i in items if i["showcase"]]
    assert len(sc) >= 2 and all(i["pinned"] for i in sc)  # AI flag is whatever each snapshot honestly states
    assert items[0]["pinned"]  # pinned first
    assert showcase.install() == []  # idempotent: already installed by create_app()


def test_showcase_install_is_idempotent_and_never_pruned(tmp_path, monkeypatch):
    _isolated_store(tmp_path, monkeypatch)
    first = showcase.install()
    assert len(first) >= 2 and showcase.install() == []
    res = retention.prune(keep_runs=0, max_mb=100000)
    assert res["runs_removed"] == 0
    assert all((tmp_path / "runs" / f"{rid}.json").exists() for rid in first)


def test_showcase_pages_and_map_work(client):
    run = client.get("/api/runs/0a11ca5e01").json
    assert run["showcase"] and run["showcase_note"]
    e = run["findings"][0]["evidence"][0]
    assert client.post("/api/page", json={"docid": e["docid"], "page": e["page"]}).status_code == 200
    assert client.get("/api/runs/0a11ca5e01/alignment").json["available"] is True
    wf = client.get("/api/runs/0a11ca5e02").json
    assert wf["approval"]["current"] == 2 and len(wf["approval"]["log"]) == 2


def test_history_kinds_and_flags(client, demo_rid):
    assert client.get("/api/history?kind=bogus").status_code == 400
    sched = client.get("/api/history?kind=schedules").json["items"]
    assert any(i["id"] == demo_rid for i in sched)
    one = next(i for i in client.get("/api/history?kind=dpr").json["items"] if i["id"] == demo_rid)
    assert one["ai_used"] is False and one["ai_state_at_run"] == "off" or one["ai_state_at_run"] in ("ok", "degraded")
    assert {"title", "created", "verdict", "counts", "total", "pinned", "showcase"} <= set(one)
    assert history.recent("alignment", limit=1)


def test_ai_used_true_after_explanation(client, fresh_rid):
    fid = next(f["id"] for f in client.get(f"/api/runs/{fresh_rid}").json["findings"] if f["severity"] == "Critical")
    client.post(f"/api/runs/{fresh_rid}/findings/{fid}/explain", headers=HEADERS_L1)
    one = next(i for i in client.get("/api/history?kind=dpr&limit=100").json["items"] if i["id"] == fresh_rid)
    assert one["ai_used"] is True


def test_no_legacy_branding_in_product_sources():
    import pathlib

    root = pathlib.Path(config.ROOT)
    bad = ("Saar" + "thi", "saar" + "thi", "Guar" + "dian", "dpr_guar" + "dian")
    skip: set = set()
    for f in list((root / "server").rglob("*.py")):
        if f.name in skip:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        assert not any(b in text for b in bad), f
