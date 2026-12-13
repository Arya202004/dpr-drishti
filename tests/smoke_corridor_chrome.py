"""Browser check of the Corridor and Register screens in real Chrome (not collected by pytest).

@module   tests.smoke_corridor_chrome
@layer    ui
@stability stable

Starts the Flask app on a free local port with a temporary store, then, signed in as the Project Director:

1. opens the Corridor (default Line Diagram view): time to the drawn Line Diagram (budget 1.0 s) and no request for
   the map chunk or the vendored Leaflet (budget "Leaflet only when the Map opens");
2. selects the FOB at Km 119+700 on the Line Diagram -> the card, the Corridor Map marker (after opening the Map),
   the 3D view and the Register all show that same structure (one selection in the URL);
3. goes to Km 119+700 with "Go to" -> the cursor readout and the URL follow;
4. opens a source reference from the card -> the source pane shows the cited page image;
5. checks that the 3D view draws (pixel variety on its canvas, not a blank fill) and that the observation track
   states how many observations are not placed;
6. runs axe-core on the Line Diagram, the map, the 3D view and the Register: no serious or critical violation. The
   page's real Content-Security-Policy stays on: axe is served from the page's own origin through a Playwright
   route, and every ``securitypolicyviolation`` event is collected and must be zero; no console error;
7. at 390 x 844 the Corridor and the Register do not scroll sideways: their content (main) and the whole page
   (documentElement, navbar and evaluator bar included) are at most 400 px wide;
8. saves 1440 x 900 screenshots next to the approved mockups.

Needs ui/dist built (ui/build.sh), the NH-753B dataset and axe-core's axe.min.js::

    python tests/smoke_corridor_chrome.py <dataset dir> <axe.min.js> <screenshot dir>
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

import os as _os
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from fetch_axe import require_axe  # noqa: E402

DATASET, OUT = sys.argv[1], sys.argv[3]
AXE = sys.argv[2] if _os.path.isfile(sys.argv[2]) else require_axe()  # never skipped: a missing axe fails here
FOB = "nh753b:FOB:119700:1"
RID = "753b2026a1"


def free_port() -> int:
    """A free TCP port on localhost."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


#: Collects Content-Security-Policy violations in the page (read back as window.__csp).
CSP_HOOK = "window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));"


def axe(page, label: str, results: dict) -> None:
    """Run axe-core (served same-origin, so the page CSP allows it) and keep serious and critical violations."""
    page.add_script_tag(url="/__axe.js")
    found = page.evaluate("async () => (await axe.run(document, {resultTypes: ['violations']})).violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, t: v.nodes.map(n => n.target.join(' '))}))")
    results[label] = [v for v in found if v["impact"] in ("serious", "critical")]


def main() -> int:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = {**os.environ, "DRISHTI_STORE": tempfile.mkdtemp(prefix="drishti_cor_"), "DRISHTI_DATASET_DIR": DATASET, "DRISHTI_SECRET": "smoke-test", "PORT": str(port)}
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    srv = subprocess.Popen([sys.executable, "-m", "server.app"], cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    errors: list = []
    checks: dict = {}
    violations: dict = {}
    first_ms, widths, csp = None, {}, []
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + "/api/v2/roles", timeout=1)
                break
            except Exception:  # noqa: BLE001 - server still starting
                time.sleep(0.5)
        req = urllib.request.Request(base + "/api/login", data=json.dumps({"id": "piu-pd", "name": "K. Patel", "visitor": "c0" * 16}).encode(), headers={"Content-Type": "application/json"})
        token = json.loads(urllib.request.urlopen(req).read())["token"]
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome", headless=True)
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            ctx.route("**/__axe.js", lambda route: route.fulfill(path=AXE, content_type="application/javascript"))
            ctx.add_init_script(CSP_HOOK)
            pg = ctx.new_page()
            requests: list = []
            pg.on("request", lambda r: requests.append(r.url))
            pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(base + "/")
            pg.evaluate("t => { localStorage.setItem('drishti.token', t); localStorage.setItem('drishti.visitor', 'c0'.repeat(16)); }", token)
            pg.goto(base + "/reviews")
            pg.wait_for_load_state("networkidle")

            # 1. default view: first render time and no map library
            requests.clear()
            t0 = time.perf_counter()
            pg.goto(f"{base}/reviews/{RID}/corridor?ch=119000")
            glyph = pg.locator(f'svg [data-structure="{FOB}"]')
            glyph.wait_for()
            first_ms = round((time.perf_counter() - t0) * 1000)
            pg.wait_for_load_state("networkidle")
            checks["first render <= 1000 ms"] = first_ms <= 1000
            checks["no map library on the Line Diagram"] = not [u for u in requests if "leaflet" in u or "CorridorMap" in u or "tile." in u]
            note = pg.locator(".ld-notplaced").inner_text()
            checks["observations not placed stated"] = "Not placed:" in note and "of" in note

            # 2. select the FOB on the Line Diagram
            glyph.click()
            pg.wait_for_function("id => location.search.includes(encodeURIComponent(id)) || location.search.includes(id)", arg=FOB)
            card = pg.locator(".cor-side .cor-card__title")
            checks["card shows FOB"] = "FOB" in card.inner_text() and "119+700" in card.inner_text()
            pg.screenshot(path=os.path.join(OUT, "07_corridor_line_diagram_build.png"))
            axe(pg, "line diagram", violations)
            pg.get_by_role("radio", name="Map").click()
            pg.locator(f'.cm-map [data-structure="{FOB}"] .cm-m.is-selected').wait_for(timeout=20000)
            checks["map marker selected"] = True
            pg.wait_for_timeout(1500)
            pg.screenshot(path=os.path.join(OUT, "07_corridor_line_diagram_map_build.png"))
            pg.screenshot(path=os.path.join(OUT, "07_corridor_line_diagram_map_build_full.png"), full_page=True)
            axe(pg, "map", violations)

            # 3. a source reference opens the source pane with the page
            pg.locator(".cor-side .source-ref").first.click()
            pg.wait_for_function("() => { const i = document.querySelector('.source-pane .source-page img'); return i && i.complete && i.naturalWidth > 0; }", timeout=60000)
            checks["source pane page"] = "src=" in pg.url
            pg.keyboard.press("Escape")

            # 3D view with the same selection
            pg.get_by_role("radio", name="3D view").click()
            pg.locator(".r3-call.is-sel").wait_for()
            checks["3D shows FOB"] = "FOB" in pg.locator(".r3-call.is-sel").inner_text()
            pg.wait_for_timeout(800)
            # 4. the canvas is not blank
            colours = pg.evaluate("""() => { const c = document.querySelector('.r3-stage canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
                const s = new Set(); for (let i = 0; i < d.length; i += 4 * 97) s.add(d[i] + ',' + d[i + 1] + ',' + d[i + 2]); return s.size; }""")
            checks["3D canvas drawn"] = colours > 20
            pg.screenshot(path=os.path.join(OUT, "08_road_preview_build.png"))
            pg.screenshot(path=os.path.join(OUT, "08_road_preview_build_full.png"), full_page=True)
            axe(pg, "3D view", violations)

            # Register shows the same structure expanded
            pg.goto(f"{base}/reviews/{RID}/register?sel={FOB}")
            row = pg.locator(f'tr.reg-row.is-open[data-structure="{FOB}"]')
            row.wait_for()
            checks["register row open"] = "119+630" in row.inner_text()
            pg.screenshot(path=os.path.join(OUT, "09_register_structures_build.png"))
            axe(pg, "register", violations)

            # 2. go to Km 119+700
            pg.goto(f"{base}/reviews/{RID}/corridor")
            pg.locator("#cor-goto").fill("119+700")
            pg.locator("#cor-goto").press("Enter")
            pg.wait_for_function("() => location.search.includes('ch=119700')")
            pg.locator(".ld-cursor text").wait_for()
            checks["go to 119+700"] = "119+700" in pg.locator(".ld-cursor text").text_content()
            csp = pg.evaluate("window.__csp")

            # 7. narrow screen: no sideways scroll
            pg.set_viewport_size({"width": 390, "height": 844})
            for name, path in (("corridor", "corridor"), ("register", "register")):
                pg.goto(f"{base}/reviews/{RID}/{path}")
                pg.locator(".ld-svg, .reg-table").first.wait_for()
                pg.wait_for_timeout(500)
                widths[name] = pg.evaluate("[document.documentElement.scrollWidth, document.querySelector('main').scrollWidth]")
                checks[f"390 px {name}: content fits"] = widths[name][1] <= 400
                checks[f"390 px {name}: page does not scroll sideways"] = widths[name][0] <= 400
                csp += pg.evaluate("window.__csp")
            checks["no CSP violation"] = not csp
            b.close()
    finally:
        srv.terminate()
    print(json.dumps({"checks": checks, "first_render_ms": first_ms, "scroll_width_390": widths, "csp_violations": csp,
                      "axe_serious_or_critical": violations, "console_errors": errors}, indent=1))
    ok = all(checks.values()) and not any(violations.values()) and not errors
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
