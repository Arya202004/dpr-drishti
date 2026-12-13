# Changelog

All notable changes to DPR Drishti. The version shown in the app footer is kept in step with this file
(`VERSION` in `server/help.py`). Dates are release dates.

## [2.0.0] - unreleased (branch v2; the date is set at deployment)

The redesign: one reviewed submission end to end, from the PIU to the Appraisal desk, with every observation linked to its source.

### Added

- **Provenance labels.** Observations carry a short chip: "Reference analysis, for officer review" for the saved NH-753B analysis,
  "Machine finding, for officer review" for findings the rule engine raises on uploaded files, and "Needs officer check" (with the
  reason in the detail pane) for findings drawn from a weak extraction. The observation list has an origin filter. The full
  sentence appears in Help, `/guide`, `/llms.txt`, the summary JSON (`provenance`), the workbook About sheets, the KMZ and the
  printout footers.
- **Engine precision on real files.** Cost lines for levies and sub-totals, side-length rows, existing-against-proposed registers
  and mixed-block totals are no longer reported as Critical or Major; weak extractions are capped at Minor and marked.
  `docs/ENGINE_VS_ANALYST.md` states what the engine finds and misses on the NH-753B files.
- **Brand icon set.** Favicon (simplified mark at small sizes), apple-touch icon, app and maskable icons, web manifest, link-preview
  image and `og:` / `twitter:` tags on the shell, the guide and the 404 page; the entry screen carries the full mark; the README
  and the printouts carry the logo.
- **One public origin.** `PUBLIC_BASE_URL` (and, behind the local proxy only, `DRISHTI_TRUST_PROXY=1` with the forwarded headers)
  sets every absolute URL, so a site behind a TLS proxy no longer writes `http` addresses.
- **Documentation set.** Concept note, validation logic, accuracy and limitations, reviewer FAQ, future work, rewritten evaluator
  guide, architecture and README.
- **Workbook columns.** `observations.xlsx` adds Origin, Value extracted and Quote.

- **The NH-753B review.** The analyst-verified analysis (`data/nh753b/FINAL_ANALYSIS.json`: observations, structure register,
  checks with no observation, checks not run) is imported as the pinned, read-only sample review by
  `python -m server.showcase.import_analysis`. It is not recomputed by the engine and calls no language model. Each evaluator
  and each role sign-in receives an owned copy, with "Reset the sample".
- **Source on every fact.** One `SourceRef` shape (document, page or sheet range or slide, quote, box). The source button opens
  the page with the quote boxed; a fact without a source is shown as "not sourced". Evidence values are tested against their
  quotes; values computed from quoted figures are marked as derived.
- **Corridor and Register.** A line diagram, map, 3D view and sheet view of the corridor, and a register of 215 structures with
  every document's claim and an agreement state. Existing and design chainage are kept apart and mapped by a stated
  interpolation; an observation is placed on the corridor only where a source states one design chainage.
- **Roles, levels and desks.** NHAI titles; Level 1 PIU scrutiny, Level 2 RO vetting, Level 3 HQ technical scrutiny, Level 4
  Appraisal desk; sanction as an external outcome. A permission matrix and a route policy table on the server (a route without a
  policy is refused); one desk per role built from counted records.
- **Review record.** Append-only, HMAC-chained events for every decision, grade change, remark, movement, certificate, export
  and archive; chain heads anchored outside the run file; a signed access log of every mutation and denial. UTC stored, IST shown.
- **Grades with a basis.** Consequence class, magnitude, materiality (1 percent of civil cost), stage and the reason on every card;
  all grades provisional and labelled so on the card, in Help and in every printed footer. Officer re-grade needs a code and a
  reason; lowering a Critical or Major stays provisional until a later level countersigns. Dismissal needs a coded reason for
  every grade.
- **Submission flow.** Receipt form for the Project Director, progress through six stages, a graded review in the inbox
  (basis "Rule-based check"), project materiality from the cost found.
- **Standards and Help.** A page of 38 catalogued documents by availability (10 in use, 25 held but not read, 3 not available), 66
  rules with clause and page, and a version gate for the MoRTH Specifications sixth revision; Help topics for grades, sources,
  limits and keyboard use.
- **Evaluator mode.** `/evaluate` signs in as the evaluator in one click; the Evaluator bar shows where the file is, switches role
  without losing the place, and offers the guided route through all four levels (step n of N from the route data).
- **Public pages.** `/guide`, `/llms.txt`, `/robots.txt`, `/sitemap.xml`, `/docs`, `/api/v2/evaluator/summary` (one precomputed
  file with whitelisted fields, the same bytes for every caller); real 404 and 405 answers; per-screen titles.
- **Print and export.** A4 note for file, decision record, review summary and observation list; `observations.xlsx`,
  `register.xlsx` and `corridor.kmz`.
- **Documentation.** Concept note, validation logic, accuracy and limitations, architecture, evaluator guide, future work, FAQ for
  reviewers, documentation index and reviewer guide; the counts in the README and the guides are generated from the data and
  tested (`tests/test_front_door.py`, `tests/test_gate2_docs.py`).
- **Licence.** All rights reserved, evaluation use permitted.

### Changed

- **Interface rebuilt** on one light token file and Bootstrap-semantics components; single light theme; keyboard map with a
  setting to turn single keys off; the entry screen and Help in English and draft Hindi (other screens English only).
- **Speed** ([docs/PERFORMANCE.md](docs/PERFORMANCE.md)): cited page images prepared once as right-sized WebP
  (`python -m server.prepare`) and served from a bounded disk cache; content-hashed interface files with pre-compressed copies;
  server-rendered entry screen; a slim Overview bundle; one request to enter (`POST /api/v2/enter`); a parsed-review cache with a
  memory cap (`RUN_CACHE_MB`); cheaper new visitors; opt-in budget test `tests/test_perf_budget_browser.py`.
- **Gate fixes.** A crashed cross-check is recorded as "not checked" with its reason and shown; spreadsheet views are bounded
  (strict A1 ranges, size caps); sample copies are pruned by count, age and size; a ceiling on model requests per analysis.
- **Runs on Python 3.10** as well as 3.12 (separate lock file; compatibility tests); deploy files are safe for a shared host.

### Removed

- The theme switch, the second colour scheme, gradients, glow and count-up figures.
- Counts typed by hand and the earlier project name, from every document; counts now come from the data.

### Known limits

See [docs/ACCURACY_AND_LIMITATIONS.md](docs/ACCURACY_AND_LIMITATIONS.md): the 87 observations are an analyst-verified import; the
engine has been measured only on constructed material; grades use draft rules; demonstration sign-in; the NHAI documents are not in
the repository; the production host has not been measured.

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
