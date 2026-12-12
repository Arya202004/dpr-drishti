"""Capture the screenshots used in the documentation by driving a running server with a real browser.

@module   docs.capture_screenshots
@layer    ui
@stability beta

    python -m server.app                       # in one terminal, ideally with a fresh DRISHTI_STORE
    DRISHTI_URL=http://localhost:8080 python docs/capture_screenshots.py

Needs ``pip install playwright requests`` and a Chrome or Chromium that Playwright can launch. Writes PNG files
into ``docs/img``. The script signs in through the evaluator cards, runs the sample, and for the approval screens
moves one copy of the sample through levels 1 to 4 with the HTTP API (so the screens show real hand-off data).
Each shot is independent: a failure is printed and the script carries on.
"""

from __future__ import annotations

import os
import pathlib
import re
import sys
import time
from typing import Callable, Dict, Optional

import requests
from playwright.sync_api import Page, sync_playwright

BASE = os.environ.get("DRISHTI_URL", "http://localhost:8080").rstrip("/")
OUT = pathlib.Path(__file__).resolve().parent / "img"
SIZE = {"width": 1440, "height": 900}
ROLES = {1: ("piu-manager", "Meera Rao"), 2: ("ro-regional-officer-cgm-gm", "S. Verma"),
         3: ("hq-gm-cgm-tech", "A. Khan"), 4: ("apex-chairman", "R. Iyer")}


def token(level: int) -> Dict[str, str]:
    """Sign in through the API as the demonstration officer of ``level`` and return the auth header."""
    oid, name = ROLES[level]
    t = requests.post(f"{BASE}/api/login", json={"id": oid, "name": name}, timeout=20).json()["token"]
    return {"Authorization": "Bearer " + t}


def explore(page: Page, level: int) -> None:
    """Sign in with the one-click evaluator card of ``level`` and dismiss any tour."""
    page.goto(BASE + "/")
    page.get_by_text(f"Explore Level {level}").click()
    page.wait_for_timeout(1500)
    page.keyboard.press("Escape")


def settle(page: Page, ms: int = 1200) -> None:
    """Let animations and lazy chunks finish."""
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(ms)


def snap(page: Page, name: str, fn: Optional[Callable[[], None]] = None, full: bool = False) -> None:
    """Run ``fn`` (navigation) then save ``docs/img/<name>.png``; print and continue on failure."""
    try:
        if fn:
            fn()
        page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
        print("ok  ", name)
    except Exception as e:  # noqa: BLE001 - a missing control must not stop the other shots
        print("FAIL", name, str(e)[:120])


def tab(page: Page, label: str, wait: int = 1800) -> Callable[[], None]:
    """Return a function that opens the review tab whose name starts with ``label`` and scrolls it into view."""

    def go() -> None:
        page.get_by_role("tab", name=re.compile("^" + re.escape(label))).first.click()
        page.wait_for_timeout(wait)
        page.evaluate("document.querySelector('[role=tablist]').scrollIntoView({block:'start'})")
        page.wait_for_timeout(300)

    return go


def run_sample(page: Page) -> str:
    """Press **Try a sample DPR** and return the run id from the URL."""
    page.get_by_role("button", name="Try a sample DPR").first.click()
    page.wait_for_url("**/review/**", timeout=90000)
    settle(page, 2500)
    return page.url.split("/review/")[1].split("/")[0]


def forward_to(rid: str, level: int) -> None:
    """Move run ``rid`` with decisions and hand-off notes so that it waits at ``level`` (2 to 4)."""
    h1 = token(1)
    run = requests.get(f"{BASE}/api/runs/{rid}", timeout=30).json()
    crit = [f["id"] for f in run["findings"] if f["severity"] == "Critical"]
    minor = [f["id"] for f in run["findings"] if f["severity"] in ("Minor", "Advisory")][:4]
    requests.post(f"{BASE}/api/runs/{rid}/findings/bulk", headers=h1,
                  json={"ids": crit, "decision": "accept", "note": "Confirmed on the cited page."}, timeout=30)
    requests.post(f"{BASE}/api/runs/{rid}/findings/bulk", headers=h1,
                  json={"ids": minor, "decision": "dismiss", "note": "Presentation point, no effect on the basis."},
                  timeout=30)
    notes = {1: "Scrutiny complete: Criticals confirmed, presentation points dismissed.",
             2: "Technical review: BOQ arithmetic and structure mismatches verified.",
             3: "Decision brief reviewed; recommend correction before sanction."}
    for lv in range(1, level):
        r = requests.post(f"{BASE}/api/runs/{rid}/approval/forward", headers=token(lv), json={"note": notes[lv]},
                          timeout=30)
        print("forward", lv, r.status_code)


def main() -> None:
    """Capture every documentation screenshot."""
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("DRISHTI_BROWSER", "chrome"))
        ctx = browser.new_context(viewport=SIZE, locale="en-IN")
        page = ctx.new_page()
        explore(page, 1)
        snap(page, "01-home", lambda: settle(page))
        rid = run_sample(page)
        snap(page, "02-review-overview", lambda: (page.evaluate("window.scrollTo(0,0)"), settle(page, 800)))
        snap(page, "03-verification-list", lambda: (page.evaluate(
            "document.querySelector('[role=tablist]').scrollIntoView({block:'start'})"), settle(page, 600)))

        def drawer() -> None:
            page.get_by_text(re.compile(r"OBS-001")).first.click()
            page.wait_for_timeout(2500)

        snap(page, "04-evidence-drawer", drawer)
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)
        snap(page, "15-supporting-crossval", tab(page, "Supporting documents"))
        snap(page, "02b-overview-charts", tab(page, "Overview", 2500))
        snap(page, "05-map", tab(page, "Map", 6000))
        snap(page, "06-corridor-3d", tab(page, "3D corridor", 7000))
        snap(page, "07-drawings", tab(page, "Drawings", 3500))
        snap(page, "08-structures", tab(page, "Structures"))
        snap(page, "09-quality", tab(page, "Review quality", 2500))
        snap(page, "10-report", lambda: (page.goto(f"{BASE}/#/report/{rid}"), settle(page, 2500)))
        snap(page, "16-library", lambda: (page.goto(f"{BASE}/#/library/{rid}"), settle(page, 1500)))
        snap(page, "17-hindi", lambda: (page.goto(f"{BASE}/#/review/{rid}"), page.get_by_text("हिन्दी").first.click(),
                                         settle(page, 1500)))
        page.get_by_text("English").first.click()
        page.wait_for_timeout(500)

        def desk(level: int) -> Callable[[], None]:
            def go() -> None:
                page.goto(f"{BASE}/#/approvals")
                settle(page, 1800)
                for label in ("Start scrutiny", "Open"):
                    btn = page.get_by_role("button", name=re.compile(label)).first
                    if btn.count():
                        btn.click()
                        break
                settle(page, 2200)

            return go

        snap(page, "11-l1-scrutiny", desk(1), full=False)
        ctx.close()

        names = {2: "12-l2-technical", 3: "13-l3-decision-brief", 4: "14-l4-sanction"}
        for level in (2, 3, 4):
            forward_to(rid, level)
            c2 = browser.new_context(viewport=SIZE, locale="en-IN")
            pg2 = c2.new_page()
            explore(pg2, level)
            page = pg2
            snap(pg2, names[level], desk(level))
            c2.close()
        browser.close()


if __name__ == "__main__":
    sys.exit(main())
