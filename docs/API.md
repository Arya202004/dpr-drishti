# DPR Drishti - HTTP API reference

All routes are served by one Flask process (`server.app:app`, built by `create_app()`). Every route lives in a blueprint
under `server/api/`; the module named in each heading is the source of truth. Bodies and responses are JSON unless
noted. IDs: run ids are lower-case hex (6-16 chars); finding ids look like `OBS-001` (DPR) or `XV-001`
(cross-validation); officer ids look like `piu-manager`.

**Conventions**

- Officer identity: send `X-Officer: <officer id>` and `X-Officer-Name: <URL-encoded name>` (set by `/api/login`
  flow in the UI). Routes that need it return `401` when missing; read routes work without it.
- Errors: `{"error": "<message>"}` with 400 (bad input / rule violation), 401 (not signed in), 404 (unknown id or
  path). An unknown run id is always 404, never 500. Unknown `/api/*` paths return 404 JSON (not the HTML shell).
- Long work is a **job**: the POST returns `{"job": "<id>"}`; poll `GET /api/jobs/<id>` until `done`.
- Severities: `Critical`, `Major`, `Minor`, `Advisory`. Decisions: `accept`, `dismiss`, or `""` (undecided).
- Nothing here approves a DPR automatically; every decision is an officer action.

## 1. System (`api/system.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/health` | `{ok, ai, api}`. `ai` true when a key or the offline double is configured. |
| POST | `/api/llm/ping` | One tiny Gemini call. `{ok, model}`; 400 `{ok:false, error}` when no key or the call fails. |
| GET | `/api/system/status` | See below. |
| GET | `/api/cv/status` | List of drawing-OCR engines `[{id, available, note, ...}]`. |

`GET /api/system/status` response:

```json
{
  "ai": {"state": "ok|degraded|exhausted", "enabled": true, "used_today": 12, "cap": 200, "rpm": 10,
         "resets_at": "2026-12-13T00:00:00-08:00", "circuit_open": false, "last_error": ""},
  "store": {"runs": 5, "pinned": 2, "mb": 12.4, "max_mb": 4096},
  "jobs": {"running": 1, "queued": 0, "max": 2},
  "limits": {"max_upload_mb": 3072, "max_jobs": 2, "keep_runs": 40, "store_max_mb": 4096,
             "max_pages_per_run": 3000, "gemini_rpm": 10},
  "watchdog": {"disk_free_mb": 79409, "ok": true, "memory_mb": 96}
}
```

`ai.state`: `ok` normal; `degraded` no key, circuit breaker open or recent failures; `exhausted` daily cap reached or the
API reported the daily quota gone. In every state the rule-based review keeps working and saved analyses stay readable.

## 2. Profiles (`api/profiles.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/profiles` | `[ {id, name, ...counts} ]` (built-in IRC / MoRTH baseline has id `baseline`). |
| GET | `/api/profiles/<pid>` | Full profile. |
| PATCH | `/api/profiles/<pid>` | Body (all optional): `rules {rule_id: status}`, `param_class {key: class}`, `severity_overrides {check: severity}`, `tables {caption: disabled}`. Returns `{ok}`. |

## 3. Verify and jobs (`api/verify.py`, `api/demo.py`)

| Method | Path | Notes |
|---|---|---|
| POST | `/api/verify` | multipart: `files` (1+ DPR PDF/DOCX), optional `schedules` (XLSX/PDF/DOCX/CSV), `profile`. Returns `{job}`. 400 if no file or a schedule has another type. |
| POST | `/api/demo` | One-click sample (fictional DPR + schedule + alignment KMZ; 11 planted defects). Returns `{job}`; 404 if demo files absent. |
| GET | `/api/jobs/<jid>` | `{id, kind, stage, pct, msg, log[{stage,t}], result, error, done, queue_pos}`. `result.run_id` when a verify/ingest/cross job finishes. `queue_pos` > 0 means the job waits for a free slot (`MAX_JOBS`). 404 unknown. |
| POST | `/api/runs/<rid>/reverify` | Re-run the DPR verification in place (keeps support, approval, owner, pins). Returns `{job}`. |

## 4. Runs and observations (`api/runs.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/runs` | 30 most recent: `[{id, created, profile, docs[], stats, verdict, state, pinned, showcase, ai_used}]`. |
| GET | `/api/runs/<rid>` | Full run (server-side file paths are never included): `{id, created, profile_id, profile_name, docs[], support[], findings[], stats, heat, cross, cross_stale, approval, llm, ai_state_at_run, owner, disclaimer, verdict}`. |
| DELETE | `/api/runs/<rid>` | Deletes a saved analysis and the uploads / ingest caches no other run or profile uses. 403 for pinned showcase runs, 404 if unknown. Returns `{ok, files_removed}`. |
| PATCH | `/api/runs/<rid>/findings/<fid>` | Body `{decision?, note?, escalate?}`. `decision` sets accept/dismiss/undecided and stamps `decided_by`, `decided_name`, `decided_at`. `escalate:true` flags the item for the next level without deciding it. Returns `{ok}`. |
| POST | `/api/runs/<rid>/findings/bulk` | `{ids[], decision, note?}`; 400 on a bad decision. Returns `{ok, updated}`. |
| POST | `/api/runs/<rid>/findings/<fid>/explain` | Optional AI wording (`ai_observation`, `ai_action`); kept only when its numbers appear in the evidence. 400 `{error}` when AI is off, over quota or rejected by the evidence check. Returns the finding. |
| POST | `/api/page` | `{docid, page, width?=900, boxes?[{box:[x0,y0,x1,y1] (PDF points), role}]}` -> `image/png` of the page with evidence boxes. 404 unknown document. |

A finding: `{id, check, category, severity, title, description, action, confidence (0-1), status, scope
("dpr"|"cross"|"supporting"), tags[], grounded, requirement{text, source, status}, severity_reason,
evidence[{role, doc, docid, doc_category?, page, plabel, quote, value, table, chapter?, loc{box, page_w, page_h}|null,
verified}], decision?, note?, decided_by?, decided_name?, decided_at?, escalated?, ai_observation?, ai_action?}`.

## 5. Supporting documents and cross-validation (`api/support.py`)

| Method | Path | Notes |
|---|---|---|
| POST | `/api/runs/<rid>/support` | multipart `category` (schedules, drawings, boq, alignment, reports, other), `files` (PDF, DOCX, XLSX, XLSM, PPTX, KML, KMZ, DXF, CSV). Returns `{job}`; result `{run_id, added[], category}`. 400 for unsupported type / no file. Marks cross-validation stale. |
| DELETE | `/api/runs/<rid>/support/<docid>` | `{ok}`. |
| POST | `/api/runs/<rid>/cross-validate` | Compare supporting documents with the schedules and DPR. `{job}`; notifies all officers. |
| POST | `/api/runs/<rid>/drawing-ocr` | Opt-in, capped OCR (+ optional Gemini vision). Header `X-CV-Engine`; body `{limit?=8, all?}`. `{job}`. |

## 6. Reports and exports (`api/reports.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/runs/<rid>/report` | Consolidated report `{verdict, verification, types, cross, classes, final, log_integrity, limitations, ai_summary, ...}`. `ai_summary` is null unless Gemini answered within `REPORT_AI_TIMEOUT` (8 s) and passed the number check. |
| GET | `/api/runs/<rid>/extraction` | Extracted data per document (parameters, tables, codes, structures, chainages) with page refs. |
| GET | `/api/runs/<rid>/extraction.xlsx` | Same as workbook. |
| GET | `/api/runs/<rid>/export.<fmt>` | `fmt` = `json`, `xlsx`, `docx`, `report`, `summary`. `?scope=cross` limits to cross-validation findings. 404 for other formats. |

## 7. Visual data (`api/alignment.py`, `api/structures.py`, `api/insights.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/runs/<rid>/alignment` | `{available:false, reason?}` or `{available:true, source, range[m,m], range_label, bounds, alignment[[lat,lon,ch_m]], lines, pins[{id, sev, title, category, scope, ch, ch_m, lat, lon, status}], unmapped, total}`. 400 bad id, 404 unknown. |
| GET | `/api/runs/<rid>/observations.kmz` | KMZ for Google Earth; 404 `{error}` when no alignment file is attached. |
| GET | `/api/runs/<rid>/structures` | `{documents, structures[{type, chainage, ch_m, status ("Consistent"|"Chainage differs"|"Not in all documents"), note, sources[], lat, lon}], summary{total, consistent, differs, partial}, by_type}`. |
| GET | `/api/runs/<rid>/quality` | `{total, with_evidence, evidence_rate, decisions{accept,dismiss,pending}, officer_precision, confidence{high,medium,low}, benchmark}`. `benchmark {rows[{defect, found, by}], found, total}` only for the bundled sample (11 planted defects); otherwise null. This is a self-made sample, not a statistical claim. |
| GET | `/api/runs/<rid>/drawing-pins` | Query `category`, `docid`. `{documents[{docid, name, category, kind, npages, pages[{page, label, pins[{finding_id, severity, title, role, bbox, quote, value}]}]}], totals{pins, with_bbox, findings}}`. `bbox` = `[x0,y0,x1,y1]` normalised 0-1 (top-left origin) or `null` when the evidence has no location (page-level association only). Only pages with at least one pin are listed. |
| GET | `/api/runs/<rid>/timeline` | Query `bin` (metres, 50-10000, default 500). `{bin_m, range[min,max]|null, bins[{start_m, end_m, label, counts{Critical,Major,Minor,Advisory}, total, ids[]}], located, unlocated, total}`. Observations are placed at the first chainage in their title/description/evidence; empty bins between first and last are included. |

## 8. Library of standards (`api/library.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/library` | All packs. |
| GET | `/api/library/template.xlsx` | Fill-in template. |
| POST | `/api/library` | multipart `file` (+`name`). XLSX/CSV = authoritative rows; PDF/DOCX = candidate rules (nothing enforced until approved). 400 `{error}` on parse failure. |
| PATCH | `/api/library/<pid>` | `{enabled?, rules? {rule_id: status}}`. |
| DELETE | `/api/library/<pid>` | `{ok}`. |

## 9. Approval workflow (`api/approval.py`)

Four levels: 1 PIU (Scrutiny desk), 2 Regional (Technical review), 3 HQ DPR Cell (Decision brief), 4 Apex (Sanction
console). Rules enforced by `server/approval.py`: only the current stage acts; the actor's role must belong to the stage;
approving needs every Critical decided; return/reject need a comment; only the stage's final role approves (level 1 any
role may forward); the log is hash-chained.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/approval/config` | The four stage definitions. |
| GET | `/api/runs/<rid>/approval` | `{approval{current, state, stages[], log[], conditions?}, summary, stages}`. |
| POST | `/api/runs/<rid>/approval` | `{stage, action: approve|recommend|return|reject, comment?, conditions?[]}`; 401 not signed in; 400 `{error}` on rule violation. Returns the same payload. |
| GET | `/api/approval/queue?level=1..4` | Runs waiting at that level (default: signed-in officer's level): `{level, title, items[{run_id, title, created, owner, verdict, total, decided, pct, critical_open, major_open, handoff, returned{reason,by,at}|null, pinned, showcase}]}`, oldest first. |
| GET | `/api/runs/<rid>/approval/brief?level=N&since=<epoch>` | Purpose-built payload (below). `since` defaults to the officer's previous visit. |
| GET | `/api/runs/<rid>/approval/timeline` | `{events[{ts, at, type: created|approval|decision, stage, role, actor, action, text, hash}], log_integrity{ok, entries|broken_at}}`. |
| POST | `/api/runs/<rid>/approval/forward` | `{note}` (required): hand over to the next level (an `approve` at the current stage). |
| POST | `/api/runs/<rid>/approval/return` | `{reason}` (required): send back to the previous level (level 1: back to the submitter). |
| POST | `/api/runs/<rid>/approval/conclude` | Level 4 only. `{decision: approve|approve_with_conditions|reject, comment?, conditions?[]}`; conditions required for `approve_with_conditions`; reject needs a comment. |

Brief payloads share `level, title, run_id, name, stage, current_level, state, verdict, meter{decided,total,pct,pending},
handoff, timeline, changes{since, events, decisions, approvals}, log_integrity` and add:

- **L1** `triage[]` (undecided findings, worst first), `bulk{pending_critical[], pending_minor_advisory[]}`,
  `forward{to_level, ready, requires, blocked_by}`.
- **L2** `review_items[]` (escalated, Critical/Major, dismissed Criticals; each with `why[]`), `l1_notes[]`,
  `l1_decisions{accepted, dismissed, pending, dismissed_critical[]}`, `cross_anomalies[]`, `structures` summary,
  `structure_mismatches[]`.
- **L3** `top_risks[]`, `facts[]` (project length/cost/speed with page), `unresolved[]`, `who_decided{}`,
  `charts{severity, category, heat_strip[]}`, `checklist[]`, `conclusion`.
- **L4** `key_figures[5]`, `risk_register[]`, `summary[]`, `conditions[]`, `actions[]`.

Hand-offs notify the officers of the next level (and the owner); other events notify all.

## 10. Officers, presence, notifications (`api/officers.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/officers` | `{officers[{id, role, stage_id, stage_idx, stage_name, office, final}], stages}`. |
| POST | `/api/login` | `{id, name}` -> role entry + name; 400 unknown role / empty name. Demo sign-in (no password). |
| POST | `/api/logout`, `/api/heartbeat`, `/api/visit` | Presence; `{ok}`. Heartbeat body `{run?, view?}`; visit body `{run, tab}`. |
| GET | `/api/notifications` | `{items[{id, ts, at, kind, run, text, to, by, unread}], unread}`. |
| POST | `/api/notifications/read` | `{ok}`. |
| GET | `/api/dashboard` | `{officers[], runs[], stages, now}` for the 12 most recent runs. |

## 11. History of saved analyses (`api/history.py`)

`GET /api/history?kind=dpr|schedules|support|drawings|boq|alignment|reports|other|all&limit=20` ->
`{kind, items[{id, kind, title, created, who, verdict, verdict_label, counts{Critical..Advisory}, total, state, ai_used,
ai_state_at_run ("ok"|"degraded"|"exhausted"|"off"), pinned, showcase, documents[]}]}`. Pinned showcase analyses come
first. 400 for an unknown kind. Opening an item is `GET /api/runs/<id>`: no re-analysis, no Gemini call.

`ai_used` is true only when Gemini contributed (live call, cached answer or AI explanation); the offline test double and
rules-only runs report false.

## 12. Static UI

Any other `GET` path serves the built single-page UI from `ui/dist` (falls back to `index.html`).
