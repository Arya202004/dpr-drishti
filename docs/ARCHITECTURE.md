# DPR Drishti - backend architecture

DPR Drishti helps a government engineer review a Detailed Project Report (DPR) for a highway project. The backend
turns uploaded documents into **evidence-linked observations**; the officer decides. It never approves anything by
itself, every claim cites document / page / value / quote, and "insufficient evidence" is a legitimate outcome.

## Pipeline

```mermaid
flowchart LR
    U[Upload<br/>DPR, schedules, drawings,<br/>BOQ, alignment KMZ] --> I[Ingest<br/>server/ingest]
    I --> N[Intel<br/>server/intel]
    N --> V[Verify<br/>server/verify]
    V --> X[Cross-validate<br/>verify/cross.py]
    X --> A[Approval<br/>approval.py + workflow.py]
    A --> R[Report<br/>server/report]
    L[(Gemini<br/>optional)] -. wording only .-> V
    L -. executive summary .-> R
    B[(Built-in IRC / MoRTH<br/>baseline + officer packs)] --> V
```

| Stage | Package | Input | Output |
|---|---|---|---|
| Ingest | `server/ingest`, `server/cv` | PDF, DOCX, XLSX, PPTX, KML/KMZ, DXF, CSV | `doc`: pages with lines, tables, captions, flags (hidden text, scanned, drawing sheet); cached by content hash |
| Intel | `server/intel` | `doc` | outline (TOC/chapters), facts (design speed, widths, costs ...), IRC/MoRTH citations, formulae, chainages |
| Verify | `server/verify` (checks_*) | analysed DPR + compliance profile | findings with severity, confidence, evidence (docid, page, bbox, quote, value) and the requirement relied on |
| Cross-validate | `server/verify/cross.py` | run + supporting documents | cross-document and per-document findings; parameter matrix; schedule-anchored structure checks |
| Approval | `server/approval.py`, `server/workflow.py` | run + officer actions | 4-level state machine, hash-chained log, per-level briefs |
| Report | `server/report`, `server/alignment.py`, `server/registry.py`, `server/insights.py` | run | JSON report, XLSX/DOCX, KMZ, structures register, quality panel, drawing pins, chainage timeline |

### Design rules

1. **Rules first, AI optional.** Every check is deterministic (recomputation, comparison, regex over extracted text).
   Gemini only rewords an observation (`ai_observation`) or writes an executive summary, and its text is **discarded**
   unless every number in it occurs in the evidence (`llm/gemini.py::grounded`). Without a key, with the quota spent or
   with the circuit breaker open, nothing breaks: the UI just reports "AI paused".
2. **Evidence or nothing.** A finding without evidence cannot be created through `verify.common.add` callers' normal path;
   `verify/evidence.py::verify_quotes` re-checks that each quote is on the cited page and tags the finding
   `evidence-unverified` otherwise. Severity is capped (`SEV_CEIL_*`) for checks that compare against a reference project or are
   heuristic, so the tool does not over-claim.
3. **Officer in the loop.** Decisions (`accept` / `dismiss`) and approvals are explicit API calls by an identified
   officer; the log is tamper-evident.
4. **Honest limits.** The baseline rests on one public reference document and the public IRC edition catalogue; the
   11-defect benchmark is on a self-made sample and is not a statistical claim.

## Layout

```
server/
  app.py            create_app() factory; `app` for gunicorn (server.app:app)
  api/              Flask blueprints (no URL prefix; paths are the contract with the UI)
    state.py        run storage, per-run locks, uploads, officer identity, shared helpers
    system / profiles / officers / verify / demo / runs / support / reports / library
    approval / history / insights / alignment / structures
  config.py         environment-driven settings (DRISHTI_*, GEMINI_API_KEY, limits)
  jobs.py           in-memory job registry with MAX_JOBS worker slots and a visible queue
  ingest/ intel/ verify/ llm/ report/ cv/   the analysis pipeline
  approval.py workflow.py officers.py       approval state machine, level briefs, directory + notifications
  alignment.py registry.py insights.py history.py   read-only derived views
  retention.py showcase/                    disk policy; pinned sample analyses
  demo/  data/                              bundled sample files; IRC edition catalogue and baseline profile
```

## Data stores (all under `store/`, i.e. `DRISHTI_STORE`)

| Path | Content | Lifecycle |
|---|---|---|
| `uploads/<content-hash>/<file>` | uploaded originals | removed when no kept run references them (after 6 h grace) |
| `ingest/<id>.json.gz` | cached page/line/table model | same |
| `cache/an_*.json.gz`, `cache/dwgocr_*.json`, `cache/llm_cache.json` | analysis, OCR and Gemini-response caches (content-hash keys) | LLM cache capped at 30 MB |
| `profiles/*.json` | compliance profiles (built-in `baseline`) | permanent |
| `library/*.json` | officer standards packs | until deleted |
| `runs/<run-id>.json` | one complete analysis: findings, evidence, support list, cross-validation, approval log | newest `KEEP_RUNS` + every `pinned` run |
| `activity.json` | presence, per-run visits, notifications | notifications capped at 300 |
| `usage.json` | Gemini calls today (persistent quota counter) | rolls over at the quota-day boundary |

A run is a single JSON document, so a saved analysis can be reopened with one `GET` and no recomputation.

## Job model

`POST /api/verify`, `/api/demo`, `/api/runs/<id>/support`, `/cross-validate`, `/reverify` and `/drawing-ocr` queue a
background job (`jobs.start`) and return `{job}`. The job runs on a daemon thread once a slot is free
(`MAX_JOBS`, default 2; the rest wait in FIFO order and expose `queue_pos`). The function receives `prog(stage, pct, msg)`;
the browser polls `GET /api/jobs/<id>`. Jobs are in memory only: results are persisted by the job itself (the run file),
so a restart loses only in-flight progress. Finished job records are dropped after one hour.

## Locking and consistency

- **One process.** Run `gunicorn -w 1 --threads 8`: job records, run locks and the quota counter are process-local.
- **Per-run lock** (`api/state.run_lock`, an `RLock` per run id) serialises every read-modify-write of a run
  (decisions, uploads, cross-validation, approval actions) so quick successive requests cannot overwrite each other.
- **Atomic writes** (`config.write_atomic`: temp file + `os.replace`) mean readers never see half a file.
- `activity.json` is guarded by its own lock; the usage counter and response cache by theirs.

## Approval and audit

`approval.act` appends an entry `{at, stage, role, actor, action, comment, snapshot, officer, conditions?, prev, hash}`
where `hash = sha256(prev + canonical_json(entry))[:16]`. `verify_log` recomputes the chain; editing or removing any
entry is detected (`log_integrity.ok == false`). `workflow.audit_timeline` merges these entries with officer
decisions (`decided_at`) into the read-only timeline each level sees. Level briefs (`workflow.brief`) are pure functions
of the stored run so no level repeats another's work: L1 triages, L2 reviews what L1 escalated or flagged, L3 reads a
one-page brief, L4 concludes (`approve`, `approve_with_conditions`, `reject`).

## Limits-aware operation

`llm/budget.py` guards Gemini (daily cap, token bucket, exponential back-off on 429, circuit breaker with auto-recovery,
content-hash response cache). `retention.py` keeps the disk bounded. `/api/system/status` reports both. See
[OPERATIONS.md](OPERATIONS.md) for settings and cost.

## Saved and showcase analyses

`server/showcase/*.json` are pre-computed runs built from the bundled sample (`python -m server.showcase.build`). On start
`showcase.install()` copies them into `runs/` (idempotent, versioned), re-stages the sample files so page images and the map
work, and flags them `pinned` + `showcase`: never pruned. Each states whether AI contributed (`ai.used`); snapshots built
without a key are rules-only and say so. Opening a saved analysis never triggers a new run.

## Extending

Add a check as a function `check_x(ctx: Ctx) -> None` that calls `verify.common.add(...)`, then list it in the module's `ALL`
(or in `engine.verify`). Add a route as a function in the matching blueprint; keep existing paths and JSON keys stable and
document it in `docs/API.md`.
