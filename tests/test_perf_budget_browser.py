"""Measured speed budgets in real Chrome with the network and the CPU throttled (opt-in, slow).

@module   tests.test_perf_budget_browser
@layer    ui
@stability stable

Opt-in (needs Chrome, Playwright, the built UI in ``ui/dist`` and the NH-753B dataset folder)::

    DRISHTI_E2E=1 python -m pytest tests/test_perf_budget_browser.py -s
    DRISHTI_E2E=1 UPDATE_PERF=1 python -m pytest tests/test_perf_budget_browser.py -s     # also write tests/perf_results.json

A fresh server is started on a free port with a temporary store; the pages the journeys touch are prepared first, as
``python -m server.prepare`` does in production. Chrome runs with the plan's throttled profile (1.6 Mbps down, 750 kbps up,
300 ms round trip, 4x CPU slowdown; CDP ``Network.emulateNetworkConditions`` and ``Emulation.setCPUThrottlingRate``), a cold
HTTP cache and a new visitor in every run; the median of :data:`RUNS` runs is compared with the budgets of
``docs/PERFORMANCE.md`` (``tests/perf_budget.json``). Journeys, as in the plan:

* ENTRY  URL -> the sourced finding (F-02 with its "DPR p. 27" link) visible on the entry screen;
* J1     the same journey plus the click on "Open the NH-753B review" -> the first Critical row of the Overview with its source;
* J2     click F-02 -> the cited page image on screen and decoded.

Network figures are Chrome's own (encoded bytes of every response, requests per segment, longest chain of sequential
requests). Not modelled by CDP throttling: TCP/TLS set-up, HTTP/2, a real tunnel (see docs/PERFORMANCE.md, "Limits").
"""

from __future__ import annotations

import json
import os
import pathlib
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from typing import Any, Dict, List

import pytest

from tests.test_e2e_review_workspace import _free_port

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUDGET = json.loads((ROOT / "tests" / "perf_budget.json").read_text(encoding="utf-8"))
pytestmark = pytest.mark.skipif(os.environ.get("DRISHTI_E2E") != "1", reason="browser checks are opt-in: set DRISHTI_E2E=1")
RUNS = int(os.environ.get("PERF_RUNS", "3"))
PROFILES = {"throttled": dict(latency=300, down=1.6e6 / 8, up=750e3 / 8, cpu=4), "broadband": dict(latency=0, down=-1, up=-1, cpu=1)}
INIT = """
window.__pm={paint:{},lcp:0,long:[],cls:0};
new PerformanceObserver(l=>{for(const e of l.getEntries())window.__pm.paint[e.name]=e.startTime}).observe({type:'paint',buffered:true});
new PerformanceObserver(l=>{for(const e of l.getEntries())window.__pm.lcp=e.startTime}).observe({type:'largest-contentful-paint',buffered:true});
new PerformanceObserver(l=>{for(const e of l.getEntries())window.__pm.long.push([e.startTime,e.duration])}).observe({type:'longtask',buffered:true});
new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.__pm.cls+=e.value}).observe({type:'layout-shift',buffered:true});
"""
FINDING = "a.source-ref:has-text('DPR p. 27')"


@pytest.fixture(scope="module")
def server():
    """A server with the journeys' pages prepared (temporary store, dataset folder from the environment or the default)."""
    from server import dataset

    if dataset.root() is None:
        pytest.skip("NH-753B dataset folder not available")
    if not (ROOT / "ui" / "dist" / "manifest.json").exists():
        pytest.skip("UI not built (run ui/build.sh)")
    store = os.environ.get("DRISHTI_PERF_STORE") or tempfile.mkdtemp(prefix="drishti_perf_")
    env = {**os.environ, "DRISHTI_STORE": store, "DRISHTI_SECRET": "perf-secret", "DRISHTI_DATASET_DIR": str(dataset.root()), "DRISHTI_ALLOW_HEADER_AUTH": "0",
           "DRISHTI_MOCK_LLM": "1", "DRISHTI_PREPARE": "0", "RATE_LIMIT_SCALE": "50", "PYTHONPATH": str(ROOT)}
    env.pop("GEMINI_API_KEY", None)
    subprocess.run([sys.executable, "-m", "server.prepare", "--pages", "--first", "12"], cwd=str(ROOT), env=env, check=True, timeout=900)
    port = _free_port()
    proc = subprocess.Popen([sys.executable, "-c", f"from server.app import app; app.run(host='127.0.0.1', port={port}, threaded=True)"], cwd=str(ROOT), env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    import urllib.request

    for _ in range(120):
        try:
            urllib.request.urlopen(url + "/api/health", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    else:
        proc.kill()
        pytest.fail("server did not start")
    yield url
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


class Net:
    """Chrome DevTools network recorder: one record per request, labelled with the journey segment it belongs to."""

    def __init__(self, cdp, base: str) -> None:
        """Subscribe to the network events of ``cdp``."""
        self.r: Dict[str, Dict[str, Any]] = {}
        self.seg = "entry"
        self.inflight = 0
        self.last = time.perf_counter()
        self.base = base
        cdp.on("Network.requestWillBeSent", self._req)
        cdp.on("Network.responseReceived", self._resp)
        cdp.on("Network.loadingFinished", self._fin)
        cdp.on("Network.loadingFailed", self._fail)

    def _req(self, e):
        if e["request"]["url"].startswith(("blob:", "data:")):
            return
        self.inflight += 1
        self.last = time.perf_counter()
        self.r[e["requestId"]] = {"url": e["request"]["url"].replace(self.base, ""), "t0": e["timestamp"], "seg": self.seg, "method": e["request"]["method"]}

    def _resp(self, e):
        r = self.r.get(e["requestId"])
        if r:
            h = {k.lower(): v for k, v in e["response"]["headers"].items()}
            r.update(status=e["response"]["status"], enc=h.get("content-encoding"), cc=h.get("cache-control"), page_cache=h.get("x-page-cache"),
                     cached=bool(e["response"].get("fromDiskCache")))

    def _fin(self, e):
        r = self.r.get(e["requestId"])
        if r:
            r["t1"], r["bytes"] = e["timestamp"], e["encodedDataLength"]
            self.inflight -= 1
            self.last = time.perf_counter()

    def _fail(self, e):
        if e["requestId"] in self.r:
            self.inflight -= 1

    def settle(self, quiet: float = 0.8, timeout: float = 60) -> None:
        """Wait until nothing has been in flight for ``quiet`` seconds."""
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout and not (self.inflight <= 0 and time.perf_counter() - self.last > quiet):
            time.sleep(0.05)

    def seg_of(self, *names: str) -> List[Dict[str, Any]]:
        """Finished requests of the given segments, in start order."""
        return sorted([r for r in self.r.values() if r["seg"] in names and "t1" in r], key=lambda r: r["t0"])


def depth(reqs: List[Dict[str, Any]]) -> int:
    """Longest chain of requests where each starts after the previous finished (an upper bound on sequential round trips)."""
    d: List[int] = []
    for i, r in enumerate(reqs):
        d.append(1 + max([d[j] for j in range(i) if reqs[j]["t1"] <= r["t0"] + 1e-6] or [0]))
    return max(d or [0])


def repeats(reqs: List[Dict[str, Any]]) -> List[str]:
    """URLs that crossed the network more than once (answers from the browser's own memory cache have 0 bytes and do not count)."""
    return [u for u, n in Counter(r["url"] for r in reqs if r["bytes"] > 0 and r["method"] == "GET").items() if n > 1]


def one_run(browser, base: str, profile: str) -> Dict[str, Any]:
    """Run ENTRY, J1 and J2 once in a new context; return the metrics."""
    p = PROFILES[profile]
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script(INIT)
    pg = ctx.new_page()
    cdp = ctx.new_cdp_session(pg)
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditions", dict(offline=False, latency=p["latency"], downloadThroughput=p["down"], uploadThroughput=p["up"]))
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": p["cpu"]})
    errors: List[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    net = Net(cdp, base)
    m: Dict[str, Any] = {}
    t0 = time.perf_counter()
    pg.goto(base + "/", wait_until="commit")
    pg.locator(FINDING).first.wait_for(timeout=120000)
    m["entry_s"] = time.perf_counter() - t0
    net.settle()
    pm = pg.evaluate("window.__pm")
    m.update(fcp_s=pm["paint"].get("first-contentful-paint", 0) / 1000, lcp_s=pm["lcp"] / 1000, cls=pm["cls"])
    m["entry_bytes"] = sum(r["bytes"] for r in net.seg_of("entry"))
    net.seg = "click"
    t1 = time.perf_counter()
    pg.get_by_role("link", name="Open the NH-753B review").click()
    pg.locator("tr.ov__critrow .source-ref").first.wait_for(timeout=120000)
    m["click_s"] = time.perf_counter() - t1
    net.settle()
    j1 = net.seg_of("entry", "click")
    m.update(j1_bytes=sum(r["bytes"] for r in j1), j1_requests=len(j1), j1_depth=depth(j1))
    net.seg = "j2"
    t2 = time.perf_counter()
    pg.get_by_role("link", name="F-02", exact=True).first.click()
    pg.locator(".od__title").wait_for(timeout=120000)
    pg.wait_for_function("() => { const i = document.querySelector('.sp__page img'); return i && i.complete && i.naturalWidth > 0; }", timeout=180000)
    m["image_s"] = time.perf_counter() - t2
    net.settle()
    j2 = net.seg_of("j2")
    pages = [r for r in j2 if "/pages/" in r["url"]]
    m.update(j2_bytes=sum(r["bytes"] for r in j2), j2_requests=len(j2), page_urls=[r["url"].split("?")[0] for r in pages],
             page_bytes=[r["bytes"] for r in pages], page_renders=sum(1 for r in pages if r.get("page_cache") == "render"),
             j2_repeats=repeats(j2), j1_repeats=repeats(j1))
    m["long_max_ms"] = max([d for _t, d in pm["long"]] or [0])
    m["errors"] = errors[:3]
    ctx.close()
    return m


def median(runs: List[Dict[str, Any]], key: str) -> float:
    """Median of one numeric metric over the runs."""
    return statistics.median(r[key] for r in runs)


@pytest.fixture(scope="module")
def results(server):
    """Median metrics of :data:`RUNS` runs for each profile (the slow part, done once)."""
    sync = pytest.importorskip("playwright.sync_api")
    out: Dict[str, List[Dict[str, Any]]] = {}
    with sync.sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        for prof in PROFILES:
            out[prof] = [one_run(b, server, prof) for _ in range(RUNS)]
        b.close()
    summary = {prof: {k: round(median(rs, k), 3) for k in rs[0] if isinstance(rs[0][k], (int, float))} for prof, rs in out.items()}
    print("\nPERF", json.dumps(summary, indent=1))
    if os.environ.get("UPDATE_PERF") == "1":
        (ROOT / "tests" / "perf_results.json").write_text(json.dumps({"runs": RUNS, "median": summary}, indent=1), encoding="utf-8")
    return out


@pytest.mark.parametrize("profile", ["throttled", "broadband"])
def test_entry_finding_click_and_image_times(results, profile):
    runs, b = results[profile], BUDGET[profile]
    got = {k: median(runs, k) for k in ("entry_s", "click_s", "image_s")}
    for k, limit in b.items():
        if k in got:
            assert got[k] <= limit, f"{profile} {k}: median {got[k]:.2f}s over {RUNS} runs, budget {limit}s"
    assert not [e for r in runs for e in r["errors"]], "no console error in any run"


def test_entry_paint_and_layout_shift_on_the_throttled_profile(results):
    runs, b = results["throttled"], BUDGET["throttled"]
    assert median(runs, "fcp_s") <= b["fcp_s"] and median(runs, "lcp_s") <= b["lcp_s"]
    assert median(runs, "cls") <= b["cls"], "layout shift of the entry screen"


def test_wire_bytes_requests_and_depth(results):
    runs, b = results["throttled"], BUDGET["bytes_requests"]
    assert median(runs, "entry_bytes") <= b["entry_bytes"], "first load, URL to the entry screen usable"
    assert median(runs, "j1_bytes") <= b["j1_bytes"] and median(runs, "j2_bytes") <= b["j2_bytes"]
    assert median(runs, "j1_requests") <= b["j1_requests"] and median(runs, "j2_requests") <= b["j2_requests"]
    assert median(runs, "j1_depth") <= b["j1_depth"]


def test_no_url_is_requested_twice_and_no_page_is_fetched_twice_and_none_is_rendered(results):
    for r in results["throttled"] + results["broadband"]:
        assert not r["j2_repeats"] and not r["j1_repeats"], (r["j1_repeats"], r["j2_repeats"])
        assert len(r["page_urls"]) == len(set(r["page_urls"])), f"a page was fetched twice: {r['page_urls']}"
        assert r["page_renders"] == 0, "a page image was rendered on request (pdfium) instead of read from the prepared cache"
        assert all(n <= BUDGET["bytes_requests"]["page_kb"] * 1024 for n in r["page_bytes"]), r["page_bytes"]
