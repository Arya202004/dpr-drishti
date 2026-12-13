# DPR Drishti

**Detailed Project Report review for National Highways. Every observation opens onto the page, the quoted text and the
figure it rests on. The officer decides.**

- [Open the NH-753B review](#try-it-in-sixty-seconds): the live site at `/evaluate` (one click, no sign-in)
- [Plain-text guide](#try-it-in-sixty-seconds): `/guide` on the live site, readable without JavaScript
- Source code: <https://github.com/Arya202004/dpr-drishti>
- Demo video: the address is not set yet and is shown nowhere until it is (`server/data/public_links.json`)
- [Reviewer guide](docs/REVIEWER_GUIDE.md): each judging criterion mapped to a screen, a document, code and a test

<!-- counts:start -->
NH-753B sample review (NH-753B Sagbara-Netrang - Draft DPR R1): **87 observations** - 3 Critical, 22 Major, 42 Minor, 20 Advisory - from 15 documents.
215 structures compared; 345 quotes confirmed on their page; 37 checks with no observation; 24 not checked.
<!-- counts:end -->

Run locally (Python 3.10 or newer; `ui/dist` is included, Node is not needed):

```sh
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                   # the install source on every Python (3.10-3.12); exact tested sets: requirements-py310.lock (3.10/3.11), requirements.lock (3.12 only)
python -m server.app                              # listens on 127.0.0.1:8080 only; HOST=0.0.0.0 to share it
# open http://127.0.0.1:8080/guide, then http://127.0.0.1:8080/evaluate
```

**Where the 87 observations come from.** The NH-753B sample review is an analyst-verified analysis, imported from
`data/nh753b/FINAL_ANALYSIS.json` (`python -m server.showcase.import_analysis`). It is **not** output of the verification
engine run live: the analysis was prepared and checked by hand against the documents (every quote and cell re-checked), and
the server shows it without re-computing it. The rule-based engine in `server/verify` runs on documents that someone
uploads (v1 path: Upload, checks, review); it has been tested on a constructed sample of 23 known defects, not on the
NH-753B documents. No AI is called for the sample. The method is stated in the app (Help) and in `docs/REVIEWER_GUIDE.md`.

*Drishti* means vision. A reviewing officer gets a ranked list of observations on a Detailed Project Report (DPR):
arithmetic and chainage errors, values that contradict each other, structures that disagree between documents, and
deviations from a reference standard. The tool assists. Accepting, dismissing and approving stay human decisions,
recorded in a tamper-evident log across four review levels (PIU scrutiny, RO vetting, HQ technical scrutiny, Appraisal
desk). The entry screen and Help are in English and Hindi; every other screen is English only, and the language switch is hidden there rather than showing a half-translated page. Built for the NHAI Innovation Hackathon 8.0.

## Try it in sixty seconds

1. Start the server and open `/evaluate`. You are signed in as the evaluator on your own copy of the NH-753B
   Sagbara-Netrang review, on its Overview. The Critical observations are listed first, each with its source pages.
2. Press a source button (for example "DPR p. 27"). The page opens with the quoted text boxed.
3. Use the evaluator bar at the top to view the same review as each of the four levels; the screen keeps its place.
4. `/evaluate/observations/F-02` opens one finding directly; `/evaluate/corridor?ch=119700` opens the corridor at a
   chainage.
5. [docs/EVALUATOR_GUIDE.md](docs/EVALUATOR_GUIDE.md) is a longer guided path; [docs/README.md](docs/README.md) lists all
   documents.

The source PDFs of the NH-753B submission are not in this repository. Without them every observation, quote and count
still appears; the page image is replaced by a plain notice. Point `DRISHTI_DATASET_DIR` at the folder to see the
pages ([docs/OPERATIONS.md](docs/OPERATIONS.md)). Nothing needs an AI key: every check runs rules-only.

## What it does

| Step | What happens | Where |
|---|---|---|
| Upload | DPR (PDF, DOCX, XLSX), schedules, BOQ, drawings (PDF, DXF), alignment (KML, KMZ, CSV) | Home |
| Understand | Pages, tables, chainages, design parameters and IRC / MoRTH citations are extracted | `server/ingest`, `server/intel` |
| Verify | Deterministic checks give observations with severity, confidence, evidence and a stated reason | `server/verify` |
| Decide | The officer accepts or dismisses each observation, with a written reason for Critical and Major | Review |
| Approve | Four levels, each with its own view; returns need a reason; every action is hash-chained | Approvals |

## Features

- **Verification.** Document structure, design parameters, code citations (missing edition, superseded edition),
  arithmetic (column totals, quantity x rate = amount), chainage maths (extent, gaps, stated length against chainage
  difference, curve length L = pi R delta / 180), internal consistency, document integrity. Severity is Critical,
  Major, Minor or Advisory with a stated reason and a confidence value. "Insufficient evidence" is a valid outcome.
- **Evidence drawer.** Page image with the cited value highlighted, a check that the quote occurs on the cited page,
  the requirement relied on, a suggested action. Keyboard: A accept, D dismiss, J / K next / previous.
- **Cross-validation.** Schedules, BOQ, drawings, alignment and other reports are compared with the DPR: parameter
  matrix, project extent, structure registers (same type within 250 m is the same structure), BOQ totals against the DPR
  cost, drawing sheet coverage, structures drawn but not scheduled.
- **Visual review.** Alignment map (satellite or street, chainage labels, severity pins, go-to-chainage), 3D corridor
  (orbit, fly-along, drive-through), drawing viewer with title-block metadata and pins at the evidence location,
  structures register, review-quality panel, severity donut, category bars, chainage heat-strip, approval funnel,
  observations as KMZ for Google Earth.
- **Four-level approval.** Scrutiny desk, Technical review, Decision brief, Sanction console. Final approval is refused
  while a confirmed Critical is open unless the officer approves with conditions and writes a rationale.
- **Saved analyses.** Every run is kept; the "Recent analyses" list under each upload section reopens a result without
  re-analysis or an AI call.
- **Exports.** JSON, CSV, XLSX, DOCX, a full report and a summary (DOCX), extraction workbook, KMZ, print view.
- **Limits-aware.** Works without an AI key. Quota counter, rate limit, circuit breaker, response cache, job queue,
  upload caps and retention are built in. See [docs/OPERATIONS.md](docs/OPERATIONS.md).
- **Accessible.** Keyboard operable, visible focus, reduced-motion support, one light theme, responsive down to
  375 px.

## Honest limits

Read [docs/ETHICS.md](docs/ETHICS.md) for the full statement. In short:

- **It is an assistant, not an approver.** No path in the product approves a DPR automatically.
- **The IRC / MoRTH baseline is not an official clause library.** It is mined from one public reference DPR and a
  public edition catalogue, so most "deviation" findings read "differs from the reference project". Verified rule packs
  are supplied by the officer as a spreadsheet template.
- **The benchmark is self-made.** The bundled sample carries 23 planted defects; three of them are known misses that
  are listed on purpose (`server/demo/ground_truth.json`). That is a regression guard, not an accuracy claim.
  Precision and recall on real DPRs have not been measured.
- **Severity is calibrated by rules.** Confidence is the tool's own estimate, not a probability.
- **Drawing geometry is not interpreted.** Sheets are read from text layers, title blocks and optional OCR.
- **AI is optional.** When a key is configured and AI is on, only short text excerpts (never uploaded files; page images
  only if the operator sets `AI_SEND_IMAGES=1`) go to Google's Gemini API to read hard pages, word observations or
  summarise a report. With AI off or paused nothing is sent. Exactly what is sent is
  listed in [docs/ETHICS.md](docs/ETHICS.md#privacy-what-leaves-the-server).
- **Sign-in is a demonstration.** A role, no password; roles are attribution, not access control, until
  single sign-on is added ([docs/SECURITY.md](docs/SECURITY.md)).

## Architecture

```mermaid
flowchart LR
    subgraph Browser
      UI[React UI<br/>ui/dist]
    end
    subgraph Server["Flask server (single process, threads)"]
      API[api/*<br/>blueprints] --> JOBS[jobs<br/>queue + polling]
      JOBS --> ING[ingest / cv]
      ING --> INT[intel]
      INT --> VER[verify + cross]
      VER --> WF[approval + workflow]
      WF --> REP[report / exports]
      LLM[llm<br/>budget, cache, breaker] -. optional .-> VER
    end
    UI <--> API
    STORE[(store/<br/>runs, uploads, caches)] <--> Server
    LLM -.-> G[(Gemini API)]
```

Details: [docs/TECHNICAL.md](docs/TECHNICAL.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md),
[docs/API.md](docs/API.md).

## Quick start

Requirements: Python 3.10 or newer (tested on 3.10.22 and 3.12.10; the Dockerfile and render.yaml use 3.11). Optional: the Tesseract binary (OCR of scanned pages). Node is needed only to
rebuild the UI; `ui/dist` is included.

**Windows**

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m server.app
```

or double-click `START_DPR_DRISHTI.bat`. Open <http://localhost:8080>.

**Linux / macOS**

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
./run.sh                       # or: gunicorn -c deploy/gunicorn.conf.py -w 1 --threads 8 -t 300 -b 0.0.0.0:8080 server.app:app
```

`python -m server.app` binds `127.0.0.1` (this computer only). The container and the gunicorn lines bind `0.0.0.0` on purpose.

Optional AI wording: `export GEMINI_API_KEY=...` before starting. The key is read from the environment only; it is
never written to disk or sent to the browser.

Demonstration sign-in: pick a role on the first screen (no name, no password); it opens that level's copy of the sample review.

Rebuild the UI: `NODE_PATH=<dir with react, react-dom, react-icons, esbuild, three> ESBUILD=<esbuild binary> sh ui/build.sh`.

Regenerate the sample files and their ground truth: `python -m server.demo.make_demo`, then
`python -m server.showcase.build` to refresh the saved analyses.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | unset | Enables AI wording and summaries. |
| `GEMINI_DAILY_CALLS` | 200 | Daily call cap; afterwards the AI state is `exhausted` and rules-only review continues. |
| `GEMINI_RPM` | 10 | Requests per minute (token bucket). |
| `AI_CALLS_PER_RUN` | 12 | Calls one analysis may spend. |
| `AI_SEND_IMAGES` | 0 | `1` lets drawing page images go to Gemini. Default keeps images on the server. |
| `AI_CALLS_PER_TOKEN_DAY` | 25 | Daily AI calls per visitor (see docs/OPERATIONS.md). |
| `MAX_JOBS` | 2 | Concurrent analyses; others wait with a visible queue position. |
| `MAX_UPLOAD_MB` | 200 | Largest accepted request body. Also `MAX_FILE_MB` (100), `MAX_PDF_PAGES` (1500), `ZIP_MAX_RATIO` (100), `ZIP_MAX_UNPACKED_MB` (1024), `UPLOAD_MB_PER_TOKEN_DAY` (600). |
| `MAX_PAGES_PER_RUN` | 3000 | Refuses larger DPR sets (split into volumes). |
| `STORE_MAX_MB` | 4096 | Disk budget; oldest unpinned runs and orphaned uploads are pruned beyond it. |
| `KEEP_RUNS` | 40 | Recent runs kept (pinned saved analyses are always kept). |
| `CV_MAX_PAGES` | 400 | Computer-vision features are sampled beyond this many pages. |
| `OCR_ENABLED` | 1 | Tesseract fallback for scanned pages. |
| `DRISHTI_STORE` | `./store` | Data directory. |
| `DRISHTI_SECRET` | generated | Signs bearer tokens and the audit chain; generated and kept in the store if unset. |
| `DRISHTI_ALLOW_HEADER_AUTH` | unset | `1` accepts `X-Officer` headers (tests and local development only). |
| `DRISHTI_MOCK_LLM` | unset | `1` swaps Gemini for an offline test double. |
| `PORT` | 8080 | Port for `python -m server.app`. |
| `HOST` | `127.0.0.1` | Address for `python -m server.app`; set `0.0.0.0` to serve other computers. |
| `SAMPLE_COPIES_PER_VISITOR` | 6 | Sample copies one visitor may hold; also `SAMPLE_COPIES_KEPT` (600), `SAMPLE_TTL_HOURS` (168: idle for a week), `SAMPLE_MAX_MB` (2000), `SAMPLE_NEW_PER_IP_HOUR` (6 new copies per address per hour). |

## Deployment

Designed for one small VM (AWS t3.medium, single gunicorn worker, no database or queue service). See
[docs/OPERATIONS.md](docs/OPERATIONS.md) for the service setup, limits, cost guard, a monthly cost estimate and backups.
`deploy/oracle-setup.sh` sets up a systemd service for the app on an Ubuntu VM that may be shared with another service (own port, 127.0.0.1 only, never overwrites the Caddyfile or an existing unit; see the script's header); a `Dockerfile` is also provided.

## Testing

```sh
pip install -r requirements-dev.txt
python -m pytest tests -q -rs     # -rs lists every skipped test and why
node --test ui/tests/*.test.mjs
DRISHTI_E2E=1 python -m pytest tests/test_first_minute_browser.py   # opt-in: Chrome and Playwright
python tests/benchmark.py        # seeded-error sample benchmark, see docs/BENCHMARK.md
```

The suite runs against an isolated temporary store with the offline AI double and includes the sample-run regression.
On a clean machine about 20 tests **skip** and say so: the browser checks need `DRISHTI_E2E=1`, Playwright and Chrome;
the tests that read the source pages need `DRISHTI_DATASET_DIR` (the NHAI documents, not in this repository) and
`pymupdf`. `docs/REVIEWER_GUIDE.md` names each skipped proof with the command that runs it.

## Documentation

| For | Read |
|---|---|
| Judges | [docs/REVIEWER_GUIDE.md](docs/REVIEWER_GUIDE.md), [docs/EVALUATOR_GUIDE.md](docs/EVALUATOR_GUIDE.md) |
| All documents | [docs/README.md](docs/README.md) |
| Section Officers, per approval level | [docs/USER_GUIDE.md](docs/USER_GUIDE.md) |
| Responsible use, privacy, bias, misuse | [docs/ETHICS.md](docs/ETHICS.md) |
| Questions people ask | [docs/FAQ.md](docs/FAQ.md) |
| How it works | [docs/TECHNICAL.md](docs/TECHNICAL.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| HTTP routes | [docs/API.md](docs/API.md) |
| Running and cost | [docs/OPERATIONS.md](docs/OPERATIONS.md) |
| Security | [docs/SECURITY.md](docs/SECURITY.md) |
| Measured accuracy | [docs/BENCHMARK.md](docs/BENCHMARK.md) |
| History | [CHANGELOG.md](CHANGELOG.md) |

## Project structure

```
server/            Flask application
  api/             HTTP blueprints (runs, verify, support, reports, approval, history, system, demo, ...)
  ingest/ cv/      PDF / Office / DXF / KML readers, page visuals, OCR
  intel/           outline, parameters, citations, chainages
  verify/          checks and cross-document validation
  llm/             Gemini client, quota budget, circuit breaker, cache
  report/          page renderer, XLSX / DOCX exports
  approval.py workflow.py officers.py history.py retention.py alignment.py registry.py insights.py
  demo/            fictional sample project, its generator and ground truth
  showcase/        pre-computed saved analyses of the sample
ui/
  src/app/         shell, router, API client, i18n, motion, primitives
  src/pages/       Home, Review, Library, Report, Approvals, Standards, History
  src/features/    review, approval, library, report, geo (map, 3D), drawings, charts, structures, quality
  build.sh         esbuild bundling to ui/dist
tests/             pytest suite, benchmark and seeded-defect corpus
docs/              guides, API, architecture, operations, security, ethics, benchmark
deploy/            VM setup script
```

## Licence

All rights reserved, evaluation use permitted (see [LICENSE](LICENSE)). Copyright DPR Drishti Team. NHAI and the
hackathon evaluators may run and read the code to evaluate it; no other rights are granted. Third-party components keep
their own licences (for example Leaflet, in `ui/src/vendor/leaflet/LICENSE.txt`). `pymupdf` (AGPL-3.0) is used only by the
development tests that read the source pages (`requirements-dev.txt`) and is not part of the running server.

Sample documents: the NH-753B Sagbara-Netrang documents were provided by the National Highways Authority of India (NHAI)
for the hackathon. They are not in this repository.
