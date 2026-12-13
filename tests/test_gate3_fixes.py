"""Gate 3B fixes: spreadsheet range abuse (B-2), eviction of active reviews and per-address copy creation (M-1).

@module   tests.test_gate3_fixes
@layer    api
@stability stable
"""

from __future__ import annotations

import json
import time
import tracemalloc

import pytest

from tests.conftest import HEADERS_L1, purge_sample_copies


# ------------------------------------------------------------------------------------------------ B-2: A1 notation


@pytest.mark.parametrize("bad", ["", " A1", "A1 ", "a1", "A0", "A01", "A1:B2:C3", "A:B", "1:5", "A1:", ":A1", "Sheet1!A1", "AAAA1",
                                 "XFE1", "A1048577", "A9999999999", "A1;B2", "A1,B2", "=A1", "A1:B2\n", "١A1"])
def test_range_notation_is_strict(bad):
    from server import dataset

    with pytest.raises(ValueError):
        dataset.parse_range(bad)


@pytest.mark.parametrize("ok,box", [("B5", (2, 5, 2, 5)), ("B5:J5", (2, 5, 10, 5)), ("$B$5:$J$9", (2, 5, 10, 9)), ("J9:B5", (2, 5, 10, 9)),
                                    ("XFD1048576", (16384, 1048576, 16384, 1048576))])
def test_range_notation_accepts_a1(ok, box):
    from server import dataset

    assert dataset.parse_range(ok) == box


def test_every_range_the_review_cites_is_valid_and_within_the_cited_limits():
    from server import dataset, showcase

    cited = showcase.cited_ranges(showcase.source())
    assert len(cited) > 300
    for _doc, _sheet, rng in cited:
        dataset.check_range_size(rng, True)
        assert showcase.is_cited_range(_doc, _sheet, rng)
    assert not showcase.is_cited_range("d_boq", "Forest-LA", "A1:AN60000")


def test_oversize_ranges_are_refused_before_anything_is_opened(monkeypatch):
    import openpyxl

    from server import dataset

    def never(*a, **k):
        raise AssertionError("a workbook must not be opened for a refused range")

    monkeypatch.setattr(openpyxl, "load_workbook", never)
    for rng, cited in (("A1:AN60000", True), ("A1:AN60000", False), ("A1:A401", True), ("A1:BJ2", True), ("A1:A61", False), ("A1:AE2", False),
                       ("A1:XFD1048576", True)):
        t0 = time.perf_counter()
        tracemalloc.start()
        with pytest.raises(dataset.RangeTooLarge) as e:
            dataset.xlsx_view(__import__("pathlib").Path("nonexistent.xlsx"), "S", rng, cited=cited)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert time.perf_counter() - t0 < 0.5 and peak < 2_000_000, (rng, peak)
        assert "rows" in str(e.value) and "ask for a smaller range" in str(e.value)


# ------------------------------------------------------------------------------------------------ B-2: the route


@pytest.fixture()
def sheet_doc(tmp_path, monkeypatch):
    """A registered spreadsheet document (not a real dataset file) with 500 rows by 40 columns."""
    import openpyxl

    from server import audit, config, dataset, ratelimit, showcase
    from server.api import runs

    monkeypatch.setattr(config, "STORE", tmp_path / "store")
    p = tmp_path / "book.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data"
    for r in range(1, 501):
        for c in range(1, 41):
            ws.cell(row=r, column=c, value=r * 1000 + c)
    wb.save(p)
    monkeypatch.setattr(dataset, "known", lambda d: d == "d_test")
    monkeypatch.setattr(dataset, "path_of", lambda d: p)
    monkeypatch.setattr(dataset, "doc", lambda d: {"kind": "xlsx"})
    monkeypatch.setattr(showcase, "is_cited_range", lambda d, s, r: (s, r) == ("Data", "A1:AN300"))
    ratelimit.reset()
    audit.reset_head()  # the access log chain belongs to the store it was written in
    yield p
    ratelimit.reset()
    monkeypatch.undo()
    audit.reset_head()


def _view(client, rng, sheet="Data"):
    return client.post("/api/page/view", headers=HEADERS_L1, json={"docid": "d_test", "sheet": sheet, "range": rng})


def test_the_view_route_refuses_the_gate3_attack_range_with_a_clear_400(client, sheet_doc, monkeypatch):
    import openpyxl

    monkeypatch.setattr(openpyxl, "load_workbook", lambda *a, **k: (_ for _ in ()).throw(AssertionError("opened")))
    t0 = time.perf_counter()
    tracemalloc.start()
    r = _view(client, "A1:AN60000")
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert r.status_code == 400 and r.json["code"] == "range_too_large" and "60000 rows by 40 columns" in r.json["error"]
    assert time.perf_counter() - t0 < 1.0 and peak < 5_000_000 and len(r.data) < 1000  # no read, no memory, no big answer
    for rng in ("A1:AN20000", "A1:XFD1048576", "A1:B2:C3", "Sheet!A1", "a1", "A:A"):
        assert _view(client, rng).status_code == 400, rng
    for sheet in ("", "x" * 200, "bad\x00name"):
        assert _view(client, "A1:B2", sheet=sheet).status_code == 400
    assert client.post("/api/page/view", headers=HEADERS_L1, json={"docid": "d_test", "sheet": ["Data"], "range": 5}).status_code == 400


def test_a_small_slice_and_a_cited_range_are_served_within_the_byte_cap(client, sheet_doc):
    small = _view(client, "B5:J9")
    assert small.status_code == 200 and small.json["rows"][0]["r"] == 2 and small.json["kind"] == "xlsx"
    cited = _view(client, "A1:AN300")  # a range the review cites: up to 400 x 60
    assert cited.status_code == 200 and len(cited.data) < 2 * 1048576
    assert len(cited.json["rows"]) == 303 and any(c["in_range"] for c in cited.json["rows"][3]["cells"])
    assert _view(client, "A1:B80").status_code == 400  # not cited: slice limit (60 rows)


def test_the_response_size_is_capped(client, sheet_doc, monkeypatch):
    from server import config

    monkeypatch.setattr(config, "SHEET_VIEW_MAX_BYTES", 20_000)
    r = _view(client, "A1:AN300")
    assert r.status_code == 400 and r.json["code"] == "range_too_large" and "larger than" in r.json["error"]


def test_the_view_caches_are_bounded_by_bytes_least_recently_used_first(client, sheet_doc, monkeypatch, tmp_path):
    import os

    from server import config

    monkeypatch.setattr(config, "SHEET_SLICE_CACHE_MAX_MB", 0.03)  # about 30 KB
    d = tmp_path / "store" / "cache" / "xlsx_slices"
    first = _view(client, "A1:C3")
    assert first.status_code == 200
    kept = next(d.glob("*.json"))
    for i in range(2, 40):
        assert _view(client, f"A{i}:H{i + 5}").status_code == 200
        os.utime(kept, None)  # the first view keeps being used
    total = sum(f.stat().st_size for f in d.glob("*.json"))
    assert total <= 0.03 * 1048576 + 4096, total
    assert len(list(d.glob("*.json"))) < 38  # older ones were removed
    assert kept.exists(), "the recently used view survives"
    from server import dataset

    (tmp_path / "store" / "cache" / "xlsx").mkdir(parents=True, exist_ok=True)
    prepared = tmp_path / "store" / "cache" / "xlsx" / "keep.json"
    prepared.write_text("{}")
    dataset.trim_caches()
    assert prepared.exists()  # a flood of odd ranges never removes a prepared view


def test_uncached_workbook_reads_are_rate_limited_but_stored_views_are_free(client, sheet_doc, monkeypatch):
    from server import config, ratelimit

    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 0.1)  # 9 uncached reads a minute (240 views a minute become 24)
    ratelimit.reset()
    codes = [_view(client, f"A{i}:B{i}").status_code for i in range(1, 13)]
    assert codes.count(429) >= 3 and codes[0] == 200
    again = [_view(client, "A1:B1").status_code for _ in range(5)]  # stored: no workbook read, no charge
    assert again == [200] * 5


# ------------------------------------------------------------------------------------------------ M-1: copies


def _fake_copy(store, rid, owner, age_s, size=200):
    p = store / "runs" / f"{rid}.json"
    p.write_text(json.dumps({"id": rid, "schema": "v2", "sample_copy": True, "owner": "evaluator", "owner_key": owner, "pad": "x" * size}))
    t = time.time() - age_s
    import os

    os.utime(p, (t, t))
    return p


@pytest.fixture()
def tiny_store(tmp_path, monkeypatch):
    from server import audit, config, lastseen

    audit.reset_head()
    st = tmp_path / "store"
    (st / "runs").mkdir(parents=True)
    monkeypatch.setattr(config, "STORE", st)
    monkeypatch.setattr(lastseen, "_LOADED", None)
    monkeypatch.setattr(lastseen, "TOUCH_EVERY_S", 0.0)
    yield st
    monkeypatch.undo()
    audit.reset_head()


def test_a_judges_review_survives_300_more_visitors(tiny_store):
    """Gate 3B M-1: the review made first used to 404 after 300 more visitors; with the default allowance it does not."""
    from server import config, retention

    judge = _fake_copy(tiny_store, "aa" * 5, "judge" * 7, age_s=3 * 3600)
    for i in range(300):
        _fake_copy(tiny_store, f"{i:010x}", f"{i:032x}", age_s=60 + i)
        retention.prune_samples()
    assert judge.exists()
    assert len(list((tiny_store / "runs").glob("*.json"))) == 301 <= config.SAMPLE_COPIES_KEPT
    assert config.SAMPLE_TTL_HOURS >= 168  # a judge may come back a week later


def test_when_the_allowance_is_exceeded_the_idle_copies_go_before_the_active_ones(tiny_store, monkeypatch):
    from server import config, lastseen, retention
    from server.api import state

    monkeypatch.setattr(config, "SAMPLE_COPIES_KEPT", 20)
    judge = _fake_copy(tiny_store, "bb" * 5, "judge" * 7, age_s=5 * 3600)
    idle = _fake_copy(tiny_store, "cc" * 5, "idle" * 8, age_s=4 * 3600)
    for i in range(40):
        _fake_copy(tiny_store, f"{i:010x}", f"{i:032x}", age_s=30 + i)
        if i % 5 == 0:
            state.load_run_ro("bb" * 5)  # the judge opens their review now and then
        retention.prune_samples()
    assert judge.exists() and not idle.exists()
    assert len(list((tiny_store / "runs").glob("*.json"))) <= 20
    assert lastseen.seen("bb" * 5) > time.time() - 60
    lastseen.flush(force=True)
    assert json.loads((tiny_store / "last_seen.json").read_text())["bbbbbbbbbb"] > 0


def test_reading_a_review_does_not_change_its_file(tiny_store):
    import os

    from server.api import state

    p = _fake_copy(tiny_store, "dd" * 5, "o" * 32, age_s=100)
    before = (p.stat().st_mtime_ns, p.stat().st_size)
    state.load_run_ro("dd" * 5)
    assert (p.stat().st_mtime_ns, p.stat().st_size) == before and os.path.exists(p)


def test_copies_idle_for_a_week_are_removed_and_active_ones_kept(tiny_store):
    from server import config, retention

    old = _fake_copy(tiny_store, "ee" * 5, "o" * 32, age_s=(config.SAMPLE_TTL_HOURS + 1) * 3600)
    recent = _fake_copy(tiny_store, "ff" * 5, "p" * 32, age_s=6 * 24 * 3600)
    retention.prune_samples()
    assert recent.exists() and not old.exists()


def test_new_copies_per_address_are_limited_with_an_honest_message_and_returning_visitors_are_not(app, monkeypatch):
    from server import config, ratelimit

    purge_sample_copies()
    ratelimit.reset()
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 1.0)
    monkeypatch.setattr(config, "SAMPLE_NEW_PER_IP_HOUR", 3)
    try:
        first = app.test_client()
        env = {"REMOTE_ADDR": "203.0.113.7"}
        assert first.get("/evaluate", environ_overrides=env).status_code == 302
        for _ in range(3):
            assert first.get("/evaluate", environ_overrides=env).status_code == 302  # the same visitor: nothing new
        assert app.test_client().get("/evaluate", environ_overrides=env).status_code == 302
        assert app.test_client().get("/evaluate", environ_overrides=env).status_code == 302
        r = app.test_client().get("/evaluate", environ_overrides=env)
        assert r.status_code == 429 and "Retry-After" in r.headers
        text = r.get_data(as_text=True)
        assert "3 new sample reviews this hour" in text and "existing review is kept" in text and "minute" in text
        assert first.get("/evaluate", environ_overrides=env).status_code == 302  # the first visitor still gets in
        assert app.test_client().get("/evaluate", environ_overrides={"REMOTE_ADDR": "203.0.113.8"}).status_code == 302  # another address
    finally:
        ratelimit.reset()
        purge_sample_copies()


def test_an_active_judge_keeps_their_review_through_a_real_crowd(app, monkeypatch):
    """End to end through the HTTP routes with a small allowance: the judge reads their review between other visitors."""
    from server import config, lastseen, ratelimit

    purge_sample_copies()
    ratelimit.reset()
    monkeypatch.setattr(config, "SAMPLE_COPIES_KEPT", 5)
    monkeypatch.setattr(lastseen, "TOUCH_EVERY_S", 0.0)
    try:
        judge = app.test_client()
        loc = judge.get("/evaluate", environ_overrides={"REMOTE_ADDR": "198.51.100.1"}).headers["Location"]
        rid, token = loc.split("/")[2], loc.split("#t=")[1].split("&")[0]
        auth = {"Authorization": "Bearer " + token}
        assert judge.get(f"/api/v2/reviews/{rid}", headers=auth).status_code == 200
        first_other = None
        for i in range(2, 9):
            c = app.test_client()
            l2 = c.get("/evaluate", environ_overrides={"REMOTE_ADDR": f"198.51.100.{i}"}).headers["Location"]
            first_other = first_other or (l2.split("/")[2], {"Authorization": "Bearer " + l2.split("#t=")[1].split("&")[0]})
            assert judge.get(f"/api/v2/reviews/{rid}", headers=auth).status_code == 200, f"judge lost their review after visitor {i}"
        assert app.test_client().get(f"/api/v2/reviews/{first_other[0]}", headers=first_other[1]).status_code in (401, 403, 404)  # an idle one went
    finally:
        ratelimit.reset()
        purge_sample_copies()


def test_a_nul_byte_in_a_static_path_is_a_404_not_a_500(anon_client):
    """Gate 3B m-1."""
    for path in ("/%00", "/main-ABCD1234.js%00", "/chunks/%00.js", "/a%00b/c"):
        assert anon_client.get(path).status_code == 404, path


def test_no_printout_contains_a_python_dict_or_a_raw_token(app):
    """Gate 3A: the review summary dumped 24 dict reprs; no printout may show a dict, [object Object], None or NaN as text."""
    import re

    from server import ratelimit

    purge_sample_copies()
    ratelimit.reset()
    c = app.test_client()
    loc = c.get("/evaluate", environ_overrides={"REMOTE_ADDR": "192.0.2.50"}).headers["Location"]
    rid, token = loc.split("/")[2], loc.split("#t=")[1].split("&")[0]
    h = {"Authorization": "Bearer " + token}
    try:
        for art in ("observation-list", "decision-note", "decision-record", "review-summary"):
            r = c.get(f"/api/v2/reviews/{rid}/print/{art}", headers=h)
            assert r.status_code == 200, art
            html = r.get_data(as_text=True)
            text = re.sub(r"<style.*?</style>", "", html, flags=re.S)
            text = re.sub(r"<[^>]+>", " ", text)
            for bad in (r"\{['&#]", r"'(id|text|from)'\s*:", r"&#39;(id|text|from)&#39;", r"\[object Object\]", r"\bNaN\b", r"\bundefined\b"):
                assert not re.search(bad, text), (art, bad, re.search(bad, text).group(0))
        summary = c.get(f"/api/v2/reviews/{rid}/print/review-summary", headers=h).get_data(as_text=True)
        assert "could not be run: " in summary and "Visual check of every superelevation diagram" in summary
        titles = re.findall(r'<p class="l2">(.*?)</p>', summary)
        assert titles and not re.search(r"(Draft DPR R1).*\1", titles[0])
        assert "class=\"l3\"" in summary and not re.search(r"\bPIU, PIU\b", summary)
    finally:
        purge_sample_copies()


# ------------------------------------------------------------------------------------------------ guided route: decisions travel


def test_a_decision_at_level_1_is_in_the_level_2_and_3_copies_with_its_history(app):
    """Gate 3A minor: accept F-01 as the Project Director, then view as the Regional Officer: the decision and its history are there."""
    from server import ratelimit

    purge_sample_copies()
    ratelimit.reset()
    c = app.test_client()
    loc = c.get("/evaluate?as=pd", environ_overrides={"REMOTE_ADDR": "192.0.2.61"}).headers["Location"]
    rid, token = loc.split("/")[2], loc.split("#t=")[1].split("&")[0]
    h = {"Authorization": "Bearer " + token}
    try:
        r = c.post(f"/api/v2/reviews/{rid}/observations/F-01/decision", headers=h, json={"action": "accept", "reason_code": "ACC-01", "reason_text": "Confirmed against the cited page."})
        assert r.status_code == 200, r.json
        for role, level in (("ro-ro", 2), ("hq-pde", 3)):
            act = c.post("/api/v2/act-as", headers=h, json={"role": role})
            assert act.status_code == 200, act.json
            h2 = {"Authorization": "Bearer " + act.json["token"]}
            vid = act.json["sample_id"]
            assert vid and vid != rid
            obs = c.get(f"/api/v2/reviews/{vid}/observations/F-01", headers=h2).json
            assert obs["decisions"]["1"]["what"] == "accept" and obs["decisions"]["1"]["by"]["level"] == 1, obs["decisions"]  # the Level 1 decision
            assert obs["status"]["level"] == level and obs["status"]["code"] == "to_decide"  # this level still has its own to make
            hist = c.get(f"/api/v2/reviews/{vid}/history", headers=h2).json
            assert any(e.get("what") == "accept" and (e.get("on") or {}).get("object_id") == "F-01" for e in hist["events"]), role
            page = c.get(f"/api/v2/reviews/{vid}/print/decision-record", headers=h2).get_data(as_text=True)
            assert "Accepted" in page or "accepted" in page
            assert hist["record_check"]["ok"], hist["record_check"]
    finally:
        purge_sample_copies()


def test_a_burst_of_20_new_visitors_is_served_in_seconds(app):
    """Gate 3A burst: 20 visitors at once (own copy, then their Overview data). The server part must finish well inside 5 s each."""
    import concurrent.futures as cf

    from server import ratelimit

    purge_sample_copies()
    ratelimit.reset()

    def visit(i, wave=0):
        t0 = time.perf_counter()
        c = app.test_client()
        loc = c.get("/evaluate", environ_overrides={"REMOTE_ADDR": f"198.18.{wave}.{i + 1}"}).headers["Location"]
        rid, token = loc.split("/")[2], loc.split("#t=")[1].split("&")[0]
        r = c.get(f"/api/v2/reviews/{rid}", headers={"Authorization": "Bearer " + token})
        return r.status_code, time.perf_counter() - t0

    try:
        _, base = visit(0, wave=9)  # one visitor alone: what a visit costs on this machine right now
        for wave in (0, 1):  # a loaded machine may stall one wave
            with cf.ThreadPoolExecutor(20) as ex:
                out = list(ex.map(lambda i: visit(i, wave), range(20)))
            assert [s for s, _ in out] == [200] * 20
            times = sorted(t for _, t in out)
            p95 = times[int(0.95 * len(times)) - 1]
            if p95 <= 25 * base:  # 20 visits share one interpreter, so ~20x a lone visit is the floor; a copy that became O(n) in visitors would exceed this
                break
        assert p95 <= 25 * base, (p95, base, times)
        assert p95 < 12.0, p95  # absolute sanity bound for a loaded machine; the 5 s target is measured in the browser run
    finally:
        purge_sample_copies()


# ------------------------------------------------------------------------------------------------ one number for "structures differ"


def test_structures_that_differ_have_one_definition_everywhere():
    """Gate 3A #6: the Overview said 20 and the Corridor 21. The server's DIFF_STATES, the Corridor's and the desk's are the same set."""
    import pathlib
    import re

    from server import reviews, showcase

    js = (pathlib.Path(__file__).resolve().parent.parent / "ui" / "src" / "features" / "corridor" / "model.js").read_text(encoding="utf-8")
    listed = re.search(r"export const DIFF_STATES = \[([^\]]*)\]", js).group(1)
    assert tuple(re.findall(r'"([A-Z_]+)"', listed)) == reviews.DIFF_STATES
    run = showcase.source()
    counts = reviews.counts(run, reviews.observations(run))
    states = [(s.get("agreement") or {}).get("state") for s in reviews.adapt(run).get("structures") or []]
    assert counts["structures_differ"] == sum(1 for s in states if s in reviews.DIFF_STATES) == 21
    assert counts["structures"] == len(states) == 215
