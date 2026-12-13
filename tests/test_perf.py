"""Speed budgets that can be checked without a browser: cache headers, validators, compression, page images, parsed-run cache.

@module   tests.test_perf
@layer    api
@stability stable

The measured budgets (seconds on a throttled link) live in ``tests/test_perf_budget_browser.py`` (opt-in, real Chrome).
This file holds the budgets that are plain facts of the server's answers (docs/PERFORMANCE.md, section 2):

* built files: content-hashed names, ``Cache-Control: public, max-age=31536000, immutable``, ETag and ``304``, the best
  pre-compressed body the client accepts (brotli, zstd, gzip), ``Vary: Accept-Encoding``;
* the HTML shell: ``no-cache`` with an ETag (``304`` on repeat), ``modulepreload`` links from the manifest, the boot data and
  the server-rendered entry screen only while they match the current data;
* JSON: gzip for any textual answer, ``public`` caching of the role catalogue and the summary, ETag and ``304``;
* page images: WebP when accepted, an ETag per format, ``304``, a bounded disk cache, **no pdfium call for a prepared page**;
* parsed-review cache: bounded in items and bytes, never altered by a read;
* the slim Overview bundle and ``POST /api/v2/enter`` answer exactly what the separate requests answer.
"""

from __future__ import annotations

import gzip
import json
import os
import pathlib
import re
import zlib

import pytest

from server import config, dataset, pagecache, prepare, ratelimit, runcache, shell, showcase, staticfiles
from tests.test_v2_workspace import evaluator

needs_dataset = pytest.mark.skipif(dataset.root() is None, reason="NH-753B dataset folder not available")
REAL_DIST = pathlib.Path(staticfiles.UI_DIR)
needs_build = pytest.mark.skipif(not (REAL_DIST / "manifest.json").exists(), reason="ui/dist is not built (ui/build.sh)")


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    """Real bearer tokens and generous rate limits, like the workspace tests."""
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()
    yield
    ratelimit.reset()


@pytest.fixture()
def fake_dist(tmp_path, monkeypatch):
    """A small built interface in a temporary folder: hashed script, chunk, sidecars, manifest, template."""
    d = tmp_path / "dist"
    (d / "chunks").mkdir(parents=True)
    js = (b"export const a=1;" * 200)
    for rel in ("main-ABCD1234.js", "chunks/Page-EFGH5678.js"):
        (d / rel).write_bytes(js)
        (d / (rel + ".gz")).write_bytes(gzip.compress(js))
        (d / (rel + ".br")).write_bytes(b"BROTLI-BYTES" + js[:50])
        (d / (rel + ".zst")).write_bytes(b"ZSTD-BYTES" + js[:40])
    (d / "main-ABCD1234.css").write_bytes(b"a{color:red}" * 200)
    (d / "favicon.svg").write_bytes(b"<svg xmlns='http://www.w3.org/2000/svg'/>" + b" " * 1100)
    (d / "index.html").write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>x</title><meta name="description" content="d">'
                                  '<link rel="stylesheet" href="/main-ABCD1234.css"></head><body><div id="root"></div><noscript>n</noscript>'
                                  '<script type="module" src="/main-ABCD1234.js"></script></body></html>', encoding="utf-8")
    (d / "manifest.json").write_text(json.dumps({"main_js": "/main-ABCD1234.js", "main_css": "/main-ABCD1234.css", "main_imports": ["/chunks/Page-EFGH5678.js"],
                                                 "routes": {"": ["/chunks/Page-EFGH5678.js"], "reviews": ["/chunks/Page-EFGH5678.js"]}}), encoding="utf-8")
    for mod in (staticfiles, shell):
        monkeypatch.setattr(mod, "UI_DIR", d)
    import server.app as app_mod

    monkeypatch.setattr(app_mod, "UI_DIR", d)
    shell._FILES.clear()
    yield d
    shell._FILES.clear()


# ------------------------------------------------------------------ built files
def test_hashed_files_are_immutable_and_validated(anon_client, fake_dist):
    r = anon_client.get("/main-ABCD1234.js")
    assert r.status_code == 200 and r.headers["Cache-Control"] == "public, max-age=31536000, immutable"
    assert r.headers["ETag"] and "Accept-Encoding" in r.headers["Vary"] and r.mimetype == "text/javascript"
    again = anon_client.get("/main-ABCD1234.js", headers={"If-None-Match": r.headers["ETag"]})
    assert again.status_code == 304 and not again.data and again.headers["Cache-Control"] == r.headers["Cache-Control"]
    chunk = anon_client.get("/chunks/Page-EFGH5678.js")
    assert chunk.headers["Cache-Control"] == "public, max-age=31536000, immutable"
    assert anon_client.get("/main-ABCD1234.css").headers["Cache-Control"] == "public, max-age=31536000, immutable"


def test_unhashed_files_are_revalidated_not_immutable(anon_client, fake_dist):
    r = anon_client.get("/favicon.svg")
    assert r.status_code == 200 and "immutable" not in r.headers["Cache-Control"] and "max-age=86400" in r.headers["Cache-Control"] and r.headers["ETag"]


@pytest.mark.parametrize("accept,coding,prefix", [("br, gzip, zstd", "br", b"BROTLI"), ("gzip, zstd", "zstd", b"ZSTD"), ("gzip", "gzip", None), ("identity", None, None)])
def test_static_files_use_the_best_precompressed_copy(anon_client, fake_dist, accept, coding, prefix):
    r = anon_client.get("/main-ABCD1234.js", headers={"Accept-Encoding": accept})
    assert r.status_code == 200 and r.headers.get("Content-Encoding") == coding
    if prefix:
        assert r.data.startswith(prefix)
    elif coding == "gzip":
        assert gzip.decompress(r.data) == (fake_dist / "main-ABCD1234.js").read_bytes()
    else:
        assert r.data == (fake_dist / "main-ABCD1234.js").read_bytes()
    if coding:  # the validator names the representation, so a cache never mixes encodings
        other = anon_client.get("/main-ABCD1234.js", headers={"Accept-Encoding": "identity"})
        assert other.headers["ETag"] != r.headers["ETag"]
        assert anon_client.get("/main-ABCD1234.js", headers={"Accept-Encoding": accept, "If-None-Match": r.headers["ETag"]}).status_code == 304


def test_a_text_file_without_sidecars_is_gzipped_once(anon_client, fake_dist):
    (fake_dist / "main-ABCD1234.css.br").unlink() if (fake_dist / "main-ABCD1234.css.br").exists() else None
    r = anon_client.get("/main-ABCD1234.css", headers={"Accept-Encoding": "gzip"})
    assert r.headers["Content-Encoding"] == "gzip" and gzip.decompress(r.data) == (fake_dist / "main-ABCD1234.css").read_bytes()


def test_static_route_does_not_leave_the_build_folder(anon_client, fake_dist):
    assert anon_client.get("/../server/app.py").status_code == 404
    assert anon_client.get("/%2e%2e/server/app.py").status_code == 404


# ------------------------------------------------------------------ the HTML shell
def test_shell_is_no_cache_with_etag_and_gzip(anon_client, fake_dist):
    r = anon_client.get("/", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-cache" and r.headers["ETag"] and "Accept-Encoding" in r.headers["Vary"]
    assert r.headers.get("Content-Encoding") == "gzip" and b"<div id=\"root\"" in gzip.decompress(r.data)
    assert anon_client.get("/", headers={"Accept-Encoding": "gzip", "If-None-Match": r.headers["ETag"]}).status_code == 304
    assert anon_client.get("/standards").headers["Cache-Control"] == "no-cache"


def test_shell_preloads_the_files_the_route_needs(anon_client, fake_dist):
    page = anon_client.get("/").get_data(as_text=True)
    assert page.count('<link rel="modulepreload" href="/chunks/Page-EFGH5678.js">') == 1  # the same chunk is named once
    assert page.index("modulepreload") < page.index('<script type="module"')
    assert 'id="boot"' in page and "NH-753B" in page  # entry route: boot data (summary + catalogue)
    other = anon_client.get("/standards").get_data(as_text=True)
    assert 'id="boot"' not in other and "modulepreload" in other


def test_server_rendered_entry_is_used_only_while_it_matches_the_data(anon_client, fake_dist):
    from server import boot

    version = boot.version(boot.payload())
    (fake_dist / "entry.json").write_text(json.dumps({"boot_version": version, "html": "<main>SSR-MARK</main>"}), encoding="utf-8")
    shell._FILES.clear()
    assert 'data-ssr="1"><main>SSR-MARK</main>' in anon_client.get("/").get_data(as_text=True)
    (fake_dist / "entry.json").write_text(json.dumps({"boot_version": "stale", "html": "<main>SSR-MARK</main>"}), encoding="utf-8")
    shell._FILES.clear()
    page = anon_client.get("/").get_data(as_text=True)
    assert "SSR-MARK" not in page and '<div id="root"></div>' in page  # stale markup is never shown


def test_boot_script_cannot_be_broken_out_of():
    from server import boot

    tag = boot.script_tag({"summary": {"t": "</script><script>alert(1)</script>"}, "roles": {}})
    assert "</script><script>" not in tag and tag.count("</script>") == 1


@needs_build
def test_real_build_has_hashed_names_sidecars_and_a_small_entry_bundle():
    m = json.loads((REAL_DIST / "manifest.json").read_text(encoding="utf-8"))
    assert re.search(r"/main-[A-Z0-9]{8}\.js$", m["main_js"]) and re.search(r"/main-[A-Z0-9]{8}\.css$", m["main_css"])
    main = REAL_DIST / m["main_js"].lstrip("/")
    assert main.stat().st_size <= 160 * 1024, "main.js budget is 160 KB"
    for suffix in (".br", ".gz", ".zst"):
        assert (main.with_name(main.name + suffix)).exists()
    index = (REAL_DIST / "index.html").read_text(encoding="utf-8")
    assert m["main_js"] in index and m["main_css"] in index and "/main.js" not in index
    # the first load (HTML + stylesheet + entry script + the chunks the entry route preloads) fits the wire budget, brotli sizes
    files = [m["main_js"], m["main_css"]] + m["main_imports"] + m["routes"][""]
    wire = sum(((REAL_DIST / (f.lstrip("/") + ".br")) if (REAL_DIST / (f.lstrip("/") + ".br")).exists() else (REAL_DIST / f.lstrip("/"))).stat().st_size
               for f in dict.fromkeys(files))  # files under 1 KB have no sidecar and go as they are
    assert wire <= 120 * 1024 - 30 * 1024, f"entry files are {wire} bytes brotli; the budget leaves ~30 KB for HTML and boot data"


# ------------------------------------------------------------------ JSON
def test_role_catalogue_and_summary_are_public_cacheable_and_conditional(anon_client):
    r = anon_client.get("/api/v2/roles", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200 and r.headers["Cache-Control"].startswith("public, max-age=300") and r.headers["ETag"]
    assert r.headers.get("Content-Encoding") == "gzip" and "Accept-Encoding" in r.headers["Vary"]
    assert anon_client.get("/api/v2/roles", headers={"If-None-Match": r.headers["ETag"]}).status_code == 304
    s = anon_client.get("/api/v2/evaluator/summary", headers={"Accept-Encoding": "gzip"})
    assert s.headers["Cache-Control"] == "public, max-age=300" and s.headers["ETag"] and s.headers.get("Content-Encoding") == "gzip"
    assert anon_client.get("/api/v2/evaluator/summary", headers={"If-None-Match": s.headers["ETag"]}).status_code == 304


def test_authenticated_json_stays_private_and_revalidated(client):
    h, rid = evaluator(client)
    r = client.get(f"/api/v2/reviews/{rid}", headers={**h, "Accept-Encoding": "gzip"})
    assert r.headers["Cache-Control"] == "private, no-cache" and r.headers["Content-Encoding"] == "gzip" and "Authorization" in r.headers["Vary"]
    assert client.get(f"/api/v2/reviews/{rid}", headers={**h, "If-None-Match": r.headers["ETag"]}).status_code == 304


# ------------------------------------------------------------------ page images
def test_disk_pages_are_bounded_and_least_recently_used_goes_first(tmp_path):
    d = pagecache.DiskPages(tmp_path, max_bytes=2500)
    for i in range(5):
        d.put(("doc", 1.0), i, 900, b"x" * 1000)
        os.utime(d.get(("doc", 1.0), i, 900), (1000 + i, 1000 + i))
    assert d.stats()["bytes"] <= 2500 and d.stats()["files"] <= 2
    assert d.get(("doc", 1.0), 0, 900) is None and d.get(("doc", 1.0), 4, 900) is not None  # the oldest went, the newest stayed


def test_a_page_is_rendered_once_even_when_requested_together(tmp_path):
    import threading

    d = pagecache.DiskPages(tmp_path)
    calls = []

    def slow():
        import time

        calls.append(1)
        time.sleep(0.05)
        return b"webp"

    out = []
    ts = [threading.Thread(target=lambda: out.append(d.get_or_render("d", 3, 900, slow))) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(calls) == 1 and all(b == b"webp" for b, _ in out) and sum(1 for _b, hit in out if not hit) == 1


def test_the_cited_pages_and_ranges_are_found_in_the_shipped_review():
    pages = prepare.cited_pages()
    assert 200 <= len(pages) <= 300 and len(set(pages)) == len(pages)  # distinct cited pages (the plan counted 249)
    assert len(showcase.cited_ranges()) >= 300  # distinct cited spreadsheet ranges (354 cited, 343 distinct)


@needs_dataset
def test_prepared_pages_are_served_without_pdfium_as_webp_with_validators(client, monkeypatch):
    h, rid = evaluator(client)
    o = client.get(f"/api/v2/reviews/{rid}/observations/F-02", headers=h).json
    ref = next(r for r in o["refs"] if r["kind"] == "pdf")
    done = prepare.prepare_pages([(ref["doc_id"], ref["page"])], widths=(1200,))
    assert done["rendered"] + done["present"] == 1
    calls = []
    for name in ("render_pdf", "render_webp", "render_image"):  # any pdfium use from here on is a failure
        monkeypatch.setattr(dataset, name, lambda *a, _n=name, **k: calls.append(_n) or (_ for _ in ()).throw(AssertionError(_n)))
    url = f"/api/v2/reviews/{rid}/pages/{ref['doc_id']}/{ref['page']}?w=1200"
    r = client.get(url, headers={**h, "Accept": "image/webp,image/png,application/json"})
    assert r.status_code == 200 and r.mimetype == "image/webp" and r.data[:4] == b"RIFF" and r.headers["X-Page-Cache"] == "hit"
    assert r.headers["Cache-Control"] == "private, max-age=3600" and "Accept" in r.headers["Vary"]
    assert len(r.data) <= 160 * 1024, "one page image budget: 150 KB (text pages 90 KB)"
    assert client.get(url, headers={**h, "Accept": "image/webp", "If-None-Match": r.headers["ETag"]}).status_code == 304
    # a client without WebP gets PNG (rendered by pdfium: this is the fallback, not the path of the interface), with another validator
    monkeypatch.undo()
    png = client.get(url, headers=h)
    assert png.mimetype == "image/png" and png.headers["ETag"] != r.headers["ETag"]
    assert not calls


@needs_dataset
def test_a_boxed_page_is_still_a_png_and_the_width_buckets_share_one_file(client):
    h, rid = evaluator(client)
    o = client.get(f"/api/v2/reviews/{rid}/observations/F-02", headers=h).json
    ref = next(r for r in o["refs"] if r["kind"] == "pdf" and r.get("bbox"))
    base = f"/api/v2/reviews/{rid}/pages/{ref['doc_id']}/{ref['page']}"
    accept = {"Accept": "image/webp,image/png"}
    boxed = client.get(f"{base}?w=600&hl={ref['ref_id']}", headers={**h, **accept})
    assert boxed.mimetype == "image/png" and boxed.data[:4] == b"\x89PNG"
    a, b = client.get(f"{base}?w=1001", headers={**h, **accept}), client.get(f"{base}?w=1200", headers={**h, **accept})
    assert a.mimetype == "image/webp" and a.headers["ETag"] == b.headers["ETag"]  # 1001 snaps up to the 1200 bucket


# ------------------------------------------------------------------ parsed-review cache
def _write_run(d: pathlib.Path, rid: str, size: int) -> pathlib.Path:
    p = d / f"{rid}.json"
    p.write_text(json.dumps({"id": rid, "pad": "x" * size}), encoding="utf-8")
    return p


def test_run_cache_is_bounded_in_items_and_in_bytes(tmp_path):
    c = runcache.RunCache(max_items=4, max_bytes=int(1000 * runcache.PARSED_FACTOR * 3.5))  # room for 3 runs of ~1 KB by bytes
    paths = {f"r{i:02d}": _write_run(tmp_path, f"r{i:02d}", 1000) for i in range(10)}
    for rid, p in paths.items():
        c.load(rid, p)
        s = c.stats()
        assert s["items"] <= 4 and s["bytes"] <= c.max_bytes
    assert c.stats()["items"] == 3  # the byte bound (3), not the count bound (4), held
    c.load("r09", paths["r09"])
    assert c.stats()["hits"] == 1  # the newest is still cached
    before = c.stats()["misses"]
    c.load("r00", paths["r00"])
    assert c.stats()["misses"] == before + 1  # the oldest was evicted
    # a file larger than the whole budget is parsed for the caller but never kept
    big = _write_run(tmp_path, "huge", 100_000)
    assert c.load("huge", big)["id"] == "huge" and "huge" not in c._items


def test_run_cache_parses_again_after_a_save(tmp_path):
    c = runcache.RunCache()
    p = _write_run(tmp_path, "r1", 10)
    assert c.load("r1", p)["pad"] == "x" * 10
    p.write_text(json.dumps({"id": "r1", "pad": "changed"}), encoding="utf-8")
    assert c.load("r1", p)["pad"] == "changed"


def test_read_requests_never_change_the_stored_review_or_the_cached_object(client):
    from server.api.state import run_path

    h, rid = evaluator(client, visitor="f1" * 16)
    stored = run_path(rid).read_bytes()
    cached = json.dumps(runcache.CACHE.load(rid, run_path(rid)), sort_keys=True)
    for path in ("", "?view=overview", "/observations", "/observations/F-02", "/decision", "/corridor", "/history", "/pages/d_dpr/27"):
        client.get(f"/api/v2/reviews/{rid}{path}", headers=h)
    client.get("/api/v2/me/desk", headers=h)
    assert run_path(rid).read_bytes() == stored
    assert json.dumps(runcache.CACHE.load(rid, run_path(rid)), sort_keys=True) == cached


def test_two_hundred_visitors_stay_inside_the_memory_bound(tmp_path):
    """Every visitor holds a review; with the production bounds the cache never holds more than MAX_ITEMS or MAX_BYTES of them."""
    c = runcache.RunCache()
    for i in range(200):
        p = tmp_path / f"w{i:03d}.json"
        p.write_text(json.dumps({"id": i, "pad": "y" * 2_000_000}), encoding="utf-8")  # about the size of a real copy
        c.load(f"w{i:03d}", p)
        assert c.stats()["bytes"] <= runcache.MAX_BYTES and c.stats()["items"] <= runcache.MAX_ITEMS
        p.unlink()


# ------------------------------------------------------------------ slim Overview bundle and one-round-trip enter
def test_overview_bundle_is_small_and_leaves_the_full_bundle_intact(client):
    h, rid = evaluator(client, visitor="f2" * 16)
    full = client.get(f"/api/v2/reviews/{rid}", headers=h)
    slim = client.get(f"/api/v2/reviews/{rid}?view=overview", headers=h)
    assert slim.status_code == 200 and slim.json["slim"] is True and "slim" not in full.json
    assert len(slim.data) < len(full.data) * 0.25, "the Overview bundle is a fraction of the full one"
    assert [o["id"] for o in slim.json["observations"]] == [o["id"] for o in full.json["observations"]]
    ids = set(full.json["counts"]["critical_to_decide_ids"])
    for o, f in zip(slim.json["observations"], full.json["observations"]):
        assert o["grade"]["display"] == f["grade"]["display"] and o["status"] == f["status"] and o["title"] == f["title"] and o["chainage"] == f["chainage"]
        assert ("refs" in o) == (o["id"] in ids) and (o["id"] not in ids or o["refs"] == f["refs"])
    for k in full.json:  # everything else is the same
        if k != "observations":
            a, b = slim.json[k], full.json[k]
            if isinstance(a, dict) and "checked_at_utc" in a:  # a clock stamp that may tick between the two requests
                a, b = {x: y for x, y in a.items() if x != "checked_at_utc"}, {x: y for x, y in b.items() if x != "checked_at_utc"}
            assert a == b, k
    again = client.get(f"/api/v2/reviews/{rid}", headers=h)  # a slim request did not change what the full one returns
    from server import httpcache

    assert httpcache.etag_of(again.data) == httpcache.etag_of(full.data)  # same body apart from the record check's own clock


def test_enter_answers_what_the_separate_requests_answer(client):
    r = client.post("/api/v2/enter", json={"visitor": "f3" * 16})
    assert r.status_code == 200
    j = r.json
    h = {"Authorization": "Bearer " + j["login"]["token"]}
    rid = j["login"]["sample"]["review_id"]
    assert j["me"] == client.get("/api/v2/me", headers=h).json
    assert j["review"] == client.get(f"/api/v2/reviews/{rid}?view=overview", headers=h).json
    assert j["decision"] == client.get(f"/api/v2/reviews/{rid}/decision", headers=h).json
    only = client.post("/api/v2/enter", json={"visitor": "f4" * 16, "prime": "none"}).json
    assert "review" not in only and only["me"]["evaluator"] is True
    assert client.post("/api/v2/enter", data="not json", content_type="text/plain").status_code == 200  # a visitor id is minted


# ------------------------------------------------------------------ visitor creation
def test_a_new_copy_shares_nothing_with_the_shipped_review():
    from server import clone

    src = showcase.source()
    before = json.dumps(src, sort_keys=True)
    a = clone.make_sample_copy(src, "evaluator", "k" * 32)
    b = clone.make_sample_copy(src, "evaluator", "j" * 32)
    a["observations"][0]["title"] = "changed"
    a["refs"] = None
    assert json.dumps(src, sort_keys=True) == before and b["observations"][0]["title"] != "changed" and a["id"] != b["id"]
    assert showcase.fresh_source() is not showcase.fresh_source()
