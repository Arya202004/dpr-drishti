# DPR Drishti - HTTP API reference

All routes are served by one Flask process (`server.app:app`, built by `create_app()`). Every route lives in a blueprint
under `server/api/`; the module named in each heading is the source of truth. Bodies and responses are JSON unless
noted. IDs: run ids are lower-case hex (6-16 chars); finding ids look like `OBS-001` (DPR) or `XV-001`
(cross-validation); officer (role) ids look like `piu-pd` (see `GET /api/v2/roles`).

**Conventions**

- **Authentication**: `POST /api/login` returns a signed bearer `token` (12 h). Send `Authorization: Bearer <token>`.
  Every `POST`/`PATCH`/`DELETE` needs a valid token (401 otherwise) except `login`, `logout`, `page`, `heartbeat`, `visit`
  and `notifications/read`. **Run data needs a token too**: every `/api/runs/<id>...` call returns 401 without one.
  `X-Officer` headers are honoured only when the server runs with `DRISHTI_ALLOW_HEADER_AUTH=1` (tests / local development).
  See `docs/SECURITY.md`.
- **Access to runs**: saved sample analyses (`showcase`/pinned) are readable by any signed-in caller and **read only**:
  every change returns `403 {code:"read_only"}` ("Make my copy" via `POST /api/runs/<id>/clone`). Other runs are readable
  and changeable by their owner (token `vid`, else role id) and, once forwarded, by officers at or above the current
  approval stage; anyone else gets `404`. `GET /api/history` and `GET /api/runs` list the samples plus the caller's own runs.
- **Errors** are always JSON `{"error": "<plain sentence>", "code": "<machine code>"}` and never a stack trace:
  400 (`bad_request`, `bad_file`, `note_required`, `final_blocked`, `rationale_required`, `undecided_critical`, ...),
  401 (`auth_required`, `token_expired`, `token_invalid`), 403 `forbidden`, 404 `not_found`, 413 `too_large`,
  409 `clone_limit`, 429 `rate_limited` (+ `Retry-After` header and `retry_after`) or `ai_allowance` / `ai_reserve` (AI allowance used), 500 `server_error`.
  An unknown run id is always 404. Unknown `/api/*` paths return 404 JSON (not the HTML shell).
- **Rate limits** (keyed by token subject + client IP, per minute; the IP is the last `X-Forwarded-For` entry, trusted only from the local proxy): login 20, analysis starts (verify/demo/support/reverify/
  cross-validate/drawing-ocr) 12, AI routes 10, page images 240, exports 40, decisions 120, seed-sample 6, clone 6. The active values
  are in `GET /api/system/status` -> `limits.rate`.
- Long work is a **job**: the POST returns `{"job": "<id>"}`; poll `GET /api/jobs/<id>` until `done`.
- Severities: `Critical`, `Major`, `Minor`, `Advisory`. Decisions: `accept`, `dismiss`, or `""` (undecided).
- Nothing here approves a DPR automatically; every decision is an officer action.

## 1. System (`api/system.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/health` | `{ok, ai, api}`. `ai` true when a key or the offline double is configured. |
| POST | `/api/llm/ping` | (token) One tiny Gemini call. `{ok, model}`; 400 `{ok:false, error}` when no key or the call fails. |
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

Additions (1.2): `ai.visitor {state: ok|allowance_used|reserve|off, allowance, used, remaining}` (the caller's own daily AI
allowance, `AI_CALLS_PER_TOKEN_DAY`), `ai.reserve_calls`, `limits.allowed_types {dpr[], schedules[], support[]}` (the
extensions the server accepts; the UI file pickers read these) and `limits.ai_calls_per_token_day`.

Additions (security release): `ai` also carries `remaining`, `calls_per_run` (12), `send_images` (false),
`analyses_left_estimate` and `mode_note`; `limits` carries `ai_calls_per_run`, `ai_explain_top_n`, `rate{...}`; new blocks
`auth: {header_auth, token_ttl_hours}` and `privacy: {send_images, sent_to_gemini[], not_sent[], note}` (the exact data
sent to Gemini; page images only when `AI_SEND_IMAGES=1`).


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
| POST | `/api/demo` | (token) One-click sample (fictional DPR + technical schedule + BOQ + drawing set + alignment KMZ; 23 planted defects, see `server/demo/ground_truth.json`). Returns `{job}`; 404 if demo files absent. Returns the caller's own editable copy of the saved sample (`sample_copy:true`, idempotent per owner) without re-analysing; send `{"new": true}` to force a fresh analysis. |
| GET | `/api/jobs/<jid>` | `{id, kind, stage, pct, msg, log[{stage,t}], result, error, done, queue_pos}`. `result.run_id` when a verify/ingest/cross job finishes. `queue_pos` > 0 means the job waits for a free slot (`MAX_JOBS`). 404 unknown. |
| POST | `/api/runs/<rid>/reverify` | Re-run the DPR verification in place (keeps support, approval, owner, pins). Returns `{job}`. |

## 4. Runs and observations (`api/runs.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/runs` | 30 most recent: `[{id, created, profile, docs[], stats, verdict, state, pinned, showcase, ai_used}]`. |
| POST | `/api/runs/<rid>/clone` | (token, rate limited 6/min) Owned, unpinned deep copy: findings and supporting documents kept, new id, approval state and decisions cleared, titled "Copy of ...". `{run_id, copy_of}`; 409 `clone_limit` after 8 copies; works on read-only samples and on your own runs. |
| GET | `/api/runs/<rid>` | Full run (server-side file paths are never included): `{id, created, profile_id, profile_name, docs[], support[], findings[], stats, heat, cross, cross_stale, approval, llm, ai_state_at_run, owner, disclaimer, verdict}`. |
| DELETE | `/api/runs/<rid>` | Deletes a saved analysis and the uploads / ingest caches no other run or profile uses. 403 for pinned showcase runs, 404 if unknown. Returns `{ok, files_removed}`. |
| PATCH | `/api/runs/<rid>/findings/<fid>` | Body `{decision?, note?, escalate?}`. `decision` sets accept/dismiss/undecided and stamps `decided_by`, `decided_name`, `decided_at`. `escalate:true` flags the item for the next level without deciding it. Returns `{ok}`. |
| POST | `/api/runs/<rid>/findings/bulk` | `{ids[], decision, note?}`; 400 on a bad decision. Returns `{ok, updated}`. |
| POST | `/api/runs/<rid>/findings/<fid>/explain` | On-demand AI wording (`ai_observation`, `ai_action`) for Critical, Major and the top-N (`AI_EXPLAIN_TOP_N`, default 6) other observations only (`ai_not_eligible` otherwise). Existing wording is returned without a call (`ai_cached: true`). Kept only when its numbers appear in the evidence and it contains no verdict language. Counted against `AI_CALLS_PER_RUN` (`ai_cap`). 400 `{error, code}` when AI is off (`ai_off`), over quota or rejected. Returns the finding. Token required. |
| POST | `/api/runs/<rid>/explain-top` | Words every eligible observation in as few calls as possible (up to 12 per call). `{explained, calls, cached, skipped, remaining_run_calls}`. Token required. |
| POST | `/api/page` | `{docid, page (1-based), width?=900 (clamped 300-1800), boxes?[{box:[x0,y0,x1,y1] (PDF points), role}]}` -> `image/png` of the page with evidence boxes. 404 unknown document. |

A finding: `{id, check, category, severity, title, description, action, confidence (0-1), status, scope
("dpr"|"cross"|"supporting"), tags[], grounded, requirement{text, source, status}, severity_reason,
evidence[{role, doc, docid, doc_category?, page, plabel, quote, value, table, chapter?, loc{box, page_w, page_h}|null,
verified}], decision?, note?, decided_by?, decided_name?, decided_at?, escalated?, ai_observation?, ai_action?}`.

## 5. Supporting documents and cross-validation (`api/support.py`)

| Method | Path | Notes |
|---|---|---|
| POST | `/api/runs/<rid>/support` | multipart `category` (schedules, drawings, boq, alignment, reports, other), `files` (extensions as `limits.allowed_types.support`: PDF, DOCX, XLSX, XLSM, PPTX, KML, KMZ, DXF, CSV). Returns `{job}`; result `{run_id, added[], category}`. 400 for unsupported type / no file. Marks cross-validation stale. |
| DELETE | `/api/runs/<rid>/support/<docid>` | `{ok}`. |
| POST | `/api/runs/<rid>/cross-validate` | Compare supporting documents with the schedules and DPR. `{job}`; notifies all officers. |
| POST | `/api/runs/<rid>/drawing-ocr` | Opt-in, capped OCR (+ optional Gemini vision). Header `X-CV-Engine`; body `{limit?=8, all?}`. `{job}`. |

## 6. Reports and exports (`api/reports.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/runs/<rid>/report` | Consolidated report `{verdict, verification, types, cross, classes, final, log_integrity, limitations, ai_summary, ...}`. `ai_summary` is null unless Gemini answered within `REPORT_AI_TIMEOUT` (8 s) and passed the number check. |
| GET | `/api/runs/<rid>/extraction` | Extracted data per document (parameters, tables, codes, structures, chainages) with page refs. |
| GET | `/api/runs/<rid>/extraction.xlsx` | Same as workbook. |
| GET | `/api/runs/<rid>/export.<fmt>` | `fmt` = `json`, `csv` (observations, UTF-8 with BOM, formula-safe), `xlsx`, `docx`, `report`, `summary`. `?scope=cross` limits to cross-validation findings. 404 for other formats. |

## 7. Visual data (`api/alignment.py`, `api/structures.py`, `api/insights.py`)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/runs/<rid>/alignment` | `{available:false, reason?}` or `{available:true, source, range[m,m], range_label, bounds, alignment[[lat,lon,ch_m]], lines, pins[{id, sev, title, category, scope, ch, ch_m, lat, lon, status}], unmapped, total}`. 400 bad id, 404 unknown. |
| GET | `/api/runs/<rid>/observations.kmz` | KMZ for Google Earth; 404 `{error}` when no alignment file is attached. |
| GET | `/api/runs/<rid>/structures` | `{documents, structures[{type, chainage, ch_m, status ("Consistent"|"Chainage differs"|"Not in all documents"), note, sources[], lat, lon}], summary{total, consistent, differs, partial}, by_type}`. |
| GET | `/api/runs/<rid>/quality` | `{total, with_evidence, evidence_rate, decisions{accept,dismiss,pending}, officer_precision, confidence{high,medium,low}, benchmark}`. `benchmark {rows[{id, defect, found, by, severity, expected_severity, known_miss}], found, total (core 11), extended_found, extended_total (all 23), severity_ok, known_misses[]}` only for the bundled sample (scored against `server/demo/ground_truth.json`); otherwise null. This is a self-made sample, not a statistical claim. |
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
| GET | `/api/runs/<rid>/approval` | `{approval{current, state, stages[], log[], conditions?}, summary (incl. `second_look[]`), stages}`. |
| POST | `/api/runs/<rid>/approval` | `{stage, action: approve|recommend|return|reject, comment?, conditions?[]}`; 401 not signed in; 400 `{error, code, blockers[]}` on rule violation. Returns `{approval, summary, stages, outcome, message}` where `outcome` is `forwarded|returned|approved|approved_with_conditions|rejected|recommended` and `message` is the accurate sentence to show. |
| POST | `/api/approval/seed-sample` | Token required, idempotent per officer. Clones the saved sample analysis into the caller's own queue at the caller's level (earlier levels simulated, labelled `Sample seed`). `{run_id, level, created, message}`. |
| GET | `/api/approval/queue?level=1..4` | Runs waiting at that level (default: signed-in officer's level): `{level, title, items[{run_id, title, created, owner, verdict, total, decided, pct, critical_open, major_open, handoff, returned{reason,by,at}|null, pinned, showcase}]}`, oldest first. |
| GET | `/api/runs/<rid>/approval/brief?level=N&since=<epoch>` | Purpose-built payload (below). `since` defaults to the officer's previous visit. |
| GET | `/api/runs/<rid>/approval/timeline` | `{events[{ts, at, type: created|approval|decision, stage, role, actor, action, text, hash}], log_integrity}`. `log_integrity` = `{ok, status: verified|legacy-unsigned|mixed, entries, legacy_unsigned, mode}` or `{ok:false, status:"tampered", broken_at, reason}`. Logs written before the keyed chain existed are `legacy-unsigned`, not tampered. |
| POST | `/api/runs/<rid>/approval/forward` | `{note}` (required): hand over to the next level (an `approve` at the current stage). |
| POST | `/api/runs/<rid>/approval/return` | `{reason}` (required): send back to the previous level (level 1: back to the submitter). |
| POST | `/api/runs/<rid>/approval/conclude` | Level 4 only. `{decision: approve|approve_with_conditions|reject, comment?, conditions?[]}`; conditions required for `approve_with_conditions`; reject needs a comment. Plain `approve` is refused (`final_blocked`) while a confirmed Critical is open or the verdict is "Not valid as submitted"; `approve_with_conditions` then also needs a written rationale (`comment`, >= 15 chars, `rationale_required`) that is logged as `override` in the hash-chained entry. The level-4 brief carries `final_gate{blocked, reasons[], needs_rationale}`. |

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
| POST | `/api/login` | `{id, name, visitor?}` (`visitor`: 16-64 hex chars the browser keeps so evaluators sharing a role do not share runs; minted when absent) -> `{...officer, officer{...}, token, expires_at, expires_in}`; 400 `bad_login` for unknown role / empty name. Demo sign-in (role + name, no password); the token is HMAC-signed and expires in 12 h. |
| GET | `/api/me` | `{officer, expires_at}`; 401 when the token is missing, expired or invalid. |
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


## v2 review API (`server/api/reviews.py`)

The v2 screens use `/api/v2`. One review model serves the analyst-verified NH-753B sample and engine-checked
uploads; officer state (decisions, grades, remarks, movements, certificates) is derived from the append-only review
record and is never written onto an observation. Every mutating route checks the permission matrix
(`server/roles.py`) and appends one signed event per change. Shapes and screen contracts: `ui/src/README_V2.md`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v2/roles` | levels, roles (NHAI titles), permission matrix, reason codes, certificates, event names, grade definitions |
| GET | `/api/v2/me` | caller, role, level, evaluator state, own sample id |
| POST | `/api/v2/act-as` | evaluator only: `{role}` -> new token acting as that role |
| GET | `/api/v2/reviews?view=inbox\|sent\|closed\|all` | inbox table, counts per view, filter tiles |
| GET | `/api/v2/reviews/<rid>` | header, position, counts, permissions, record check, facts, documents, observations, `extent_m`, `lens` (the caller's role lens, `server/lens.py`: `id` (focus from the role catalogue), `role`, `mode`, `scope`, `filter`, `first`, `tab`, `level`, `next_level`, `countersign_ids`, `insights`). Each observation carries `chainage` = `{design_m, to_m, label, ref, basis}` when a cited quote states its one design location, else null, and each evidence ref an `evidence_label`. Weak ETag (record-check clock excluded), `Vary: Accept-Encoding, Authorization` |
| GET | `/api/v2/reviews/<rid>/observations[/<oid>]` | list; one observation with its history |
| POST | `/api/v2/reviews/<rid>/observations` | raise an observation `OF-n` (document, page, quote required) |
| POST | `/api/v2/reviews/<rid>/observations/<oid>/decision` | `{action: accept\|dismiss\|refer\|clear, reason_code, reason_text}`; dismiss needs DIS code + text |
| POST | `/api/v2/reviews/<rid>/observations/<oid>/proposal` | PIU Technical Officer: `{decision?, grade?, reason_text?}` |
| POST | `/api/v2/reviews/<rid>/observations/<oid>/grade` | `{grade, reason_code (RGR), reason_text, dimension?}`; lowering Critical/Major is provisional |
| POST | `/api/v2/reviews/<rid>/observations/<oid>/countersign` | a later level confirms a provisional down-grade |
| POST | `/api/v2/reviews/<rid>/observations/<oid>/remarks`, `/api/v2/reviews/<rid>/remarks` | `{text}` |
| POST | `/api/v2/reviews/<rid>/bulk` | `{ids, action: accept\|refer\|dismiss, reason_code?, reason_text?}` (accept: Minor/Advisory only) |
| GET | `/api/v2/reviews/<rid>/decision?action=` | Decision page: checklist rows, `can_act`, summary by grade and decision, draft note |
| PUT | `/api/v2/reviews/<rid>/draft-note` | `{text}` |
| POST | `/api/v2/reviews/<rid>/movements` | `{action: forward\|put_up\|return_to_level\|return_for_compliance\|recommend\|record_outcome\|reserved_decision, note, reason_code, reason_text, value, conditions, minutes_ref, outcome, authority, reference, date}`; 400 `blocked` with `blockers` |
| POST | `/api/v2/reviews/<rid>/pull-back` | recall an unopened hand-off (sender only) |
| POST | `/api/v2/reviews/<rid>/certificates` | `{kind, date, details, remark}` |
| POST | `/api/v2/reviews/<rid>/compliance` | Project Director records the consultant's revised documents |
| POST | `/api/v2/reviews/<rid>/exports` | `{artefact, format}` records an export |
| GET | `/api/v2/reviews/<rid>/history` | events with filters `observation, role, person, event, level, since, until, decisions_only, mine, order` + `record_check` |
| GET | `/api/v2/reviews/<rid>/corridor` | corridor and register payload (`server/corridor`): axis, bands, sections, stretches, sheets, structures, counts, signs, refs and `lens` = corridor projection `{id, role, label_id, note_id, tracks, diff_only, structures, observations}`. Weak ETag, `Vary: Accept-Encoding, Authorization`, bodies cached per review version and lens |
| GET | `/api/v2/reviews/<rid>/refs/<ref_id>` | one SourceRef |
| GET | `/api/v2/reviews/<rid>/pages/<doc_id>/<n>?w=&hl=` | page image (PNG) of a review document; signed in only (401 `auth_required`); `w` snapped up to 600 / 900 / 1200 / 1800; `hl` = comma list of ref ids to box (first solid). Strong ETag (`304` on repeat), `Cache-Control: private, max-age=3600`, server-side LRU of renders (`server/pagecache.py`); uncached renders rate limited per client (429 `rate_limited`); 404 for a document outside the review |
| POST | `/api/v2/sample`, `/api/v2/sample/reset` | evaluator: own copy of the sample; reset archives it (logged) and makes a new one |
| POST | `/api/page` | `{docid, page, width, boxes}` -> PNG; also serves sample documents from `DRISHTI_DATASET_DIR` |
| POST | `/api/page/view` | sample documents: `{docid, sheet, range}` cells, `{docid, slide}` slide text, `{docid, chainage}` KMZ points |

JSON responses of `/api/v2` carry an ETag (`If-None-Match` -> `304`, `Cache-Control: private, no-cache`) and are gzip-compressed when the client sends `Accept-Encoding: gzip`.

Legacy changes: `DELETE /api/runs/<id>` now **archives** (owner only, before any forward; logged). Dismissal on
`PATCH /api/runs/<id>/findings/<fid>` and `/findings/bulk` needs `reason_code` (DIS-01..06) and a note for every grade.
Decisions and approval actions are refused (403 / 400 `wrong_role`) for roles the matrix does not allow.
