# DPR Drishti

**Evidence-linked review of Detailed Project Reports for highway projects. The officer decides.**

*Drishti* means vision. DPR Drishti reads a Detailed Project Report together with its technical schedules, drawings, BOQ
and alignment file, and gives the reviewing engineer a ranked list of observations: deviations from IRC / MoRTH
requirements, arithmetic and chainage errors, and inconsistencies between documents. Every observation points to the
document, page, table, value and clause it rests on. The tool assists; accepting, dismissing and approving remain human
decisions recorded in a tamper-evident log.

Built for the NHAI Innovation Hackathon 8.0. English and Hindi interface.

## Features

- **Verification**: structure, design parameters, code citations, arithmetic, chainage maths, internal consistency,
  document integrity. Severity (Critical / Major / Minor / Advisory) with a stated reason and a confidence value.
  "Insufficient evidence" is a valid outcome.
- **Evidence drawer**: page image with the cited value highlighted, quote check, requirement relied on, suggested action;
  keyboard shortcuts (A accept, D dismiss, J / K next / previous).
- **Supporting documents and cross-validation**: schedules, drawings, BOQ, alignment and other reports are compared with the
  DPR (parameter matrix, extents, structure registers, cost totals).
- **Visualisations**: alignment map (satellite / street, chainage labels, severity pins, go-to-chainage), 3D corridor
  (orbit, fly-along, drive-through), drawing viewer with evidence pins, structures register, review-quality panel,
  severity donut, category bars, chainage heat-strip, approval funnel. KMZ export for Google Earth.
- **Four-level approval**: a different, purpose-built view per level (Scrutiny desk, Technical review, Decision brief,
  Sanction console), return-with-reason, approve with conditions, hash-chained audit timeline.
- **Saved analyses**: every run is kept; "Recent analyses" under each upload section reopens a result without re-analysis.
  Two pre-computed showcase analyses ship with the repository.
- **Exports**: XLSX, DOCX, JSON, CSV, print view.
- **Limits-aware**: works fully without an AI key; quota, rate limit, circuit breaker, job queue and retention are built in.
- **Accessible**: keyboard operable, visible focus, reduced-motion support, light and dark themes, responsive down to 375 px.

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

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/TECHNICAL.md](docs/TECHNICAL.md), [docs/API.md](docs/API.md).

## Quick start

Requirements: Python 3.11 or newer. Optional: the Tesseract binary (OCR of scanned pages). Node is needed only to rebuild
the UI; `ui/dist` is included.

**Windows**

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set GEMINI_API_KEY=            & rem optional
python -m server.app
```

or double-click `START_DPR_DRISHTI.bat`. Open <http://localhost:8080>.

**Linux / macOS**

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY=...      # optional
./run.sh                       # or: gunicorn -w 1 --threads 8 -t 300 -b 0.0.0.0:8080 server.app:app
```

Click **Try a sample DPR** on the home page for a guided run. Demonstration sign-in: pick a level, a role and a name
(no password).

Rebuilding the UI: `NODE_PATH=<dir with react, react-dom, react-icons, esbuild, three> ESBUILD=<esbuild binary> sh ui/build.sh`.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | unset | Enables AI wording and summaries. Read from the environment only; never stored or sent to the browser. |
| `GEMINI_DAILY_CALLS` | 200 | Daily call cap; afterwards the AI state is `exhausted` and rules-only review continues. |
| `GEMINI_RPM` | 10 | Requests per minute (token bucket). |
| `GEMINI_CALL_BUDGET` | 60 | Calls per analysis job. |
| `MAX_JOBS` | 2 | Concurrent analyses; others wait with a visible queue position. |
| `MAX_UPLOAD_MB` | 3072 | Largest accepted request body. |
| `MAX_PAGES_PER_RUN` | 3000 | Refuses larger DPR sets (split into volumes). |
| `STORE_MAX_MB` | 4096 | Disk budget; oldest unpinned runs and orphaned uploads are pruned beyond it. |
| `KEEP_RUNS` | 40 | Recent runs kept (pinned showcase runs always kept). |
| `CV_MAX_PAGES` | 400 | Computer-vision features are sampled beyond this many pages. |
| `OCR_ENABLED` | 1 | Tesseract fallback for scanned pages. |
| `DRISHTI_STORE` | `./store` | Data directory. |
| `DRISHTI_WORKERS` | cpu - 1 | PDF page workers. |
| `DRISHTI_MOCK_LLM` | unset | `1` swaps Gemini for an offline test double. |
| `PORT` | 8080 | Port for `python -m server.app`. |

## Deployment

Designed for one small VM (AWS t3.medium, single gunicorn worker, no database or queue service). See
[docs/OPERATIONS.md](docs/OPERATIONS.md) for the service setup, limits, cost guard, a monthly cost estimate and backups.
`deploy/oracle-setup.sh` installs a systemd service on any Ubuntu VM; a `Dockerfile` is also provided.

## Testing

```sh
pip install -r requirements-dev.txt
python -m pytest tests -q
python tests/benchmark.py        # seeded-error sample benchmark, see docs/BENCHMARK.md
```

The suite runs against an isolated temporary store with the offline AI double and includes the sample-run regression
(all 11 planted defects found).

## Ethics and limits

- The tool never approves anything. Observations are advisory and every one is marked for officer review.
- Every claim cites its evidence; unsupported claims are not shown, and "insufficient evidence" is a legitimate result.
- Confidence is the tool's own estimate and is shown so that the officer can weigh it.
- Documents stay on the server; nothing is shared. The AI model, when enabled, receives only the text needed for a given
  explanation, and its output is discarded if it contains a figure that is not in the evidence.
- The IRC / MoRTH baseline comes from one public reference document and a public edition catalogue, not an official clause
  library.
- The benchmark is a small self-made sample, not a statistical claim about accuracy on real DPRs
  ([docs/BENCHMARK.md](docs/BENCHMARK.md)). Drawing geometry is not interpreted.
- Sign-in is a demonstration; production use needs single sign-on.

## Project structure

```
server/            Flask application
  api/             HTTP blueprints (runs, verify, support, reports, approval, history, system, ...)
  ingest/ cv/      PDF / Office / DXF / KML readers, page visuals, OCR
  intel/           outline, parameters, citations, chainages
  verify/          checks and cross-document validation
  llm/             Gemini client, quota budget, circuit breaker, cache
  report/          page renderer, XLSX / DOCX exports
  approval.py workflow.py officers.py history.py retention.py alignment.py registry.py insights.py
  showcase/ demo/  pre-computed analyses and the bundled sample DPR
ui/
  src/app/         shell, router, API client, i18n, motion, primitives
  src/pages/       Home, Review, Library, Report, Approvals, Standards, History
  src/features/    review, approval, library, report, geo (map, 3D), drawings, charts, structures, quality
  build.sh         esbuild bundling to ui/dist
tests/             pytest suite and benchmark
docs/              API, architecture, operations, technical notes, benchmark
deploy/            VM setup script
```

## Licence

To be decided by the project owners. Third-party components keep their own licences (for example Leaflet, in
`ui/src/vendor/leaflet/LICENSE.txt`).
