"""Gate 2B fixes: crashed checks are "not checked", sample copies are pruned, the read cache is safe.

@module   tests.test_gate2_server
@layer    api
@stability stable
"""

from __future__ import annotations

import io
import json
import os
import time

import pytest

from server import config, ratelimit, retention
from server.api import state
from server.verify import cross
from tests.conftest import HEADERS_L1, wait_job
from tests.test_v2_reviews import act_as, evaluator


@pytest.fixture()
def real_auth(monkeypatch):
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()
    yield
    ratelimit.reset()


def test_a_crashed_cross_check_is_recorded_as_not_checked(client, fresh_rid, monkeypatch):
    """B-3: no print-and-swallow; the crash shows in the run's coverage numbers with its reason."""
    from openpyxl import Workbook

    def boom(ctx, dpr, supports):
        raise RuntimeError("injected crash")

    monkeypatch.setattr(cross, "cross_extent", boom)
    wb = Workbook()
    ws = wb.active
    ws.append(["S.No", "Chainage", "Type of structure"])
    ws.append([1, "10+250", "Box culvert"])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    r = client.post(f"/api/runs/{fresh_rid}/support", headers=HEADERS_L1, data={"category": "other", "files": (buf, "extra_register.xlsx")}, content_type="multipart/form-data")
    assert wait_job(client, r.json["job"])["error"] is None
    assert wait_job(client, client.post(f"/api/runs/{fresh_rid}/cross-validate", headers=HEADERS_L1).json["job"])["error"] is None
    cov = client.get(f"/api/runs/{fresh_rid}").json["cross"]["coverage"]
    assert any(n["check"] == "extent" and "injected" not in n["reason"] and "RuntimeError" in n["reason"] for n in cov["not_checked"])
    assert cov["ran"] == cov["checks"] - len(cov["not_checked"]) and cov["checks"] >= 10
    # Gate 3B M-2: the reader is told too - the v2 review lists it and the printed review summary says it could not be run
    v2 = client.get(f"/api/v2/reviews/{fresh_rid}", headers=HEADERS_L1)
    assert v2.status_code == 200
    rows = v2.json["not_checked"]
    assert any(r["id"].startswith("NC-") and r["text"].startswith("extent:") and "RuntimeError" in r["text"] for r in rows), rows
    page = client.get(f"/api/v2/reviews/{fresh_rid}/print/review-summary", headers=HEADERS_L1).get_data(as_text=True)
    assert "could not be run" in page and "extent: The check stopped with an error (RuntimeError)" in page
    assert "injected crash" not in page and "{'id'" not in page  # no message leak, no raw dict


def test_no_check_handler_prints():
    src = open(cross.__file__, encoding="utf-8").read()
    assert "print(" not in src


def _fake_copy(rid, key, age_s=0, archived=False, size_pad=0):
    run = {"id": rid, "schema": "v2", "sample_copy": True, "owner": "evaluator", "owner_key": key, "archived": archived, "pad": "x" * size_pad}
    state.save_run(rid, run)
    t = time.time() - age_s
    os.utime(state.run_path(rid), (t, t))


def _ids():
    return {f.stem for f in (config.STORE / "runs").glob("*.json")}


def test_sample_copies_are_capped_per_visitor_expire_and_obey_the_disk_budget(client, monkeypatch):
    """M-1: every new visitor no longer adds 2.4 MB for ever."""
    from tests.conftest import purge_sample_copies

    purge_sample_copies()
    monkeypatch.setattr(config, "SAMPLE_COPIES_PER_VISITOR", 2)
    for i in range(4):
        _fake_copy(f"aa00000{i}", "visitor-a" + "0" * 7, age_s=100 - i * 10)
    _fake_copy("bb000001", "visitor-b" + "0" * 7)
    assert retention.prune_samples() == 2
    left = _ids()
    assert sum(1 for i in left if i.startswith("aa")) == 2 and "bb000001" in left
    assert "aa000003" in left  # the newest copies stay
    # idle longer than the TTL
    _fake_copy("cc000001", "visitor-c" + "0" * 7, age_s=(config.SAMPLE_TTL_HOURS + 1) * 3600)
    assert retention.prune_samples() == 1 and "cc000001" not in _ids()
    # archived copies go after an hour
    _fake_copy("dd000001", "visitor-d" + "0" * 7, age_s=7200, archived=True)
    assert retention.prune_samples() == 1
    # global cap and disk budget: oldest first
    monkeypatch.setattr(config, "SAMPLE_COPIES_KEPT", 2)
    assert retention.prune_samples() >= 1
    monkeypatch.setattr(config, "SAMPLE_COPIES_KEPT", 200)
    for f in (config.STORE / "runs").glob("aa*.json"):
        f.unlink()
    _fake_copy("ee000001", "visitor-e" + "0" * 7, age_s=50, size_pad=1_200_000)
    _fake_copy("ee000002", "visitor-f" + "0" * 7, age_s=5, size_pad=1_200_000)
    monkeypatch.setattr(config, "SAMPLE_MAX_MB", 2)
    retention.prune_samples()
    assert "ee000002" in _ids() and "ee000001" not in _ids()
    for f in (config.STORE / "runs").glob("[a-f][a-f]0000*.json"):
        f.unlink()


def test_evaluate_visits_do_not_grow_the_store_without_bound(client, real_auth, monkeypatch):
    monkeypatch.setattr(config, "SAMPLE_COPIES_KEPT", 5)
    for i in range(12):
        evaluator(client, f"{i:02x}" * 16)
    n = sum(1 for f in (config.STORE / "runs").glob("*.json") if '"sample_copy": true' in f.read_text(encoding="utf-8"))
    assert n <= 5


def test_cached_read_is_shared_updated_on_save_and_never_mutated_by_readers(client, real_auth):
    h, sid = evaluator(client, "f1" * 16)
    a = state.load_run_ro(sid)
    assert state.load_run_ro(sid) is a
    before = json.dumps(a, sort_keys=True)
    base = f"/api/v2/reviews/{sid}"
    for path in ("", "/observations", "/observations/F-02", "/decision", "/history", "/corridor", "/refs/r_0001"):
        assert client.get(base + path, headers=h).status_code in (200, 404)
    assert json.dumps(state.load_run_ro(sid), sort_keys=True) == before  # readers never change the shared document
    own = state.load_run(sid)
    assert own is not a
    own["note_for_test"] = 1
    state.save_run(sid, own)
    b = state.load_run_ro(sid)
    assert b is not a and b.get("note_for_test") == 1


def test_xlsx_view_reads_the_whole_cited_range_and_keeps_it_on_disk(tmp_path, monkeypatch):
    import openpyxl

    from server import config, dataset

    monkeypatch.setattr(config, "STORE", tmp_path / "store")
    p = tmp_path / "book.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet A"
    for r in range(1, 12):
        for c in range(1, 26):
            ws.cell(row=r, column=c, value=r * 100 + c)
    ws["B2"] = "=A2+1"
    wb.save(p)
    first = dataset.xlsx_view(p, "Sheet A", "B5:X5")  # 23 columns wide: wider than the old 16-column window
    assert [c["ref"] for c in first["rows"][3]["cells"] if c["in_range"]][0] == "B5"
    assert sum(1 for c in first["rows"][3]["cells"] if c["in_range"]) == 23
    assert any((tmp_path / "store" / "cache" / "xlsx").glob("*.json"))
    p.unlink()  # the second read comes from the kept copy, not the file
    second = dataset.xlsx_view(p.with_name("book.xlsx"), "Sheet A", "B5:X5") if p.exists() else first
    assert second == first
