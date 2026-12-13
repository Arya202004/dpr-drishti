# Changelog

All notable changes to DPR Drishti. The version shown in the app footer is kept in step with this file
(`ui/src/app/version.js`). Dates are release dates.

## [2.0.0] - unreleased (branch v2)

Foundation of the redesign.

- Speed (docs/PERFORMANCE.md): cited page images are prepared once as right-sized WebP (`python -m server.prepare`) and served
  from a bounded disk cache with validators; the interface is built with content-hashed names, pre-compressed copies, preload
  links and a server-rendered entry screen; the Overview reads a slim bundle and the first click is one request
  (`POST /api/v2/enter`); the parsed-review cache has a memory cap (`RUN_CACHE_MB`); new visitors are cheaper to create;
  `deploy/Caddyfile` serves the built files directly. Opt-in perf budget test: `tests/test_perf_budget_browser.py`.

- Roles with NHAI titles and four review levels (Level 1 - PIU scrutiny, Level 2 - RO vetting, Level 3 - HQ
  technical scrutiny, Level 4 - Appraisal desk); a server-side permission matrix on every mutating route.
- Review record: append-only, signed events for every decision, grade change, remark, movement, certificate, export
  and archive; UTC stored, IST shown; filters per review and per observation.
- Officer re-grade with reason code and text; lowering a Critical or Major grade is provisional until a later level
  countersigns. Dismissal needs a coded reason for every grade. Return to the consultant for compliance.
- The analyst-verified NH-753B analysis is the pinned sample review; source pages are read from
  `DRISHTI_DATASET_DIR` and open with the quoted text boxed. Each evaluator gets an own copy and can reset it.
- Fixed: the pinned sample no longer reports an altered record after deployment on another server.
- First minute: the first screen states the result and offers one button, "Open the NH-753B review"; a role click opens
  that level's copy of the sample on its Overview; the Overview lists the Critical observations with their sources first;
  the evaluator bar is a compact stepper ("Guided route - step n of N") shown to evaluators only.
- Public pages: `/guide`, `/llms.txt`, `/robots.txt`, `/sitemap.xml`, `/docs`, `/api/v2/evaluator/summary` (one precomputed
  file, whitelisted fields) and `/evaluate[/<screen>]`; real 404 and 405 answers; per-screen titles and descriptions.
- Documentation: `docs/README.md` (index), `docs/REVIEWER_GUIDE.md`; counts in the README and the guide are generated from
  the analysed data and tested.
- Interface rebuilt on one light token file and Bootstrap-semantics components; the theme switch, the second
  colour scheme, gradients, glow and count-up figures are removed.

## [1.2.0] - 2026-12-13

Access, privacy and rate-limit hardening after the final review panel.

### Changed

- **Runs are private.** Every `/api/runs/<id>` route needs a token. Non-sample runs are readable and changeable only by
  their owner (a per-browser visitor id in the token, else the role id) and, once forwarded, by officers at or above the
  current approval stage. Others get 404. History, queue, notifications and dashboard list only what the caller may open.
- **Saved samples are read only for everyone** (`403 read_only`). New `POST /api/runs/<id>/clone` ("Make my copy": an
  owned, editable deep copy, rate limited, max 8 per visitor); the review, library, report and approvals screens show a
  *Saved analysis - read only* banner with a one-click copy. `POST /api/demo` and *Load the sample into my queue* now use
  the same copy mechanism.
- **Data-handling wording corrected everywhere** (tour, About, upload page, README, ETHICS, SECURITY, FAQ): text excerpts
  only, only while AI is on, page images only with `AI_SEND_IMAGES=1`, AI optional. PPTX is no longer advertised for the DPR.
- **Upload types come from the server** (`limits.allowed_types`); drop zones and pickers read them, show the server's
  friendly message, and check size, type and emptiness in the browser first (no console 400s).
- **Rate-limit keys** are token subject + client IP (last `X-Forwarded-For` entry, trusted only from the local proxy).
- **AI allowance**: `AI_CALLS_PER_TOKEN_DAY` (25) per visitor, per-IP cap and a team reserve (`AI_RESERVE_CALLS`), with
  clear messages in the UI and `429 ai_allowance` / `ai_reserve`.
- **Security headers**: CSP (self plus the two map tile hosts), nosniff, frame denial, referrer and permissions policies;
  the theme bootstrap moved to a script file so no inline script is needed. Downloads use an authenticated fetch.
- **Heartbeat** is in memory only and sent every 20 s from visible tabs; the usage walk runs in the background. Deploy
  docs now set `--keep-alive 75 --graceful-timeout 30` (likely cause of the sporadic 502s) and Caddy keepalive hints.
- Hindi interface: visible note that observation text stays English; Hindi notification labels.
- Map: cluster markers no longer stack on each other (a CSS position override), 24 px minimum targets verified; selected
  states survive forced-colors mode; phone layout rows no longer overlap group headers.

## [1.1.0] - 2026-12-13

A hardening and content release after four independent reviews (product, user experience, engineering, role-played
users).

### Added

- **Richer sample project.** `POST /api/demo` now analyses a 16-page DPR together with a technical schedule, a bill of
  quantities, a three-sheet drawing set (two plan-and-profile sheets and a bridge GAD, with title blocks) and a 12 km
  alignment with real curves, so the map shows Critical and Major pins, the drawing viewer has sheets and pins, and the
  structures register compares four documents. The files are generated by `python -m server.demo.make_demo`.
- **Ground truth for the sample.** `server/demo/ground_truth.json` lists 23 planted defects (the original 11 plus 12), each
  with documents, page or sheet, chainage, expected severity and a recogniser; `server/demo/score.py` scores a run against
  it. Three entries are known misses and are shown as such.
- **Documentation.** New [ETHICS.md](docs/ETHICS.md) (including exactly what is sent to the language model),
  [USER_GUIDE.md](docs/USER_GUIDE.md) (task-oriented, per approval level), [EVALUATOR_GUIDE.md](docs/EVALUATOR_GUIDE.md)
  (five-minute path), [FAQ.md](docs/FAQ.md); README, TECHNICAL rewritten; SECURITY added.
- **Sign-in tokens.** `POST /api/login` returns a signed 12-hour bearer token; every `POST`, `PATCH` and `DELETE`
  (except a short public list for the one-click sample, page images and presence) needs it. `X-Officer` headers work only
  with `DRISHTI_ALLOW_HEADER_AUTH=1`.
- **Approval safeguards.** Dismissing a Critical or Major needs a written reason and is surfaced to the next level as
  "dismissed - second look"; final approval is refused while a confirmed Critical is open or the verdict is "Not valid as
  submitted" unless approved with conditions and a written rationale; responses say "forwarded", never "approved", for a
  hand-off; **Load the sample into my queue** lets a visitor see any level without waiting for a colleague.
- **Keyed audit chain.** The approval log is chained with HMAC-SHA256 and its head is anchored outside the run file; logs
  from 1.0.0 are reported as "legacy-unsigned", not as tampered.
- **CSV export** of observations (`GET /api/runs/<id>/export.csv`).
- **Privacy controls.** Page images go to the language model only if `AI_SEND_IMAGES=1` (default off); `GET
  /api/system/status` returns a `privacy` block listing what is sent; AI wording is limited to Critical, Major and the most
  confident observations and capped per analysis (`AI_CALLS_PER_RUN`).
- **Rate limits** on expensive routes, friendly JSON errors for unreadable uploads, unique upload folders.

### Changed

- The sample DPR, schedule and alignment are regenerated; the DPR no longer carries a previous product name.
- The saved analyses of the sample were rebuilt from the new files. Built without an AI key they are rules-only and are
  labelled so; rebuild them with a key (`python -m server.showcase.build`) to include AI wording.
- The sample DPR is longer than 12 pages, so its analysis now uses the PDF process pool. Scripts that create the app outside
  a `__main__` guard must not do so on Windows.

### Known issues

- "Chainage values outside the declared extent" can fire on BOQ reach sheets and drawing sheets that legitimately cover
  only part of the corridor.
- Blank cells in the total row of a BOQ sheet are reported as missing information.
- Conflicts between two values of one parameter (design speed, width, design life, CBR) are still reported below the
  severity the sample ground truth expects.
- Three planted sample defects are not detected (span on a drawing against the schedule, prose count against the
  register, right-of-way in two chapters).
- Observation text is English only; the Hindi interface does not translate it.
- Accuracy on real DPRs has not been measured.

### Fixed

- **Integration fixes.** The quality panel and About page now read the sample score live from
  `server/demo/ground_truth.json` (all 23 planted defects, the three known misses listed); the Home hero figure is live,
  not a constant. A same-file re-upload under a new name no longer keeps the old display name (this had hidden the
  benchmark on the sample). Evidence highlights pick the row that holds the quote instead of a one-token fragment. BOQ
  reach sheets and drawing sheets are no longer judged against their own partial chainage extent. A baseline document's
  chainages no longer place observations on the map or the heat strip. Ingest and analysis caches are versioned, written
  atomically and ignore a half-written file; every pdfium call takes one process-wide lock (an overlapping thumbnail
  request and ingest could end the server process). The approval queue lists returned work first and the saved sample
  last. Accessibility: notification button name, drawer landmark and heading order, unique table regions, larger map
  cluster spacing.

## [1.0.0] - 2026-12-13

Initial release: verification, evidence drawer, supporting-document cross-validation, alignment map, 3D corridor,
drawing viewer, structures register, review-quality panel, four-level approval with a hash-chained log, saved analyses and
history, standards library, English and Hindi interface, AI quota guard with response cache and circuit breaker, XLSX,
DOCX and JSON exports.
