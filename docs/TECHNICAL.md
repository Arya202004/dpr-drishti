# DPR Drishti - technical documentation

Companion documents: [ARCHITECTURE.md](ARCHITECTURE.md) (module map), [API.md](API.md) (HTTP routes),
[OPERATIONS.md](OPERATIONS.md) (deployment, limits, cost), [SECURITY.md](SECURITY.md), [BENCHMARK.md](BENCHMARK.md)
(seeded-corpus measurement), [ETHICS.md](ETHICS.md).

## 1. Overview

DPR Drishti is an assistive review tool for Detailed Project Reports of highway projects. One Flask process serves the
JSON API and the prebuilt React UI (`ui/dist`). Analyses run as background jobs that the UI polls; results are JSON
files under `store/` (no database). The optional language model (Gemini) is an enhancer: every check, severity and
evidence link is produced without it.

Flow: upload -> ingest -> intel (facts, outline, citations, chainages) -> verify (rules, arithmetic, chainage,
consistency) -> cross-validate against supporting documents -> officer decisions -> four-level approval -> report and
exports.

| Layer | Package | Role |
|---|---|---|
| ingest | `server/ingest`, `server/cv` | Read PDF, DOCX, XLSX, DXF (PPTX only as a supporting document), KML / KMZ / CSV into one page-and-table model; page visuals; optional OCR |
| intel | `server/intel` | Outline, design-parameter facts, code citations, chainages, structures |
| verify | `server/verify` | Checks, severity calibration, evidence linking, cross-document validation |
| llm | `server/llm` | Gemini client, quota, circuit breaker, cache, grounding guards |
| report | `server/report`, `server/alignment.py`, `server/registry.py`, `server/insights.py` | Page images, exports, map payload, structures register, quality panel |
| api | `server/api/*` | HTTP blueprints, jobs, auth, rate limits |
| ui | `ui/src` | React single-page app, built with esbuild |

## 2. Ingest and intel

- **PDF.** Text, words, tables and hidden text with pdfplumber. A PDF of more than 12 pages is split across a process
  pool when more than one worker is configured (`DRISHTI_WORKERS`); very large drawing sheets use a pypdfium2 fast path.
  Drawing sheets are recognised from title-block words (at least five of: drawing, title, scale, checked, designed,
  approved, rev, client, project, date) and their drawing number, revision, scale and date are read.
  Computer-vision features are sampled beyond `CV_MAX_PAGES`; scanned pages use Tesseract only if the binary is
  installed and `OCR_ENABLED=1`.
- **Office, DXF, geo.** Workbooks become one "page" per sheet (hidden sheets flagged); ASCII DXF text is read; KML / KMZ
  / CSV give chainage markers and design lines.
- **Cache.** Ingest results are cached on disk by content hash, so re-reading the same file is free.
- **Chainage.** `km+mmm` is the canonical form (`12+350` = 12,350 m); `server/intel/chainage.py` parses variants.
- **Facts.** A lexicon maps phrases to design parameters (design speed, widths, design life, CBR, cost, length ...) with
  the quote and page; units are normalised.

## 3. Verification

Each check appends findings through `server/verify/common.py::add`, which stamps a check id, category, severity,
confidence, evidence, the requirement relied on and the status "For officer review".

| Family | Check ids (examples) | What is tested |
|---|---|---|
| Arithmetic | `arith.column_total`, `estimate.line_amount`, `arith.serial_gap`, `estimate.duplicate_line`, `estimate.unit_mismatch` | A total equals the sum of its lines; amount = quantity x rate; serial numbers; units |
| Chainage | `chainage.extent_conflict`, `chainage.length_mismatch`, `chainage.gap_overlap`, `chainage.reversed`, `geometry.curve_length` | Project extent, stated length against chainage difference, reaches that overlap or leave a gap, curve length L = pi R delta / 180 |
| Consistency | `consistency.structure_count`, `text.numword`, `text.duplicate`, parameter conflicts | A single-valued parameter stated with two values; counts; number-word mismatches; duplicated passages |
| Compliance and citations | `code.*`, `rule.*`, `param.*` | Missing, mixed or superseded editions; differences from the reference baseline and from officer packs |
| Structure | `structure.missing_chapter`, `structure.thin_chapter` | Chapters and sections missing from or much shorter than the reference outline (grouped, ranked low) |
| Integrity | `visual.hidden_text`, `visual.unreadable`, `xlsx.hidden`, `xlsx.hardcoded`, `missing.blank_cells` | Hidden text, unreadable pages, spreadsheet hygiene, blank cells |
| Cross-document | `schedule.missing`, `schedule.extra`, `cross.boq_total`, `cross.extent`, `cross.dimensions`, `drawing.sheet_gap`, `drawing.not_in_schedule`, `drawing.schedule_not_drawn`, `geo.*` | The technical schedule is the anchor: structures (same type, within a chainage tolerance) must appear in the DPR, BOQ and drawings and the reverse; BOQ totals against the DPR cost; drawing sheet coverage; alignment length against the DPR |

**Severity.** Chosen by the check from what is at stake (a wrong cost total changes the sanctioned basis; a missing
edition does not). Checks that compare with the *reference project* rather than with a clause are capped at Advisory
or Minor so the tool never presents "differs from the reference DPR" as non-compliance (`SEV_CEIL_*` in
`server/verify/common.py`). Cost, length, extent and chainage-arithmetic conflicts are not capped.

**Confidence.** A per-check heuristic between 0 and 1: higher for recomputations in ruled tables, lower for values read
from prose or reconstructed from fragments. It is not calibrated against outcomes and the UI says so.

**Provenance.** After the checks, `server/verify/evidence.py` re-finds every quote on its cited page. A quote that is not
found marks the observation as unverified ("insufficient evidence" in the drawer).

**Verdict.** `server/approval.py::verdict` maps the count of Critical and Major observations in the DPR itself to *Not
valid as submitted*, *Valid with revisions required* or *Valid*, and computes a second "package" verdict including the
supporting documents. It is indicative; it changes no decision.

## 4. Language-model use

Gemini is called through `server/llm/gemini.py` wrapped by `server/llm/budget.py`: token-bucket rate limit
(`GEMINI_RPM`), daily cap (`GEMINI_DAILY_CALLS`, persisted in `store/usage.json`), exponential back-off on 429, a
circuit breaker and a content-hash response cache, so an identical prompt costs nothing twice and is served even when
the quota is exhausted. Calls per analysis are capped (`AI_CALLS_PER_RUN`). AI is used for observation wording, an
executive summary of counts and, when building a rule profile from an uploaded reference document, reading parameters
from pages the lexicon cannot parse. Untrusted text is fenced in prompts; generated text is kept only if every number in
it occurs in the evidence; severity, evidence and approval never come from the model. What is sent is listed in
[ETHICS.md](ETHICS.md#privacy-what-leaves-the-server) and returned by `GET /api/system/status`.

With no key, an exhausted quota or an open breaker the UI shows a calm banner and everything else keeps working. The
live Gemini path is exercised in the test suite only through an offline double (`DRISHTI_MOCK_LLM=1`); run
`python -m server.llm.selftest` with a real key to exercise the network path.

## 5. Visual features

- **Map.** `server/alignment.py` reads chainage markers (placemark names such as `12+350`) and long design lines from the
  KML or KMZ, interpolates a chainage onto the marker polyline (no interpolation across survey gaps larger than 500 m) and
  places each observation by the first chainage it mentions. The UI uses Leaflet vendored in `ui/src/vendor`. Satellite
  tiles come from a public tile service and need internet access.
- **3D.** three.js (lazy chunk) extrudes a road ribbon along the alignment; terrain is flat and road width is
  exaggerated; both are stated in the UI.
- **Drawings.** `/api/page` renders a page image; `/api/runs/<id>/drawing-pins` groups evidence by page with a normalised
  box; sheet metadata comes from `/api/runs/<id>/extraction`.
- **Structures register.** `server/registry.py` merges structure rows from every document by type and chainage; two rows of
  the same type within 250 m are one structure; chainages that differ by more than 5 m are flagged.
- **Quality panel.** Evidence rate, officer decisions, confidence mix and, for the sample run, the planted-defect score
  (section 8).

## 6. Approval workflow

Four stages in `server/approval.py` (PIU, Regional Office, DPR Cell and Technical Division, Apex Management) with per-level
queues and briefs in `server/workflow.py`. Rules are enforced on the server: only the current stage acts; roles other
than a stage's final role can only recommend (at stage 1 any role may forward); a hand-off needs a note; a return needs a
reason; Criticals must be decided before forwarding; final approval is refused while a confirmed Critical is open or the
verdict is "Not valid as submitted" unless approved with conditions and a written rationale. Every action is appended to a
hash-chained log (HMAC-SHA256 keyed from the server secret) whose head is also stored outside the run file. Tokens are
HMAC-signed bearer tokens valid 12 hours. Details and limits: [SECURITY.md](SECURITY.md).

## 7. Jobs, storage and limits

- **Jobs.** In-memory registry with a bounded pool (`MAX_JOBS`, default 2) and a visible queue position. Results persist;
  a restart loses only in-flight progress. A single worker process is required (`gunicorn -w 1 --threads 8`).
- **Storage.** `store/runs/<id>.json`, `store/uploads/<docid>/`, `store/ingest/` caches, `store/usage.json`,
  `store/activity.json`, `store/audit_anchor.json`. Writes are atomic (temp file and rename) under per-run locks.
- **Retention.** `KEEP_RUNS` recent runs, `STORE_MAX_MB` disk budget, orphaned uploads pruned; pinned saved analyses are
  never pruned. A watchdog reports free disk in `/api/system/status`.
- **Rate limits.** Per signed-in officer, else per IP, on expensive routes (limits in `/api/system/status`).

## 8. The sample project and its ground truth

`server/demo/` holds a fictional project, generated by `python -m server.demo.make_demo` (deterministic: fixed dates,
no randomness). All files draw their numbers from `server/demo/_model.py`, so they agree wherever they should and differ
only where a defect was planted.

| File | Content |
|---|---|
| `demo_dpr.pdf` | 16-page DPR for a 12 km four-laning (Km 10+000 to 22+000): executive summary, chapters 1 to 11, ruled tables for structures, curves, widening reaches and the cost abstract |
| `demo_schedule.xlsx` | Technical schedules: structures (14), widening reaches, horizontal curves, habitations and right of way |
| `demo_boq.xlsx` | Bill of quantities: one sheet per reach (A, B, C), structures, and the cost summary |
| `demo_drawings.pdf` | Three A3 sheets with title blocks: two plan-and-profile sheets and the GAD of the major bridge |
| `demo_alignment.kmz` | 241 chainage stations every 50 m, seven design lines, 14 structure markers; curves with transition spirals |
| `ground_truth.json` | 23 planted defects (id, documents, chainage, expected severity, how to recognise it) |

`POST /api/demo` ingests the DPR through the normal verification and then the schedule, BOQ, drawings and alignment as
supporting documents, and cross-validates. `server/demo/score.py::score_run` scores a run against `ground_truth.json`.
Eleven defects (`core`) are the original set behind the historical "11 of 11" figure; three more (`known_miss`) are
defects the tool is not expected to find yet and are kept so the benchmark stays honest. The ground truth was written by
the team that wrote the checks and therefore flatters recall; it is a regression guard, not an accuracy claim.

## 9. Saved analyses

`server/showcase/*.json` are pre-computed runs of the sample (`python -m server.showcase.build`). `showcase.install()`
loads them into the store at start-up (idempotent, keyed by a version number), flags them `pinned` and `showcase`, and
re-stages the sample files so page images and the map still work. With no `GEMINI_API_KEY` at build time they are
rules-only snapshots and are labelled so; the second snapshot contains a **simulated** officer workflow, labelled as
such. Rebuild after changing the sample files or the checks.

## 10. Known limitations

- The built-in baseline derives from one public reference document and a public IRC edition catalogue. It is not an
  official clause library; most compliance findings are "differs from the reference project".
- Multi-block tables can have totals attributed to the wrong block; spreadsheet reach sheets and drawing sheets can
  trigger "outside the declared extent" style false alarms; cost-unit normalisation can yield false "conflicting values".
- Heading detection depends on a parseable table of contents; rules extracted from prose are mostly informational.
- Drawing geometry is not interpreted; design quantities are not re-derived; text annotations on drawings are compared
  only for chainage and structure type (a span written on a drawing is not compared with the schedule yet).
- Accuracy has not been measured on real DPRs.
- Storage is JSON on one server; sign-in is a demonstration; any signed-in officer can open any run.

## 11. Testing

`python -m pytest tests -q` runs the API, workflow, limits, registry, alignment, consistency and corpus tests against an
isolated temporary store with the offline AI double. `python tests/benchmark.py` runs the seeded-error benchmark.
`python -m server.demo.make_demo` regenerates the sample files.
