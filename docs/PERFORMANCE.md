# Performance

Budgets, what was changed to meet them, measured before and after, and how to measure again. Written for the evaluator on
a slow office link and for the production target (t3.medium, one gunicorn worker with 8 threads, behind Caddy).

## 1. Budgets

| # | Journey (new visitor, cold cache) | Throttled | Broadband |
|---|---|---|---|
| ENTRY | URL -> the sourced finding (F-02 with its "DPR p. 27" link) visible on the entry screen | <= 1.8 s | <= 0.5 s |
| J1 | click "Open the NH-753B review" -> Overview with the first Critical row and its source | <= 3.0 s | <= 1.0 s |
| J2 | click F-02 -> its cited page image on screen and decoded | <= 3.5 s | <= 0.5 s |
| Bytes | first load on the wire (HTML, script, style, entry boot data) | <= 120 KB | |
| Pages | no page image fetched twice, none rendered on request | | |

Throttled profile (as in `tests/test_perf_budget_browser.py`): 1.6 Mbps down, 750 kbps up, 300 ms round trip, 4x CPU slowdown
(Chrome DevTools Protocol), cold HTTP cache, one new visitor per run, median of 3 runs. `tests/perf_budget.json` holds the
numbers the test enforces.

## 2. What was changed

| Area | Change | Where |
|---|---|---|
| Page images | Right-sized WebP (smaller of lossless and q70) in four width buckets (600/900/1200/1800); the interface asks for one width per screen (1200 desktop, 900 phone); no hidden phone crop is fetched on a desktop; the next page is prefetched at the displayed width after the visible images load; boxed (`hl`) pages and clients without WebP get PNG; the format is part of the ETag and `Vary: Accept` | `server/dataset.py`, `server/pagecache.py`, `server/api/reviews.py`, `ui/src/app/pageImage.js`, `SourcePane.jsx` |
| Prepared pages | The ~250 cited pages (900 and 1200 px) and the 354 cited spreadsheet ranges are prepared **once in a separate process** into `store/cache/pages` (disk LRU, `PAGE_CACHE_MB`, ETag) and `store/cache/xlsx`; no pdfium or workbook is touched on a request. The in-worker spreadsheet pre-warm thread was removed | `server/prepare.py`, `server/showcase/__init__.py` |
| Static files | Content-hashed names (`main-<hash>.js`, `chunks/*-<hash>.js`, `main-<hash>.css`), `Cache-Control: public, max-age=31536000, immutable`, ETag/304, pre-compressed brotli, zstd and gzip copies written at build and chosen by `Accept-Encoding`; `Vary: Accept-Encoding`; path traversal refused | `server/staticfiles.py`, `ui/build.sh`, `ui/postbuild.mjs` |
| HTML | `no-cache` with ETag/304; gzip; `modulepreload` links from the real import graph of the route; public boot data (`<script type="application/json" id="boot">`: the summary and the role catalogue) | `server/shell.py`, `server/boot.py` |
| Entry screen | Server-rendered at build time (`renderToString`) from the same boot data and hydrated, so the sourced finding is real HTML with real links; used only while it matches the current data (`entry.json` carries the boot version) | `ui/ssr.mjs`, `ui/src/ssr.jsx`, `ui/src/main.jsx` |
| JSON | gzip for every textual answer; the role catalogue and summary are `public` with ETag/304; authenticated JSON stays `private, no-cache` with ETag/304 and `Vary: Authorization` | `server/httpcache.py`, `server/public.py` |
| Compression at the proxy | `deploy/Caddyfile`: hashed files straight from `ui/dist` with `file_server { precompressed br zstd gzip }` and immutable caching; zstd/gzip for the rest; keep-alive to gunicorn. **Written but not run** (no Caddy in the build environment): validate with `caddy validate` | `deploy/Caddyfile`, `deploy/oracle-setup.sh` |
| Overview | `GET /api/v2/reviews/<rid>?view=overview` is a slim projection (74 KB instead of 427 KB, identical values for what the Overview reads); the full bundle loads only on the other tabs; the Overview opens on the slim one | `server/reviews.py`, `ui/src/app/useReview.js`, `Review.jsx` |
| Enter | `POST /api/v2/enter` signs in and returns the account, the Overview bundle and the Decision data in one answer (about 100 ms warm), instead of four requests in sequence | `server/api/reviews.py`, `ui/src/app/enter.js` |
| Memory | Parsed reviews are cached in a bounded LRU (8 reviews, `RUN_CACHE_MB` = 64 MB, size estimated as file size x 3.5; measured 2.96); read paths share one parsed object and never change it | `server/runcache.py` |
| New visitors | A sample copy is made by parsing the cached source text instead of a deep copy (about 65 ms against 130-250 ms); the access index is primed after the save | `server/clone.py`, `server/access.py` |
| Repeated reads | A desk read already in flight is joined (no second `/api/v2/me/desk`) | `ui/src/features/desk/useDesk.js` |

Not done, on purpose: a service worker, SQLite, msgpack, a CDN, Preact, AVIF, more than one gunicorn worker, an unbounded run cache,
pre-warming spreadsheets in the web worker. Lazy copy-on-write sample copies (#9) were left out: fourteen modules read run files directly,
so the saving did not justify the risk; the sample-copy storm is serialized by `_SAMPLE_LOCK` (50 visitors cost 50 x ~65 ms).

## 3. Measured, before and after

Laptop (Windows 11, Chrome, Python 3.12, Flask dev server on localhost, one process), prepared pages and sheets, three runs each,
median. "Before" is commit `df2dfab`, "after" is the head of this branch. The same harness drove both.

| Journey | Before (3G) | After (3G) | Budget | Before (broadband) | After (broadband) | Budget |
|---|---|---|---|---|---|---|
| ENTRY: URL -> sourced finding | 4.9 s | 0.6 s | 1.8 s | 0.95-1.8 s | 0.11 s | 0.5 s |
| ENTRY first paint (FCP) | 4.2 s | 1.1 s | | 0.3-1.3 s | 0.14 s | |
| J1: click -> first sourced Overview row | 4.2 s | 2.0 s | 3.0 s | 1.84 s | 0.24 s | 1.0 s |
| J1: URL -> first sourced Overview row, total | 9.3 s | 3.9 s | | 2.5 s | 1.55 s | |
| J2: click F-02 -> page image decoded | 11.7 s | 2.8 s | 3.5 s | 0.90 s | 0.14 s | 0.5 s |
| J2 bytes on the wire | 1883 KB | 253 KB | | | | |
| J1 bytes on the wire (entry + Overview) | 515 KB | 159 KB | | | | |
| ENTRY bytes on the wire | (HTML 9 KB + JS/CSS, ~90 KB) | 103 KB | 120 KB | | | |
| J1 requests / longest chain | 36 / 12 | 31 / 9 | | 35 / 13 | 30 / 9 | |
| Spreadsheet cell view, first open | 7.7 s (8 s server CPU) | 0.5 s | | | 0.05 s | |
| Return visit to the Overview | 4.1-5.9 s | 2.3-3.3 s | | | 0.28 s | |
| Layout shift on entry | | 0.00 | 0.02 | | 0.00 | |

Entry bundle: `main.js` 141.8 KB raw, 40.2 KB brotli (45.9 KB gzip); `main.css` 74.8 KB raw, 12.7 KB brotli; the whole interface
811 KB raw, 207 KB brotli. Server CPU for J1 fell from about 9.5 s to 0.3-0.5 s, mostly the removed spreadsheet pre-warm and the
page renders.

Raw outputs: `reviews/gate2/PERF_RESULTS.md` (workspace), `tests/perf_results.json` (last run of the opt-in test).

### What is not met or not measured

* The first of the three throttled entry runs is slower than the median (1.8 s: cold JIT and a cold OS file cache); the budget is on the
  median. A first-ever visit on a cold server can still take about 1.8 s.
* A click before hydration finishes follows the real `/evaluate` link (a full page load from the browser's memory cache) instead of
  the in-page route; that is the cost of keeping the finding a real link and is already inside the 2.0 s above.
* gunicorn behind Caddy on a t3.medium was **not measured** (laptop numbers only); Caddy's configuration is untested. CDP
  throttling does not model TCP/TLS set-up, HTTP/2 or a real tunnel.
* True copy-on-write sample copies (#9) were not done; the 200-visitor cold-start storm is bounded (serialized, ~65 ms each) rather than removed.

### 3.1 Upload engine on the real NH-753B files

Six of the real files (the main report, schedules A to D and the workbook) were run through the upload engine on one laptop. Wall
time was about 115 s in the audit (the main report 26 s, the schedules and the workbook 89 s); 85 of 85 checks ran and the run
produced 92 findings before the precision work. After it, two runs of the same files took 109 s (made while the test suite was
running) and 70 s (idle machine); the difference is load, not a speed-up. These are single runs on one machine, not medians, and
the speed budgets of section 1 do not apply to them (they apply to opening a saved review). The findings are compared with the
reference analysis in [ENGINE_VS_ANALYST.md](ENGINE_VS_ANALYST.md).

## 4. Measuring again

```sh
python -m server.prepare                     # pages and spreadsheet ranges (once; resumable)
ui/build.sh                                  # hashed files, precompressed copies, server-rendered entry
DRISHTI_E2E=1 python -m pytest tests/test_perf_budget_browser.py -s     # throttled and broadband budgets (needs Chrome and Playwright)
DRISHTI_E2E=1 UPDATE_PERF=1 python -m pytest tests/test_perf_budget_browser.py -s   # also write tests/perf_results.json
python -m pytest tests/test_perf.py          # cache headers, validators, encodings, page cache, run-cache bound, no pdfium call
```

`PERF_RUNS=5` raises the number of runs; `DRISHTI_PERF_STORE=<dir>` reuses a store with prepared pages (otherwise 12 observations'
pages are prepared first).

## 5. Deployment

* `ui/build.sh` needs node, esbuild and react 18.3.1 in `NODE_PATH`; it writes `ui/dist` (commit it separately from source changes).
  `.gitattributes` keeps `ui/dist` byte-for-byte so the pre-compressed copies match.
* `python -m server.prepare` after every deployment that changes the showcase or the documents (the service also starts it in the background).
* `deploy/oracle-setup.sh` installs `deploy/Caddyfile` with the domain and root filled in; run `caddy validate` before the restart.
* Settings: `PAGE_CACHE_MB`, `RUN_CACHE_MB`, `DRISHTI_PREPARE`, `DRISHTI_UI_DIR` (docs/OPERATIONS.md).
