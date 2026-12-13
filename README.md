<p align="center"><img src="docs/assets/logo-lockup.svg" alt="DPR Drishti" width="260"></p>

# DPR Drishti

**Detailed Project Report review for National Highways. Every observation opens onto the page, the quoted text and the
figure it rests on. The officer decides.**

- [Open the NH-753B review](#run-it-in-three-commands): the live site at `/evaluate` (one click, no sign-in)
- [Plain-text guide](#try-it-in-sixty-seconds): `/guide` on the live site, readable without JavaScript
- Source code: <https://github.com/Arya202004/dpr-drishti>
- Demo video: the address is not set yet and is shown nowhere until it is (`server/data/public_links.json`)
- [Reviewer guide](docs/REVIEWER_GUIDE.md): each judging criterion mapped to a screen, a document, code and a test
- [Documentation index](docs/README.md); [concept note](docs/CONCEPT_NOTE.md); [evaluator guide](docs/EVALUATOR_GUIDE.md)

<!-- counts:start -->
NH-753B sample review (NH-753B Sagbara-Netrang - Draft DPR R1): **87 observations** - 3 Critical, 22 Major, 42 Minor, 20 Advisory - from 15 documents.
215 structures compared; 345 quotes confirmed on their page; 37 checks with no observation; 24 not checked.
<!-- counts:end -->

## In sixty seconds

*Drishti* means vision. A reviewing officer gets a ranked list of observations on a DPR: contradictions between documents
(two land totals, a culvert at two chainages, a pavement layer thinner than the contract allows), arithmetic and chainage
errors, structures that disagree between documents, and deviations from a reference standard. Each observation shows its
source (document and page, or sheet and cells, or slide), the quoted text boxed on the page, the grade with the reason for it,
and a suggested action.

- **What is novel:** cross-document reconciliation (including two chainage systems after a realignment), a structure register of
  all documents' claims, click-to-source on every finding, grades that show their basis and their size against project
  materiality, and role desks with a signed record grounded in NHAI circulars.
- **What it is not:** an approver. No path approves a DPR automatically. Accepting, dismissing, re-grading and forwarding are
  officer actions across four levels (Level 1 PIU scrutiny, Level 2 RO vetting, Level 3 HQ technical scrutiny, Level 4 Appraisal
  desk); sanction is recorded as an external outcome.
- **Where the 87 observations come from.** The NH-753B sample review is an analyst-verified analysis, imported from
  `data/nh753b/FINAL_ANALYSIS.json` (`python -m server.showcase.import_analysis`). It is **not** output of the verification
  engine run live: every quote and cell was re-checked by hand against the documents, and the server shows the analysis without
  recomputing it. The rule engine in `server/verify` runs on documents that someone uploads; it has been tested on constructed
  samples, not on the NH-753B documents, and no AI is called for the sample. Details and the verification method:
  [docs/ACCURACY_AND_LIMITATIONS.md](docs/ACCURACY_AND_LIMITATIONS.md).
- **Honest limits:** self-made benchmark; provisional grades on draft rules; 25 of 38 catalogued standards held but not read;
  demonstration sign-in; draft Hindi on the entry screen and Help only; the NHAI source PDFs are not in this repository.

## Run it in three commands

Python 3.10 or newer (tested on 3.10.22 and 3.12.10; the Dockerfile and `render.yaml` use 3.11). The built interface (`ui/dist`) is
included, so Node is not needed. Nothing needs an AI key.

```sh
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                   # install source on every Python; pinned sets: requirements-py310.lock (3.10, 3.11), requirements.lock (3.12 only)
python -m server.app                              # 127.0.0.1:8080 only; HOST=0.0.0.0 to share it
```

Then open `http://127.0.0.1:8080/evaluate`. On Windows you can double-click `START_DPR_DRISHTI.bat`; on Linux and macOS
`./run.sh` does the same. Optional: the Tesseract binary (OCR of scanned pages).

## Try it in sixty seconds

1. Open `/evaluate`. You are signed in as the evaluator on your own copy of the NH-753B Sagbara-Netrang review, on its Overview.
   The Critical observations are listed first, each with its source pages.
2. Press a source button (for example "DPR p. 27"). The page opens with the quoted text boxed.
3. Use the evaluator bar at the top to view the same review as each of the four levels, or follow the guided route through all
   four; the screen keeps its place.
4. `/evaluate/observations/F-02` opens one finding; `/evaluate/corridor?ch=119700` opens the corridor at a chainage;
   `/evaluate/register` lists the structures.
5. [docs/EVALUATOR_GUIDE.md](docs/EVALUATOR_GUIDE.md) is the three-minute path;
   [docs/FAQ_FOR_REVIEWERS.md](docs/FAQ_FOR_REVIEWERS.md) answers twenty likely questions with a proof pointer each.

The NHAI source PDFs are not in this repository. Without them every observation, quote and count still appears; the page image
is replaced by a plain notice. Point `DRISHTI_DATASET_DIR` at the folder to see the pages, then run `python -m server.prepare`
once ([docs/OPERATIONS.md](docs/OPERATIONS.md)).

## The system end to end

```mermaid
flowchart LR
    S[Submission<br/>received] --> L1[Level 1<br/>PIU scrutiny]
    L1 --> L2[Level 2<br/>RO vetting]
    L2 --> L3[Level 3<br/>HQ technical scrutiny<br/>DPR Cell]
    L3 --> L4[Level 4<br/>Appraisal desk]
    L4 --> X[Sanction<br/>external outcome]
    R[(Review record<br/>signed, append only)] -.- L1 & L2 & L3 & L4
```

Each level has its own desk, its own duties and its own limits, grounded in NHAI circulars; the file and its record move
between them. The roles, the reason codes and the permission matrix are in `server/roles.py`; the desks are in `server/desks/`.

## What it does

| Step | What happens | Where |
|---|---|---|
| Read | PDF, DOCX, XLSX, PPTX (supporting), DXF, KML, KMZ and CSV become pages, tables, chainages, structure rows and code citations | `server/ingest`, `server/intel` |
| Check | Deterministic rules: arithmetic, chainage, consistency, citations, integrity | `server/verify` |
| Reconcile | Schedule, DPR, estimate and drawings compared structure by structure and figure by figure | `server/verify/cross.py`, `schedule_match.py` |
| Source | Every quote re-found on its page; unsourced facts are not shown as facts | `server/verify/evidence.py`, `server/sourceref.py` |
| Grade | Consequence, size against materiality (1 percent of civil cost), caps; every grade provisional | `server/grading.py`, `server/severity.py` |
| Decide | Four levels, reasons required, a signed record of every action | `server/reviews.py`, `server/trail.py`, `server/roles.py` |
| Show | Overview, Observations, Documents, Corridor (map and 3D), Register, History, Decision, Standards | `ui/src` |
| Export | `observations.xlsx`, `register.xlsx`, `corridor.kmz`, printable note, record and summary | `server/exports.py`, `server/printing.py` |

How a finding is made and graded: [docs/VALIDATION_LOGIC.md](docs/VALIDATION_LOGIC.md). The optional language model (Gemini) is
used only for uploaded files, only with a key, only for wording and summaries; excerpts of text go to it, page images only if
`AI_SEND_IMAGES=1` ([docs/ETHICS.md](docs/ETHICS.md#privacy-what-leaves-the-server)).

## Architecture

```mermaid
flowchart LR
    subgraph Browser
      UI[React UI<br/>ui/dist]
    end
    subgraph Server["Flask server (one process, threads)"]
      MW[middleware<br/>identity, role, policy] --> API[api/*]
      API --> RV[reviews + trail<br/>read model, signed record]
      API --> JOBS[jobs] --> ENG[ingest, intel, verify]
      LLM[llm, optional] -.-> ENG
    end
    UI <--> MW
    STORE[(store/<br/>runs, caches)] <--> Server
    DATA[(data/nh753b<br/>analysis)] --> RV
    LLM -.-> G[(Gemini API)]
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API.md](docs/API.md).

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | unset | Enables AI wording and summaries for uploads. Read from the environment only. |
| `GEMINI_DAILY_CALLS` | 200 | Daily call cap; afterwards rules-only review continues. |
| `GEMINI_RPM` | 10 | Requests per minute (token bucket). |
| `AI_CALLS_PER_RUN` | 12 | Calls one analysis may spend. |
| `AI_SEND_IMAGES` | 0 | `1` lets drawing page images go to Gemini. |
| `AI_CALLS_PER_TOKEN_DAY` | 25 | Daily AI calls per visitor. |
| `MAX_JOBS` | 2 | Concurrent analyses; others wait with a visible queue position. |
| `MAX_UPLOAD_MB` | 200 | Largest request body. Also `MAX_FILE_MB` (100), `MAX_PDF_PAGES` (1500), `ZIP_MAX_RATIO` (100), `ZIP_MAX_UNPACKED_MB` (1024), `UPLOAD_MB_PER_TOKEN_DAY` (600). |
| `MAX_PAGES_PER_RUN` | 3000 | Refuses larger DPR sets. |
| `STORE_MAX_MB` | 4096 | Disk budget; oldest unpinned runs and orphaned uploads are pruned beyond it. |
| `KEEP_RUNS` | 40 | Recent runs kept (pinned sample reviews always). |
| `PAGE_CACHE_MB`, `RUN_CACHE_MB` | 400, 64 | Page-image cache on disk; parsed-review cache in memory. |
| `DRISHTI_DATASET_DIR` | found if present | Folder with the NHAI documents (not in this repository). |
| `DRISHTI_STORE` | `./store` | Data directory. |
| `DRISHTI_SECRET` | generated | Signs tokens and the audit chains; generated and kept in the store if unset. |
| `DRISHTI_ALLOW_HEADER_AUTH` | unset | `1` accepts `X-Officer` headers (tests and local development only). |
| `DRISHTI_MOCK_LLM` | unset | `1` swaps Gemini for an offline test double. |
| `PORT`, `HOST` | 8080, `127.0.0.1` | Address for `python -m server.app`; `HOST=0.0.0.0` serves other computers. |
| `SAMPLE_COPIES_PER_VISITOR` | 6 | Sample copies one visitor may hold; also `SAMPLE_COPIES_KEPT` (600), `SAMPLE_TTL_HOURS` (168, idle for a week), `SAMPLE_MAX_MB` (2000), `SAMPLE_NEW_PER_IP_HOUR` (6 new copies per address per hour). |

The full list is in [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Deployment

Designed for one small VM (AWS t3.medium, one gunicorn worker with threads, no database or queue service):

```sh
gunicorn -c deploy/gunicorn.conf.py -w 1 --threads 8 -t 300 --keep-alive 75 --graceful-timeout 30 -b 0.0.0.0:8080 server.app:app
```

See [docs/OPERATIONS.md](docs/OPERATIONS.md) for the service setup, limits, cost guard, a monthly cost estimate and backups;
`deploy/oracle-setup.sh` sets up a systemd service on an Ubuntu VM that may be shared with another service (own port, 127.0.0.1 only,
never overwrites the Caddyfile or an existing unit; read its header), and a `Dockerfile` is provided. Page speed budgets
and measurements: [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Testing

```sh
pip install -r requirements-dev.txt
python -m pytest tests -rs                                          # -rs lists every skipped test and why
node --test ui/tests/*.test.mjs
python tests/fetch_axe.py && DRISHTI_E2E=1 python -m pytest tests/test_first_minute_browser.py   # opt-in: Chrome, Playwright and axe-core
python tests/corpus/score.py                                        # synthetic-corpus benchmark, see docs/BENCHMARK.md
```

The suite runs against an isolated temporary store with the offline AI double. On a clean machine the browser tests (they need
`DRISHTI_E2E=1`, Playwright and Chrome) and the tests that read the source pages (they need `DRISHTI_DATASET_DIR` and `pymupdf`)
skip and say so. [docs/REVIEWER_GUIDE.md](docs/REVIEWER_GUIDE.md) names each skipped proof and the command that runs it. The tests
`tests/test_front_door.py` and `tests/test_gate2_docs.py` check the counts, links and paths named in the documents.

## Documentation

| For | Read |
|---|---|
| Judges | [docs/CONCEPT_NOTE.md](docs/CONCEPT_NOTE.md), [docs/EVALUATOR_GUIDE.md](docs/EVALUATOR_GUIDE.md), [docs/REVIEWER_GUIDE.md](docs/REVIEWER_GUIDE.md), [docs/FAQ_FOR_REVIEWERS.md](docs/FAQ_FOR_REVIEWERS.md) |
| How it works and how far to trust it | [docs/VALIDATION_LOGIC.md](docs/VALIDATION_LOGIC.md), [docs/ACCURACY_AND_LIMITATIONS.md](docs/ACCURACY_AND_LIMITATIONS.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| What comes next | [docs/FUTURE_WORK.md](docs/FUTURE_WORK.md) |
| All documents | [docs/README.md](docs/README.md) |
| Officers, per approval level | [docs/USER_GUIDE.md](docs/USER_GUIDE.md) |
| Responsible use, privacy, security | [docs/ETHICS.md](docs/ETHICS.md), [docs/SECURITY.md](docs/SECURITY.md) |
| HTTP routes, running and cost | [docs/API.md](docs/API.md), [docs/OPERATIONS.md](docs/OPERATIONS.md), [docs/PERFORMANCE.md](docs/PERFORMANCE.md) |
| History | [CHANGELOG.md](CHANGELOG.md) |

## Project structure

```
server/            Flask application
  api/             HTTP blueprints (v2 routes under /api/v2; upload and run routes kept)
  reviews.py trail.py roles.py lens.py severity.py grading.py sourceref.py   review model, record, roles, grades
  desks/           one module per desk family, registered by role
  corridor/        corridor and register data: chainage geometry, document readers
  ingest/ cv/ intel/ verify/ llm/        the upload engine and the optional language model
  showcase/        the shipped NH-753B review, its importer and the public summary
  middleware.py auth.py access.py ratelimit.py audit.py     request policy, identity, scope, access log
  public.py shell.py boot.py staticfiles.py                 public pages, UI shell, static files
  data/            role and standards catalogues, IRC edition catalogue
ui/src/            React: app/ (router, api, keymap), pages/, features/ (review, desk, corridor, register, ...)
ui/dist            the built interface (committed; rebuild with ui/build.sh)
data/nh753b/       FINAL_ANALYSIS.json and its labels and alignment
tests/             pytest suite, synthetic corpus, opt-in browser tests; ui/tests for the node tests
docs/              the documents listed above
deploy/            Caddyfile, systemd unit, setup script
```

## Licence

All rights reserved, evaluation use permitted (see [LICENSE](LICENSE)). Copyright DPR Drishti Team. NHAI and the
hackathon evaluators may run and read the code to evaluate it; no other rights are granted. Third-party components keep
their own licences (for example Leaflet, in `ui/src/vendor/leaflet/LICENSE.txt`). `pymupdf` (AGPL-3.0) is used only by the
development tests that read the source pages (`requirements-dev.txt`) and is not part of the running server.

Sample documents: the NH-753B Sagbara-Netrang documents were provided by the National Highways Authority of India (NHAI)
for the hackathon. They are not in this repository.
