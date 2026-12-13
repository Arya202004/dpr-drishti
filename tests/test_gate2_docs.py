"""Documentation claims that can be checked against the code: public routes, links, privacy disclosure, forbidden words.

@module   tests.test_gate2_docs
@layer    domain
@stability stable
"""

from __future__ import annotations

import json
import pathlib
import re

from server import middleware
from server.showcase import links

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_security_md_public_route_list_equals_the_policy():
    import server.app  # noqa: F401  (registers the routes)

    text = (ROOT / "docs" / "SECURITY.md").read_text(encoding="utf-8")
    block = re.search(r"<!-- public-routes:start -->(.*?)<!-- public-routes:end -->", text, re.S).group(1)
    listed = set(re.findall(r"- `(GET|POST|PUT|DELETE|PATCH) ([^`]+)`", block))
    declared = {k for k, v in middleware.POLICY.items() if v.kind == middleware.PUBLIC}
    assert listed == declared


def test_ethics_discloses_the_map_tile_providers_the_csp_allows():
    csp = (ROOT / "server" / "auth.py").read_text(encoding="utf-8")
    ethics = (ROOT / "docs" / "ETHICS.md").read_text(encoding="utf-8")
    for host in ("tile.openstreetmap.org", "server.arcgisonline.com"):
        assert host in csp and host in ethics
    strings = (ROOT / "ui" / "src" / "features" / "info" / "strings.js").read_text(encoding="utf-8")
    assert "OpenStreetMap" in strings and "ArcGIS" in strings  # the in-app privacy topic says it too


def test_the_repository_link_is_set_and_the_unset_video_link_is_shown_nowhere(client, monkeypatch):
    monkeypatch.delenv("DRISHTI_VIDEO_URL", raising=False)
    monkeypatch.delenv("DRISHTI_REPO_URL", raising=False)
    cur = links.links()
    assert cur["repository"] == "https://github.com/Arya202004/dpr-drishti"
    assert cur["video"] == "" and links.unresolved() == ["video"]
    for path in ("/guide", "/llms.txt", "/api/v2/evaluator/summary", "/help", "/docs", "/"):
        body = client.get(path).get_data(as_text=True)
        assert ".invalid" not in body and "video-url-not-set" not in body and "repository-url-not-set" not in body, path
    guide = client.get("/guide").get_data(as_text=True)
    assert "Demo video" not in guide and "github.com/Arya202004/dpr-drishti" in guide
    assert "Demo video" not in client.get("/llms.txt").get_data(as_text=True)


def test_no_placeholder_links_in_the_repository():
    bad = []
    for p in list(ROOT.glob("*.md")) + list((ROOT / "docs").glob("*.md")) + list((ROOT / "deploy").glob("*")) + [ROOT / "server" / "data" / "public_links.json"]:
        t = p.read_text(encoding="utf-8", errors="ignore")
        if ".invalid" in t.replace("`.invalid`", "") or "YOUR-ORG" in t or "repository-url-not-set" in t:
            bad.append(p.name)
    assert not bad, bad


def test_licence_is_all_rights_reserved_with_evaluation_use_and_names_no_person():
    t = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "DPR Drishti Team" in t and "All rights reserved" in t and "evaluation" in t
    assert "NHAI" in t and "No other rights" in t
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "All rights reserved, evaluation use permitted" in readme and "To be decided" not in readme


def test_readme_says_the_87_observations_are_an_analyst_verified_import():
    t = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "analyst-verified" in t and "not** output of the verification" in t and "FINAL_ANALYSIS.json" in t


def test_sitemap_and_llms_list_no_page_image_urls_or_quotes(client):
    s = client.get("/sitemap.xml").get_data(as_text=True)
    llms = client.get("/llms.txt").get_data(as_text=True)
    robots = client.get("/robots.txt").get_data(as_text=True)
    for body in (s, llms):
        assert "/pages/" not in body and "/api/page" not in body and "blockquote" not in body
    assert "Disallow: /api" in robots


def test_procfile_has_no_byte_order_mark_and_requirements_are_locked():
    assert not (ROOT / "Procfile").read_bytes().startswith(b"\xef\xbb\xbf")
    lock = (ROOT / "requirements.lock").read_text(encoding="utf-8")
    assert re.search(r"^flask==\d", lock, re.M) and "numpy==" in lock
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "-r requirements.txt" in dev and "pytest-cov" in dev


def test_every_role_has_a_hindi_title_and_levels_have_hindi_names():
    from server import roles

    cat = roles.catalogue()
    for r in cat["roles"]:
        assert r["title_hi"] and any("\u0900" <= ch <= "\u097f" for ch in r["title_hi"]), r["id"]
    assert all(l.get("hi") for l in cat["levels"])
