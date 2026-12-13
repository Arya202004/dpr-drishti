# DPR Drishti - architecture

A reading guide to the code for an engineer or an AI reviewer. DPR Drishti helps an officer review a Detailed Project
Report (DPR). The backend turns submitted documents into **evidence-linked observations**; officers decide. It never approves
anything by itself, every fact cites document and page, and "insufficient evidence" is a legitimate outcome.

Other documents: [CONCEPT_NOTE.md](CONCEPT_NOTE.md) (why), [VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) (the rules),
[API.md](API.md) (routes), [OPERATIONS.md](OPERATIONS.md) (running it), [SECURITY.md](SECURITY.md),
[PERFORMANCE.md](PERFORMANCE.md). [TECHNICAL.md](TECHNICAL.md) describes the first-generation upload engine in more detail;
where the two differ, this document and the code win.

## 1. Design rules

1. **Rules first, a model optional.** Every check is deterministic (recomputation, comparison, pattern over extracted text).
   The optional model (Gemini) words an observation or summarises counts for **uploaded** files only. Its text is discarded
   unless every number in it occurs in the evidence (`server/llm/gemini.py`, `grounded`). With no key, an exhausted allowance or
   an open circuit breaker nothing else changes.
2. **Source or nothing.** A finding without evidence is not created through the normal path; `server/verify/evidence.py`
   re-finds each quote on its cited page and tags the finding unverified otherwise. In the sample, every one of the evidence
   items has a verified quote (`tests/test_evidence_values.py`).
3. **The officer decides.** Decisions, re-grades, movements and the external outcome are explicit calls by an identified role,
   checked against a permission matrix on the server and recorded in a tamper-evident record.
4. **Honest coverage.** What was not checked is data (`not_checked`), shown apart from defects.
5. **Bounded resources.** Every cache, queue and store has a configured ceiling (section 8).

## 2. Two paths into one read model

```mermaid
flowchart LR
    subgraph Sample["Sample review (NH-753B)"]
      FA[data/nh753b/FINAL_ANALYSIS.json<br/>analyst-verified] --> IMP[showcase/import_analysis.py]
      IMP --> SC[server/showcase/nh753b.json<br/>pinned, read only]
    end
    subgraph Upload["Upload"]
      U[submission<br/>submissions.py] --> ING[ingest, cv] --> INT[intel] --> VER[verify + cross] --> RUN[(store/runs/id.json)]
    end
    SC --> CP[owned copy per visitor<br/>clone.py]
    CP --> RUN
    RUN --> RV[reviews.py<br/>one v2 read model]
    RV --> API[api/reviews.py, api/desks.py<br/>/api/v2/*]
    API --> UI[React UI, ui/dist]
    TR[trail.py<br/>signed record] <--> RV
    LLM[llm/ optional] -. wording, uploads only .-> VER
```

The sample is imported once (`python -m server.showcase.import_analysis`), shipped as `server/showcase/nh753b.json` and
installed at start as a pinned, read-only review (`server/showcase/__init__.py`). Each evaluator or role sign-in receives an
**owned copy** (`server/clone.py`). An upload becomes a run file written by the engine. `server/reviews.py` adapts both to one
schema (`schema` is `v2` or `engine`), so a screen never asks which path produced a review.

## 3. The upload pipeline

| Stage | Package | Input | Output |
|---|---|---|---|
| Ingest | `server/ingest`, `server/cv` | PDF, DOCX, XLSX, PPTX (supporting), DXF, KML/KMZ, CSV | pages with lines, tables, captions and flags (hidden text, scanned, drawing sheet), cached by content hash |
| Intel | `server/intel` | the page model | outline, facts (design speed, widths, costs), IRC and MoRTH citations, chainages, structure rows |
| Verify | `server/verify` (`checks_*`) | analysed DPR and the compliance profile | findings with severity, confidence, evidence and the requirement relied on |
| Cross-validate | `server/verify/cross.py`, `schedule_match.py` | the run and its supporting documents | cross-document findings, parameter matrix, structure matches |
| Grade | `server/grading.py`, `server/severity.py` | project cost, findings | materiality, provisional grade basis; officer re-grade rules |
| Record and decide | `server/reviews.py`, `server/trail.py`, `server/roles.py`, `server/workflow.py` | officer actions | signed events, movements between levels |

## 4. Module map

```
server/
  app.py              create_app() factory; `app` for gunicorn (server.app:app)
  config.py           environment-driven settings; write_atomic
  middleware.py       one before_request layer; POLICY table; auth.py, ratelimit.py, access.py, roles.py behind it
  api/                Flask blueprints; v2 routes in reviews, desks, corridor, exports, submissions; v1 routes kept for uploads
  reviews.py          review read model, decisions, movements, inbox   trail.py  signed review record
  roles.py lens.py    role catalogue, permission matrix, role lens     desks/    one module per desk family
  severity.py grading.py            re-grade rules; materiality           sourceref.py  the SourceRef shape
  corridor/           corridor and register data: geo.py (chainage, placement), extract.py (document readers)
  ingest/ cv/ intel/ verify/        the upload engine                    llm/      optional Gemini layer
  showcase/           import_analysis.py, build_summary.py (all public counts), nh753b.json, evaluator_summary.json
  submissions.py printing.py exports.py     receipt and checks, A4 print, XLSX and KMZ
  standards.py catalog.py           standards page data from server/data/standards_catalog.json
  public.py shell.py boot.py staticfiles.py httpcache.py   public pages, UI shell, entry data, static files, ETags
  runcache.py pagecache.py prepare.py dataset.py pdfium_lock.py   parsed-review cache, page images, source documents
  jobs.py retention.py audit.py lastseen.py clone.py              jobs, disk policy, access log, sample copies
ui/src/               app/ (router, api client, i18n, keymap), pages/, features/ (review, desk, corridor, register,
                      submission, evaluator, export, info); ui/build.sh -> ui/dist (committed)
tests/                pytest suite, corpus benchmark, opt-in browser tests; ui/tests/ has the node tests
data/nh753b/          FINAL_ANALYSIS.json (the analysis), evidence_labels.json, alignment geojson
deploy/               Caddyfile, systemd unit, gunicorn.conf.py, setup script
```

## 5. Request path and permissions

Every `/api/*` request passes one layer (`server/middleware.py`) in a fixed order: request id, rate limit, identity (signed
bearer token, `auth.py`), role, route policy, permission matrix, data scope (`access.py`). The route policy table
`middleware.POLICY` is keyed by `(method, flask rule)`; a route absent from it is refused with `403 route_not_declared`.
`tests/test_middleware.py` fails when a route has no policy, when a policy has no route, when a route outside the sign-in
allow-list answers anonymously, and when a role gets a different answer than the matrix says. `finish()` adds `X-Request-Id`,
one JSON error shape, and appends every mutation and every 401 or 403 to the HMAC-chained access log
(`store/audit/access.jsonl`, `audit.py`). The kinds of policy are `public`, `signed_in`, `action`, `evaluator` and `admin`.

Public pages (`/guide`, `/llms.txt`, `/robots.txt`, `/sitemap.xml`, `/api/v2/evaluator/summary`) serve one precomputed
file, `server/showcase/evaluator_summary.json`, built by `server/showcase/build_summary.py` from the shipped review. They read no
review, session or store, and give the same bytes to every caller (`tests/test_front_door.py`). `/docs` renders the repository's
`docs/*.md` and nothing else.

## 6. The review record, levels and desks

- **Levels and roles.** `server/roles.py` holds the four levels (PIU scrutiny, RO vetting, HQ technical scrutiny, Appraisal desk),
  the role catalogue, the permission matrix and the reason codes. Sanction is outside Drishti and is recorded as an external
  outcome.
- **The record.** `server/trail.py` appends an event for every decision, grade change, remark, movement, certificate, export and
  archive: who, what, on which object, before and after, why, to whom, the circular it rests on (basis, VERIFIED or INFERRED)
  and the response window. Each event is signed with HMAC-SHA256 and chained to the previous one; the chain head is anchored
  outside the run file (`store/audit_anchor.json`). Events are never edited. The state of an observation is **derived** from its
  events, so history is never overwritten. Times are stored in UTC and shown in IST.
- **Desks.** `server/desks/` builds `GET /api/v2/me/desk`. A desk is data: `base.Desk` (question, roles, tiles, columns, insight
  functions) declared in one module per family and registered by role in `registry.py`; a test fails when a role has no desk.
  An insight is a function that returns an empty list when there is nothing to say and builds its sentence from counted
  records; a tile is a predicate that both counts and filters, so a tile's number always equals its table.
- **Lens.** `server/lens.py` adapts emphasis (which block leads, which filter is default, whether the role may decide, propose,
  remark or only read) from the catalogue entry, never from a role name in code (`tests/test_corridor.py`,
  `test_no_role_id_in_lens_code`).
- **Evaluator mode.** `server/desks/evaluator.py` defines the guided route through the four levels (route data, `GET
  /api/v2/evaluator/route`); each step opens that role's own copy of the review at that level.

## 7. Source panes, corridor and register

`server/sourceref.py` is the single shape for "where a fact comes from": document, label, page or sheet range or slide, quote,
verification flag and box. `label_for` is the only place the visible text "Document - page N" is composed. `server/dataset.py`
reads the NHAI documents from a folder outside the repository (`DRISHTI_DATASET_DIR`); without them every quote still appears as
text and the page image is replaced by a notice. `server/corridor/` computes, at import time, the axis, structure positions,
section bands and the existing-to-design chainage map, and serves them compactly (`GET /api/v2/reviews/<rid>/corridor`).

## 8. Stores, jobs and limits

All state is under `store/` (`DRISHTI_STORE`).

| Path | Content | Bound |
|---|---|---|
| `runs/<id>.json` | one complete review: observations, refs, record, workflow | `KEEP_RUNS` recent plus pinned; sample copies by count, age and size |
| `uploads/<hash>/`, `ingest/`, `cache/an_*` | originals and analysis caches by content hash | pruned with their runs; `STORE_MAX_MB` |
| `cache/pages`, `cache/xlsx` | prepared page images (WebP) and spreadsheet ranges, built by `python -m server.prepare` | `PAGE_CACHE_MB` |
| `audit/access.jsonl`, `audit_anchor.json` | access log; chain heads of the records | append only |
| `usage.json`, `activity.json` | model calls today; presence and notifications | rolled daily; capped |

Writes are atomic (temp file and `os.replace`) under a per-run lock. Parsed reviews are held in a bounded cache
(`server/runcache.py`: at most 8 reviews and `RUN_CACHE_MB`). Analyses and submissions run as in-memory **jobs**
(`server/jobs.py`; `MAX_JOBS`, others queue with a visible position); results are persisted by the job, so a restart loses only
in-flight progress. The process must be single (`gunicorn -w 1 --threads 8`) because jobs, locks and the usage counter are
process-local. The model is guarded by `server/llm/budget.py` (daily cap, token bucket, back-off, circuit breaker, response
cache) and `allowance.py` (per visitor and per IP, with a reserve). Settings are in [OPERATIONS.md](OPERATIONS.md).

## 9. Growth path

Each limit below is a deliberate choice for one small host, with the seam where it would change.

| Today | Limit | Next step | Seam |
|---|---|---|---|
| JSON files under `store/` | One host; whole-file reads | A relational store for reviews, record and access log; object storage for documents | `runcache.CACHE.load`, `api/state.py` load and save, `trail.py` append |
| In-memory jobs, one worker | Analyses compete with page requests; a restart drops running jobs | A job queue with separate worker processes | `server/jobs.py` start and progress |
| Rules and checks in code | Adding a clause rule is data, adding a check is code | Rule packs with owners, versions and review | `server/data/standards_catalog.json`, `library.py`, `profile.py` |
| Demonstration sign-in | Roles are attribution, not authentication | Single sign-on mapped to the role catalogue | `auth.py`, `roles.py` |
| Caddy and static files on the same VM | One region, one host | CDN for the hashed files | `staticfiles.py`, `deploy/Caddyfile` |

The ordered list with first steps is in [FUTURE_WORK.md](FUTURE_WORK.md).

## 10. Extending

Add a check as a function `check_x(ctx)` that calls `verify.common.add(...)`, then list it in the module's `ALL` (or in
`engine.verify`); give it a ceiling in `SEV_CEIL_EXACT` if it compares with a reference rather than a clause. Add a route as a
function in the matching blueprint **and** an entry in `middleware.POLICY`; document it in [API.md](API.md). Add a desk as a module
in `server/desks/` registered in `registry.py`. Add a standards rule by editing the catalogue and, for a new document, giving it an
availability class. After changing the shipped analysis run `python -m server.showcase.build_summary` so every count outside the
review screens follows the data.
