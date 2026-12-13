"""Every role's screens in real Chrome: no raw tokens, one readiness, one count, real axe on the screens that scrolled (Gate 3A).

@module   tests.test_roles_browser
@layer    ui
@stability stable

Opt-in (needs Chrome, Playwright, ui/dist, the NH-753B dataset folder and axe-core: ``python tests/fetch_axe.py``)::

    DRISHTI_E2E=1 python -m pytest tests/test_roles_browser.py -rs

A temporary server is started; each of the 16 roles signs in through ``/api/login`` and its screens are read as text.
"""

from __future__ import annotations

import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(os.environ.get("DRISHTI_E2E") != "1", reason="browser checks are opt-in: set DRISHTI_E2E=1")

#: Text that means a value was printed without being formatted.
RAW = re.compile(r"\[object Object\]|\bundefined\b|\bnull\b|\bNaN\b|\{'|'\w+':\s|\bTrue\b|\bFalse\b|<class |\bTraceback\b")
SCREENS = ("overview", "observations", "documents", "history", "decision", "corridor", "register")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def base_url():
    from server import dataset

    if dataset.root() is None:
        pytest.skip("NH-753B dataset folder not available")
    port = _free_port()
    env = {**os.environ, "DRISHTI_STORE": tempfile.mkdtemp(prefix="drishti_roles_"), "DRISHTI_SECRET": "roles-secret", "DRISHTI_DATASET_DIR": str(dataset.root()),
           "DRISHTI_ALLOW_HEADER_AUTH": "0", "DRISHTI_MOCK_LLM": "1", "DRISHTI_PREPARE": "0", "RATE_LIMIT_SCALE": "100", "PYTHONPATH": str(ROOT)}
    env.pop("GEMINI_API_KEY", None)
    proc = subprocess.Popen([sys.executable, "-c", f"from server.app import app; app.run(host='127.0.0.1', port={port}, threaded=True)"], cwd=str(ROOT), env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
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
    proc.wait(10)


@pytest.fixture(scope="module")
def browser():
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        yield b
        b.close()


def _login(base, role):
    import json

    req = urllib.request.Request(base + "/api/login", data=json.dumps({"id": role, "name": "Roles Test", "visitor": "ab" * 16}).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


def _context(browser, base, role, width=1440):
    out = _login(base, role)
    ctx = browser.new_context(viewport={"width": width, "height": 900})
    ctx.add_init_script(f"localStorage.setItem('drishti.token', {out['token']!r}); localStorage.setItem('drishti.visitor', {out['visitor']!r});")
    pg = ctx.new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" and "401" not in m.text else None)
    return ctx, pg, (out.get("sample") or {}).get("review_id")


def _text(pg, url, wait="main"):
    pg.goto(url)
    pg.locator(wait).first.wait_for(timeout=30000)
    pg.wait_for_timeout(700)
    return pg.evaluate("document.body.innerText")


ROLE_IDS = ["piu-pd", "piu-to", "ro-ro", "ro-gm", "ro-ja", "hq-pde", "hq-de", "hq-dprcell", "hq-td", "ext-prc", "ext-rsc", "l4-member", "l4-secy", "l4-fin", "l4-advisor", "chairman"]


@pytest.mark.parametrize("role", ROLE_IDS)
def test_no_raw_token_on_any_screen_of_the_role(browser, base_url, role):
    ctx, pg, rid = _context(browser, base_url, role)
    try:
        screens = [("/reviews", "desk")] + ([(f"/reviews/{rid}/{s}", s) for s in SCREENS] if rid else [])
        for path, name in screens:
            text = _text(pg, base_url + path)
            m = RAW.search(text)
            assert not m, f"{role} {name}: {text[max(0, m.start() - 60):m.end() + 60]!r}"
        assert pg.errors == [], pg.errors
    finally:
        ctx.close()


@pytest.mark.parametrize("role", ["piu-pd", "ro-ro", "hq-pde", "ext-prc", "ext-rsc", "l4-member"])
def test_the_overview_and_the_decision_page_agree_on_readiness(browser, base_url, role):
    ctx, pg, rid = _context(browser, base_url, role)
    try:
        ov = _text(pg, f"{base_url}/reviews/{rid}/overview", ".ov__head, #ov-status, .brief")
        dec = _text(pg, f"{base_url}/reviews/{rid}/decision", ".dp__head")
        ov_not = bool(re.search(r"Not ready to", ov))
        ov_ready = bool(re.search(r"Ready to (forward|put up|submit|record)", ov))
        dec_not = "Not ready to" in dec
        dec_ready = bool(re.search(r"Ready to", dec)) and not dec_not
        if ov_not or ov_ready:  # a role whose Overview leads with something else (the brief) makes no readiness claim to compare
            assert ov_not == dec_not and ov_ready == dec_ready, (role, ov[:300], dec[:300])
    finally:
        ctx.close()


def test_structures_that_differ_is_one_number_on_the_overview_and_the_corridor(browser, base_url):
    ctx, pg, rid = _context(browser, base_url, "hq-de")
    try:
        ov = _text(pg, f"{base_url}/reviews/{rid}/overview")
        cor = _text(pg, f"{base_url}/reviews/{rid}/corridor", ".cor-meta")
        a = re.search(r"(\d+) of (\d+) structures differ", ov)
        b = re.search(r"(\d+) differ between documents", cor)
        assert a and b, (ov[:400], cor[:400])
        assert a.group(1) == b.group(1), (a.group(0), b.group(0))
    finally:
        ctx.close()


@pytest.mark.parametrize("width", [1440, 390])
def test_real_axe_on_the_screens_that_scroll(browser, base_url, width):
    from tests.fetch_axe import require_axe

    axe = require_axe()
    ctx, pg, rid = _context(browser, base_url, "piu-pd", width)
    ctx.route("**/__axe.js", lambda r: r.fulfill(path=axe, content_type="application/javascript"))  # same origin: the page's real CSP stays on
    try:
        for path in ("history", "decision", "documents/d_boq", "overview", "observations", "register"):
            pg.goto(f"{base_url}/reviews/{rid}/{path}")
            pg.locator("main").first.wait_for(timeout=30000)
            pg.wait_for_timeout(1200)
            pg.add_script_tag(url="/__axe.js")
            res = pg.evaluate("axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa','best-practice']}).then(r => r.violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, t: v.nodes[0].target.join(' ')})))")
            bad = [v for v in res if v["impact"] in ("serious", "critical")]
            assert not bad, f"{path} {width}px: {bad}"
    finally:
        ctx.close()
