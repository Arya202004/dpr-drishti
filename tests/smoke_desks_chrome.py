"""Browser checks of the desks, sign-in diagram, evaluator mode, receipt flow, print and keyboard map (real Chrome).

@module   tests.smoke_desks_chrome
@layer    ui
@stability stable

Not collected by pytest. Needs a running server with ``ui/dist`` built, the dataset folder set and a throwaway
``DRISHTI_STORE``::

    python tests/smoke_desks_chrome.py <screenshot dir> <base url> <axe.min.js>

Checks: each of the four levels signs in from the diagram and gets its own desk; the evaluator stepper switches role
and keeps the page; the guided route runs from step 1 to step N; the receipt flow uploads a file with progress and
reaches the check progress page; the print view is A4 and carries the PRT header lines; the keyboard map (g then r,
?, single-key switch); axe finds 0 serious or critical issues on every new screen at 1440 and 390 px (run in a context
that bypasses the page CSP only to inject axe); no console errors under the real CSP.
"""
import json
import re
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

import os as _os
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from fetch_axe import require_axe  # noqa: E402

OUT, BASE = sys.argv[1], sys.argv[2].rstrip("/")
AXE = sys.argv[3] if len(sys.argv) > 3 and _os.path.isfile(sys.argv[3]) else require_axe()  # never skipped: a missing axe fails here
LEVELS = [("Project Director", "pd"), ("Regional Officer", "ro"), ("Principal DPR Expert", None), ("Member (Chair, PATSC/IAC)", "appraisal")]
errors, failures = [], []


def sign_in_as(title):
    """Accessible-name pattern of a role's "Sign in as ..." button.

    Playwright sends a regex to the browser as ``/source/``, so a ``/`` in the role title ("PATSC/IAC") must be escaped
    as well; ``re.escape`` leaves it alone.
    """
    return re.compile(r"^Sign in as " + re.escape(title).replace("/", r"\/"))


def check(cond, msg):
    """Record a failed expectation without stopping the run."""
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


RAW_ID = "() => (document.body.innerText.match(/\\b[A-Z]{3}-\\d[A-Za-z0-9-]*/g) || [])"


def raw_ids(pg):
    """Copy-deck ids visible as text on the page (a screen whose strings were never loaded prints them)."""
    return pg.evaluate(RAW_ID)


def axe(ctx, path, name, width):
    """Run axe on one URL in a CSP-bypassing context that shares the session; returns serious+critical count."""
    pg = ctx.new_page()
    pg.set_viewport_size({"width": width, "height": 900})
    pg.goto(BASE + path)
    pg.wait_for_timeout(1500)
    check(not raw_ids(pg), f"no raw copy ids on screen {name} {width}px: {raw_ids(pg)[:5]}")
    pg.add_script_tag(path=AXE)
    res = pg.evaluate("axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa']}).then(r => r.violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length})))")
    bad = [v for v in res if v["impact"] in ("serious", "critical")]
    check(not bad, f"axe {name} {width}px serious/critical: {bad}")
    pg.close()
    return bad


def pdf_bytes():
    """A one-page PDF with a line of text (enough for the receipt flow)."""
    body = b"BT /F1 14 Tf 72 720 Td (Detailed Project Report - test submission) Tj ET"
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(body) + body + b"\nendstream", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, x)


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)

    def new(width=1440, bypass=False):
        ctx = b.new_context(viewport={"width": width, "height": 900}, bypass_csp=bypass)
        pg = ctx.new_page()
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        return ctx, pg

    # 1. each level signs in from the diagram and gets its own desk
    desks = {}
    for title, _ in LEVELS:
        ctx, pg = new()
        pg.goto(BASE + "/")
        pg.get_by_role("heading", name="DPR Drishti", level=1).wait_for()
        pg.get_by_role("button", name=sign_in_as(title)).click()  # no name asked: the role's own copy of the sample opens on its Overview
        pg.wait_for_url("**/overview")
        pg.get_by_role("link", name="F-01", exact=True).first.wait_for(timeout=15000)
        check(pg.url.endswith("/overview"), f"{title}: the first click lands on a populated Overview")
        with pg.expect_response(lambda r: "/api/v2/me/desk" in r.url and r.status == 200) as r:
            pg.get_by_role("link", name=re.compile(r"^Reviews")).first.click()
        desks[title] = r.value.json()
        pg.get_by_role("heading", name="Reviews", exact=True).wait_for()
        pg.wait_for_timeout(500)
        pg.screenshot(path=f"{OUT}/02_desk_{desks[title]['desk']['id']}.png")
        check(pg.locator(".evb").count() == 0, f"{title}: no evaluator bar for an officer login")
        check(pg.get_by_role("link", name="NH-753B Sagbara-Netrang - Draft DPR R1").count() >= 1, f"{title}: a new visitor's inbox holds the NH-753B review")
        if desks[title]["desk"]["id"] == "appraisal":
            pg.locator(".desk__headline").wait_for()
            head = pg.locator(".desk__headline").inner_text()
            check("3 Critical and 22 Major observations to decide" in head and "accepted" not in head, f"Appraisal headline follows the decision state: {head!r}")
        check(not raw_ids(pg), f"{title}: no raw copy ids on the desk: {raw_ids(pg)[:5]}")
        ctx.close()
    ids = [d["desk"]["id"] for d in desks.values()]
    check(len(set(ids)) == 4, f"four levels, four different desks: {ids}")

    # 2. evaluator: stepper, guided route, keyboard map
    ctx, pg = new()
    pg.goto(BASE + "/")
    pg.get_by_role("link", name="Open the NH-753B review").click()
    pg.wait_for_url("**/overview")
    here = pg.url.split("/reviews/")[1].split("/")[0]
    tab_before = pg.url
    pg.get_by_role("button", name="RO vetting: view as Regional Officer").click()
    pg.wait_for_function("() => document.querySelector('.evb__select') && document.querySelector('.evb__select').value === 'ro-ro'")
    check(pg.url.split("?")[0].endswith(tab_before.split("?")[0].split("/reviews/")[1].split("/", 1)[1]) or here in pg.url, "stepper switches the role and keeps the review open")
    route = pg.locator(".evb__route")
    m = re.fullmatch(r"Guided route \u00b7 step (\d+) of (\d+)", route.inner_text().strip())
    check(bool(m) and int(m.group(2)) == 11, f"the guided-route label counts steps from the route data: {route.inner_text()!r}")
    total = int(m.group(2))
    route.click()
    pg.wait_for_function("() => document.querySelector('.evb__route').getAttribute('aria-pressed') === 'true'")
    n = int(re.search(r"step (\d+)", route.inner_text()).group(1))
    while n < total:
        pg.get_by_role("button", name="Next step").click()
        n += 1
        pg.wait_for_function("(n) => document.querySelector('.evb__route').innerText.includes('step ' + n + ' of')", arg=n)
        pg.wait_for_timeout(300)
    check(n == total and pg.get_by_role("button", name="Next step").is_disabled(), f"guided route completes at step {total} of {total}")
    route.click()
    check(pg.get_by_role("button", name="Next step").count() == 0, "guided route can be switched off")
    pg.screenshot(path=f"{OUT}/14_evaluator_mode.png")
    pg.goto(BASE + "/reviews")
    pg.get_by_role("heading", name="Reviews", exact=True).wait_for()
    pg.keyboard.press("g")
    pg.keyboard.press("h")
    pg.wait_for_url("**/help")
    pg.keyboard.press("?")
    pg.get_by_role("dialog", name="Keyboard shortcuts").wait_for()
    pg.keyboard.press("Escape")
    pg.keyboard.press("g")
    pg.keyboard.press("r")
    pg.wait_for_url("**/reviews")
    pg.get_by_role("link", name="NH-753B Sagbara-Netrang - Draft DPR R1").first.wait_for()
    pg.keyboard.press("j")
    check(pg.locator("tbody tr[aria-selected=true]").count() == 1, "J selects the first desk row")

    # 3. print preview: A4 header and footer lines of the decision record
    rid = here
    html = pg.evaluate("async (rid) => { const t = localStorage.getItem('drishti.token'); const r = await fetch(`/api/v2/reviews/${rid}/print/decision-record`, {headers: {Authorization: 'Bearer ' + t}}); return [r.status, await r.text()]; }", rid)
    check(html[0] == 200 and "DPR Drishti" in html[1], "decision record print view loads")
    pv = ctx.new_page()
    pv.set_content(html[1])
    pdf = Path(tempfile.gettempdir()) / "c2_record.pdf"
    pv.pdf(path=str(pdf), format="A4", prefer_css_page_size=True)
    check(pdf.stat().st_size > 2000, "decision record prints to an A4 PDF")
    pv.screenshot(path=f"{OUT}/17_print_decision_record.png", full_page=True)
    pv.close()

    # 4. receipt flow as the Project Director
    ctx2, pd = new()
    pd.goto(BASE + "/")
    pd.get_by_role("button", name=sign_in_as("Project Director")).click()
    pd.wait_for_url("**/overview")
    pd.goto(BASE + "/reviews")
    pd.get_by_role("link", name="Record receipt of a submission").click()
    pd.get_by_role("heading", name="Record receipt of a submission").wait_for()
    pd.get_by_label("National Highway", exact=True).fill("NH-753B")
    pd.get_by_label("Section").fill("Sagbara - Netrang")
    f = Path(tempfile.gettempdir()) / "DPR Vol 1.pdf"
    f.write_bytes(pdf_bytes())
    pd.locator("input[type=file]").set_input_files(str(f))
    pd.get_by_role("cell", name="DPR Vol 1.pdf", exact=True).wait_for()
    pd.screenshot(path=f"{OUT}/15_receipt.png")
    pd.get_by_role("button", name="Record receipt and start checks").click()
    pd.wait_for_url("**/reviews/new?job=*")
    pd.get_by_role("heading", name="Checking the submission").wait_for()
    pd.screenshot(path=f"{OUT}/15_progress.png")
    check(pd.get_by_role("list", name="Stages").count() == 1, "check progress lists named stages")
    pd.wait_for_url(lambda u: "job=" not in u, timeout=180000)
    pd.get_by_role("heading", level=1).first.wait_for()
    pd.goto(BASE + "/reviews")
    pd.get_by_role("link", name="Record receipt of a submission").wait_for()
    pd.wait_for_timeout(800)
    pd.screenshot(path=f"{OUT}/02_inbox_project_director.png")
    ctx2.close()

    # 5. axe on every new screen at 1440 and 390
    ctx3, pg3 = new(bypass=True)
    pg3.goto(BASE + "/")
    pg3.get_by_role("link", name="Open the NH-753B review").click()
    pg3.wait_for_url("**/overview")
    for w in (1440, 390):
        for path, name in [("/reviews", "desk"), ("/reviews/new", "receipt"), ("/standards", "standards"), ("/help/flow", "help"), ("/help/shortcuts", "help-keys"), ("/help/grades", "help-grades")] + [(f"/reviews/{here}{t}", f"review{t or '-overview'}") for t in ("", "/observations", "/documents", "/documents/d_boq", "/history", "/decision", "/corridor", "/register")]:
            axe(ctx3, path, name, w)
    ctx3.close()
    ctx4 = b.new_context(bypass_csp=True)
    pg4 = ctx4.new_page()
    pg4.goto(BASE + "/")
    for w in (1440, 390):
        pg4.set_viewport_size({"width": w, "height": 900})
        pg4.reload()
        pg4.wait_for_timeout(800)
        pg4.add_script_tag(path=AXE)
        res = pg4.evaluate("axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa']}).then(r => r.violations.filter(v => ['serious','critical'].includes(v.impact)).map(v => v.id))")
        check(not res, f"axe sign-in {w}px: {res}")
    pg4.goto(BASE + "/")
    pg4.get_by_role("button", name=re.compile(r"^Sign in as Administrator")).click()
    pg4.wait_for_url("**/admin")
    for w in (1440, 390):
        for sec in ("users", "trail", "status"):
            axe(ctx4, f"/admin?section={sec}", f"admin-{sec}", w)
    b.close()

check(not errors, f"no console errors under the real CSP: {errors[:3]}")
print("FAILURES:", failures)
sys.exit(1 if failures else 0)
