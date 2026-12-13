# DPR Drishti - operations on a small budget

Target: one AWS `t3.medium` instance (2 vCPU, 4 GiB), about USD 130 of credit, Gemini free tier. Nothing in the design
needs more: a single gunicorn worker, no queue service, no database, no autoscaling.

## Run

Python **3.10 or newer** (tested on 3.10.22 and 3.12.10; the Dockerfile and `render.yaml` use 3.11). Install from `requirements.txt` on every version;
the pinned sets are `requirements-py310.lock` (tested on 3.10, use it for 3.10 and 3.11) and `requirements.lock` (**3.12 only**: its numpy has no 3.10 build).

```sh
pip install -r requirements.txt
export GEMINI_API_KEY=...        # optional; without it every feature works rules-only
export DRISHTI_SECRET=...        # signs sign-in tokens and keys the audit log (auto-generated under store/ if unset)
gunicorn -c deploy/gunicorn.conf.py -w 1 --threads 8 -t 300 --keep-alive 75 --graceful-timeout 30 -b 0.0.0.0:8080 server.app:app
```

Why these flags: the app runs one worker with threads because analysis jobs live in memory. `--keep-alive 75` keeps
idle connections open longer than the proxy's idle reuse window; the gunicorn default (2 s) is shorter than Caddy's, so a
reused connection could be closed just as Caddy sent a request on it, which showed up as an occasional `502` on the
heartbeat. `-t 300` covers long analyses; `--graceful-timeout 30` lets running requests finish on restart. Do not add
`--max-requests` (it would drop running jobs). The heartbeat (`POST /api/heartbeat`) is in memory only, with no
disk access, and the browser sends it every 20 s and not from a hidden tab. In Caddy add, inside `reverse_proxy`:
`transport http { keepalive_idle_conns_per_host 8 keepalive 30s }` and `lb_try_duration 5s` so one retry is invisible.

`deploy/oracle-setup.sh` installs the same as a systemd service on an Ubuntu VM (keep the key in the service's
environment file, never in the repository). Health check: `GET /api/health`; status page data: `GET /api/system/status`.

## NH-753B source documents (`DRISHTI_DATASET_DIR`)

The sample review is the analyst-verified NH-753B analysis (`data/nh753b/FINAL_ANALYSIS.json`, imported to
`server/showcase/nh753b.json`). Its observations point at pages, cells and slides of the NHAI documents. **Those
documents are never committed to git**; the server reads them from a folder:

| Where | Path |
|---|---|
| Server (deployment) | `~/nh753b` (for the service user), or set `DRISHTI_DATASET_DIR=/home/<user>/nh753b` in the service environment file |
| Laptop (development) | `~/Downloads/NH753B Sagbara Netrang-20261130T173359Z-1-001` (the extracted hackathon folder) is found automatically |

Copy the extracted folders as they are (`Reports-.../Reports/*.pdf`, `Technical Schedules (PDF Files)-.../...`,
`Typical Cross Sections-.../...`, `PATSC Documents-.../...`, `Plan & Profile & Alignment Data-.../...`). If the copy is
flattened, files are found by name anywhere below the folder. Check with `GET /api/system/status` -> `dataset`
(`available`, `found` of `documents`); Administration shows the same. Without the folder the review still opens and
every quote is shown as text; only the page images, cell views and slide text are unavailable.

```sh
rsync -a "NH753B Sagbara Netrang-20261130T173359Z-1-001/" server:~/nh753b/   # once, from the laptop
```

Page images are rendered by pdfium under the process-wide lock (`server/pdfium_lock.py`), one at a time. The pages the
review cites (about 250, in the 900 and 1200 px widths, as WebP) and the 354 cited spreadsheet ranges are prepared **once, in
a separate process**, so no request waits for pdfium or a workbook:

```sh
python -m server.prepare              # pages and sheets (resumable; --pages, --sheets, --first N)
```

Importing the application starts nothing. The preparation starts from an explicit hook: `deploy/gunicorn.conf.py` (`when_ready`, once in the gunicorn master, not on a
`kill -HUP` reload) and `python -m server.app`; `DRISHTI_PREPARE=0` turns the hook off (the deployment script writes `DRISHTI_PREPARE=0` and leaves the
first run to you). Run it by hand before visitors arrive: **45-90 minutes on a t3.medium** (about 25-40 on a laptop), resumable, so use
`nohup nice -n 10 .venv/bin/python -m server.prepare > prepare.log 2>&1 &` and stop it with `pkill -f server.prepare`. It holds a lock, so a second start exits at once. Results live in `store/cache/pages` (LRU, capped by `PAGE_CACHE_MB`) and `store/cache/xlsx`; `retention.py` leaves
`store/cache` alone. They are derived from the NHAI documents, so they are not committed. See `docs/PERFORMANCE.md`.

Regenerate the showcase after a new analysis (no network, no language model):

```sh
python -m server.showcase.import_analysis data/nh753b/FINAL_ANALYSIS.json   # writes server/showcase/nh753b.json
```

On start-up the server installs it as a pinned, read-only review and signs its review record with this server's
secret; a stored copy whose record check fails is re-installed from the shipped file. Evaluators each receive their
own copy on sign-in ("Reset the sample" archives it and makes a new one).

## Settings (environment)

| Variable | Default | Effect |
|---|---|---|
| `DRISHTI_STORE` | `./store` | data directory |
| `DRISHTI_DATASET_DIR` | see above | folder holding the NHAI documents of the sample review |
| `GEMINI_API_KEY` | none | enables AI wording / summaries; read from the environment only |
| `GEMINI_DAILY_CALLS` | 200 | daily cap; after it the AI state is `exhausted`, rules-only continues |
| `GEMINI_RPM` | 10 | token-bucket calls per minute |
| `GEMINI_CALL_BUDGET` | 60 | legacy per-job ceiling (superseded by `AI_CALLS_PER_RUN`) |
| `AI_CALLS_PER_RUN` | 12 | hard cap on Gemini calls one analysis may spend (analysis phase plus on-demand wording) |
| `AI_EXPLAIN_TOP_N` | 6 | besides every Critical/Major, this many top-confidence observations may be worded by AI |
| `AI_SEND_IMAGES` | 0 | `1` lets drawing page images go to Gemini; default keeps images on the server |
| `PAGE_CACHE_MB` | 400 | size cap of the page-image cache on disk (`store/cache/pages`, least recently used pages go first) |
| `RUN_CACHE_MB` | 64 | memory cap of the parsed-review cache (`server/runcache.py`; also at most 8 reviews; sized by file size x 3.5) |
| `DRISHTI_PREPARE` | 1 | `0` stops the start-up hook (gunicorn `when_ready`, `python -m server.app`) from starting `python -m server.prepare`; importing the app never does |
| `SAMPLE_COPIES_KEPT` / `SAMPLE_TTL_HOURS` / `SAMPLE_MAX_MB` | 600 / 168 / 2000 | sample copies kept, evicted by **last activity** (a review opened again stays; copies idle a week or beyond the allowance go first) |
| `SAMPLE_NEW_PER_IP_HOUR` | 6 | new sample copies one address may start per hour (an evaluator copy plus the four levels); then a plain message, the existing review is kept |
| `SHEET_VIEW_MAX_ROWS` / `_COLS` / `_CELLS` | 400 / 60 / 12000 | largest cell range of a spreadsheet view for a range the review cites (`POST /api/page/view`); any other range may be `SHEET_SLICE_MAX_ROWS` x `_COLS` (60 x 30); larger is a 400 `range_too_large` |
| `SHEET_VIEW_MAX_KB` | 2048 | largest spreadsheet view answer |
| `SHEET_CACHE_MAX_MB` / `SHEET_SLICE_CACHE_MAX_MB` | 64 / 16 | byte caps (least recently used first) of the prepared views and of other ranges |
| `PUBLIC_BASE_URL` | unset | public origin used for every absolute URL (`/guide`, `/llms.txt`, `/sitemap.xml`, `robots.txt`, `og:url`, `og:image`, `twitter:image`), for example `https://drishti.3-111-119-33.sslip.io`; no trailing slash; ignored when it is not a plain `http(s)` address. Set it behind a reverse proxy |
| `DRISHTI_TRUST_PROXY` | 0 | `1` lets `X-Forwarded-Proto` and `X-Forwarded-Host` set the origin when `PUBLIC_BASE_URL` is unset, and only for a connection from the loopback address (the local Caddy); the same headers from any other address are ignored |
| `DRISHTI_UI_DIR` | `ui/dist` | folder of the built interface (tests and measurements) |
| `DRISHTI_SECRET` | generated | HMAC secret for tokens and audit chain; persisted at `store/.secret` if not supplied |
| `DRISHTI_ALLOW_HEADER_AUTH` | 0 | `1` trusts `X-Officer` headers (tests / local development only, never in production) |
| `DRISHTI_TOKEN_TTL_HOURS` | 12 | lifetime of a sign-in token |
| `RATE_LIMIT_SCALE` | 1.0 | multiplies the per-minute rate limits (see `docs/API.md`) |
| `MAX_JOBS` | 2 | concurrent analyses; others wait with a visible queue position |
| `MAX_UPLOAD_MB` | 200 | largest request body |
| `MAX_PAGES_PER_RUN` | 3000 | analysis refuses larger DPR sets (split into volumes) |
| `STORE_MAX_MB` | 4096 | disk budget; oldest unpinned runs and orphaned uploads/caches are pruned beyond it |
| `KEEP_RUNS` | 40 | recent runs kept (pinned showcase runs are always kept) |
| `CV_MAX_PAGES` | 400 | computer-vision features sampled beyond this many pages |
| `OCR_ENABLED` | 1 | Tesseract fallback for scanned pages (needs the binary) |
| `DRISHTI_WORKERS` | cpu-1 | PDF page workers |
| `REPORT_AI_TIMEOUT` | 8 | seconds the report waits for an AI summary |
| `AI_CALLS_PER_TOKEN_DAY` | 25 | AI calls one visitor may use per day; the UI shows when it is used |
| `AI_CALLS_PER_IP_DAY` | 100 | AI calls per client IP per day |
| `AI_RESERVE_CALLS` | 40 | part of `GEMINI_DAILY_CALLS` kept back for the team; visitors are paused once only this is left |

## Sample copies and performance

**Sample copies.** Each evaluator visit and each role sign-in makes an owned copy of the NH-753B review (about 2.4 MB).
Copies are pruned by `retention.prune_samples()` after every new copy and at start-up: at most `SAMPLE_COPIES_PER_VISITOR`
(6) per visitor, `SAMPLE_COPIES_KEPT` (200) in all, none idle longer than `SAMPLE_TTL_HOURS` (72), archived copies after one
hour, and the oldest first when copies together pass `SAMPLE_MAX_MB` (1000). Pinned showcase reviews and copies that have been
forwarded by an officer sign-in are never touched by this rule. Test: `tests/test_gate2_server.py`.

**Caching.** Read-only requests (review bundle, observation list, one observation, corridor data) take the parsed review
from a small in-process cache keyed by file modification time and size (`server/api/state.py` `load_run_ro`); a save
invalidates it, and a writer always reads the file. Spreadsheet source panes read a cell window from the file stream (not the
whole workbook) and keep each cited range under `store/cache/xlsx/`; a background thread prepares every cited range at
start-up when the NHAI documents are present. Cold spreadsheet pane: about 3 to 4 s (cost workbook) and 0.2 s (curve
report); warm: a file read.

**Measured** (one Flask process, Windows laptop, `RATE_LIMIT_SCALE=50`, 15 requests per simulated user, p50 / p95 in ms,
requests per second; script `load.py` in the working notes of the Gate 2 fix; numbers vary by machine):

| Request | Users | Before p50 / p95 / rps | After p50 / p95 / rps |
|---|---|---|---|
| Review bundle | 1 | 77 / 92 / 12.6 | 50 / 255 / 10.0 |
| Review bundle | 5 | 281 / 389 / 17.1 | 64 / 105 / 73.0 |
| Review bundle | 20 | 1206 / 1388 / 16.4 | 311 / 799 / 52.8 |
| Observation list | 1 | 69 / 77 / 14.5 | 31 / 87 / 20.4 |
| Observation list | 5 | 275 / 375 / 18.1 | 55 / 255 / 49.9 |
| Observation list | 20 | 1206 / 1452 / 16.3 | 338 / 1513 / 41.8 |
| One observation | 1 | 45 / 55 / 22.2 | 44 / 115 / 18.7 |
| One observation | 5 | 197 / 281 / 23.9 | 25 / 333 / 67.6 |
| One observation | 20 | 840 / 1026 / 23.3 | 99 / 562 / 119.6 |

The single-user p95 got no better (a first read after a save parses the file once); concurrent readers got three to
five times faster at the median. The server still runs one process, so a burst of 20 simultaneous visitors queues; see the
cost estimate for the larger VM.

## AI quota maths (Gemini free tier, `GEMINI_DAILY_CALLS=200`)

Goal: about 30 analyses a day inside 200 calls, i.e. an average of at most 6 calls per analysis.

| Where calls go | Calls | Why it stays small |
|---|---|---|
| Analysis phase (reading parameters from pages the rule lexicon cannot parse; rule normalisation) | typically 2-4, never more than `AI_CALLS_PER_RUN` | only lexicon-blind pages, 4 pages per call; results cached by content hash, so re-running the same DPR costs 0 |
| Optional AI wording | 1 per 12 observations | only Critical, Major and the top-N others are eligible, requested on demand (one batched call via `explain-top`, or one per observation); existing wording is never regenerated |
| Report executive summary | 0 by default | a saved summary is served from the cache; a new one needs `?ai=1` |
| Page images | 0 | never sent unless `AI_SEND_IMAGES=1` |

Typical total about 4-6 calls per analysis, so 30 analyses use roughly 120-180 of the 200 calls. The hard ceiling is
12 calls per analysis, which would allow only about 16 analyses a day if every one hit the ceiling. These are design
estimates from the call structure, **not measured on live traffic** (no live Gemini load test has been run). The meter in
`GET /api/system/status` (`ai.used_today`, `ai.cap`, `ai.remaining`, `ai.analyses_left_estimate`) shows the real figure; when
the cap is reached the state becomes `exhausted`, wording pauses and the rule-based review continues unchanged.

## Cost guard behaviour

- **AI quota**: persistent daily counter (`store/usage.json`), token bucket, back-off on 429, circuit breaker that opens
  after 4 consecutive failures for 2 minutes then retries once. Identical prompts are served from the response cache and
  never cost quota, even when exhausted. The UI reads `ai.state` and shows "AI explanations paused - rule-based review
  continues; saved analyses are available".
- **Disk**: retention runs at start and after every analysis; temp uploads older than an hour are removed. The watchdog in
  `/api/system/status` reports free disk (and memory if `psutil` is installed).
- **Abuse**: sign-in tokens gate every mutating route and rate limits protect the expensive ones, so an anonymous visitor
  cannot burn the AI quota or start analyses in a loop (see `docs/SECURITY.md`).
- **CPU / memory**: heavy steps are opt-in or capped (OCR of drawings, vision reads, `CV_MAX_PAGES`, `MAX_JOBS`).

## Monthly cost estimate (approximate, USD; verify in the AWS pricing calculator)

Assumes the Mumbai (ap-south-1) region, Linux on-demand, running 24x7. Figures are list prices as I know them and can change.

| Item | Basis | Per month |
|---|---|---|
| Compute | t3.medium about 0.045 USD/h x 730 h | about 33 |
| Storage | 30 GB gp3 about 0.09 USD/GB-month | about 3 |
| Public IPv4 / Elastic IP | about 0.005 USD/h x 730 h | about 3.7 |
| Data transfer out | first 100 GB/month free; a review UI moves little | about 0 to 2 |
| Gemini | free tier | 0 |
| **Total (24x7)** | | **about 40** |

USD 130 therefore covers roughly three months of continuous running. To stretch it: stop the instance outside evaluation
windows (a stopped instance costs only the disk and the Elastic IP, about 7 per month), or use a smaller burst-friendly size
for demos. Saved showcase analyses mean evaluators can see complete output even if the instance was cold-started
without a Gemini key.

## Backups

The whole state is the `store/` directory. A nightly `tar` of `store/runs`, `store/library` and `store/activity.json` is
enough; uploads and caches can be regenerated from the originals.

## Deploying on a host shared with another service

`deploy/oracle-setup.sh` (read its header; `DRY_RUN=1` prints the plan and writes nothing) is written for a VM that already runs something else:

* the port is a parameter (`PORT`, default **8081**), gunicorn binds `127.0.0.1` only, and the script refuses a port already in use;
* an existing systemd unit of the same name is never overwritten (the new unit is written beside it and printed); the unit has `MemoryMax=1500M`,
  `RestartSec=3`, `TimeoutStopSec=45`, `KillMode=control-group` (stopping the service ends the preparation too) and `ExecReload` (`kill -HUP`, which no longer starts a preparation);
* the environment file is created 0600, a missing last newline is repaired before appending, nothing is quoted (systemd 249 keeps quotes in the value);
* **Caddy**: the script never writes `/etc/caddy/Caddyfile`. `deploy/Caddyfile` is a proxy-only site block (`encode zstd gzip`, `reverse_proxy 127.0.0.1:PORT` with
  `lb_try_duration 10s` so a 5-15 s restart does not show a 502; no `file_server`: the user `caddy` cannot read `/home/<user>`, and the app serves its hashed
  files with their pre-compressed copies itself). The script validates the block alone and prints it; `APPEND_CADDY=1` appends it after a backup and a
  `caddy validate` of the whole file, restoring the backup if that fails. Then `sudo systemctl reload caddy` (graceful). Not run in the environment that wrote it: validate on the host.
* Python 3.10: `python -m venv`, `pip install -r requirements.txt`, `python -m compileall -q server tests`, `python -m pytest tests -q -x` (about 5 minutes, no dataset needed) before the switch.
* After the switch: `ss -ltnp | grep -E ':8080|:8081'`; `curl -s -o /dev/null -w "%{http_code}" $H/%00` is 404; `POST /api/page/view` with `A1:AN60000` is 400;
  `curl -sI $H/guide` and the links in `/llms.txt` use the scheme the site is served on.

## Release checklist

1. `python -m server.showcase.build_summary --release-check` exits 0: it fails while the **demo video link** (`DRISHTI_VIDEO_URL`) or the repository link is unset. The
   site hides an unset video link, so with it unset one of the four hand-in artefacts cannot be found from the site: set it before the release.
2. Full `pytest`, `node --test ui/tests/*.test.mjs`, and the browser suites with real axe (`python tests/fetch_axe.py` once; then
   `DRISHTI_E2E=1 python -m pytest tests/test_first_minute_browser.py tests/test_e2e_review_workspace.py tests/test_roles_browser.py tests/test_perf_budget_browser.py -rs`
   and `tests/smoke_v2_chrome.py`, `smoke_desks_chrome.py`, `smoke_corridor_chrome.py`). An accessibility proof without axe **fails**, it does not skip.
3. `git archive` from a clean tree (`.gitattributes` keeps scripts LF and `tests/test_repo_hygiene.py` checks the exec bits).
