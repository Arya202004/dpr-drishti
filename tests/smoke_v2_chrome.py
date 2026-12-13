"""Browser smoke of the v2 foundation in real Chrome (not collected by pytest).

@module   tests.smoke_v2_chrome
@layer    ui
@stability stable

Entry -> "Open the NH-753B review" (Overview) -> Observations -> click a SourceRef -> page image with the quote boxed -> Back closes the
pane -> a spreadsheet fact on the Overview ("Project facts") opens the cell view. Needs a running server with ui/dist built and the dataset folder:

    python tests/smoke_v2_chrome.py <screenshot dir> [base url, default http://localhost:8099]
"""
import re
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8099"
OUT = sys.argv[1]
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(BASE + "/")
    pg.get_by_role("heading", name="DPR Drishti", level=1).wait_for()
    pg.screenshot(path=OUT + "/01_signin.png")
    # the entry's one primary action opens the evaluator's own copy of the sample on its Overview (no name, no inbox)
    pg.get_by_role("link", name="Open the NH-753B review").click()
    pg.wait_for_url("**/overview")
    pg.get_by_role("link", name="F-01", exact=True).first.wait_for()
    pg.screenshot(path=OUT + "/02_overview.png")
    pg.get_by_role("link", name=re.compile(r"^Observations")).click()
    pg.wait_for_url("**/observations")
    pg.get_by_role("heading", name="NH-753B Sagbara-Netrang - Draft DPR R1").wait_for()  # short title; full in the tooltip
    pg.screenshot(path=OUT + "/03_review.png")
    ref = pg.locator("table .source-ref").first
    label = ref.inner_text()
    ref.click()
    pane = pg.get_by_role("complementary")
    img = pane.locator(".source-page img")
    img.wait_for(timeout=30000)
    pg.wait_for_function("() => { const i = document.querySelector('.source-page img'); return i && i.complete && i.naturalWidth > 0; }")
    assert "src=" in pg.url, pg.url
    pg.screenshot(path=OUT + "/04_source_pane.png")
    pg.go_back()
    pg.wait_for_function("() => !document.querySelector('.source-pane')")
    assert "src=" not in pg.url
    # facts on Overview carry SourceRefs too (spreadsheet cell view)
    pg.get_by_role("link", name="Overview").click()
    pg.wait_for_url("**/overview")
    cell = pg.locator(".ov__facts .source-ref", has_text="BOQ").first
    cell.click()
    pg.locator(".cell-grid td.hit").first.wait_for(timeout=60000)
    pg.screenshot(path=OUT + "/05_cells.png")
    b.close()
print("first source:", label)
print("console errors:", errors)
sys.exit(1 if errors else 0)
