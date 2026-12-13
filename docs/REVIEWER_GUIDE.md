# DPR Drishti - reviewer guide

One page for a judge. Each row says what to judge, where to see it in the running site, which document section states
it, which code and test prove it, and which chapter of the demo video shows it. Every path and test name below is
checked against the repository by `tests/test_front_door.py`.

<!-- counts:start -->
NH-753B sample review (NH-753B Sagbara-Netrang - Draft DPR R1): **87 observations** - 3 Critical, 22 Major, 42 Minor, 20 Advisory - from 15 documents.
215 structures compared; 345 quotes confirmed on their page; 37 checks with no observation; 24 not checked.
<!-- counts:end -->

Start here: the live site at `/evaluate` opens the NH-753B review as the evaluator in one click, no sign-in. The same
facts in plain text are at `/guide` and `/llms.txt`; as data, at `/api/v2/evaluator/summary`.

## Criteria against the four artifacts

| Criterion | Site (screen and deep link) | Docs (section) | Code and tests | Video chapter |
|---|---|---|---|---|
| Innovation: contradictions across documents, every finding linked to its page | `/evaluate/observations/F-02` (two land totals, each on its own page); `/evaluate/corridor?ch=119700` (drawing, table and observation on one chainage) | `docs/TECHNICAL.md` section 3 Verification | `server/verify/cross.py`, `server/verify/schedule_match.py`, `server/intel/chainage.py`; `tests/test_corridor.py` (`test_observation_is_placed_only_where_a_quote_states_its_one_chainage`) | 2 A finding and its source |
| Feasibility: the review of a real NHAI DPR, and what it did not check (the 87 observations are an analyst-verified import, not live engine output; see Provenance below) | Overview, Coverage; `/evaluate/register` (structures compared) | `docs/TECHNICAL.md` section 10 Known limitations; `docs/BENCHMARK.md` (seeded corpus, misses stated) | `tests/benchmark.py`, `tests/test_registry.py` (`test_quality_benchmark_finds_all_planted_defects`), `tests/test_v2_reviews.py` (`test_importer_counts_equal_final_analysis`) | 3 Checked, not checked |
| Scale and sustainability | Reviews list and desks per role | `docs/OPERATIONS.md` (AI quota maths, monthly cost estimate); `docs/ARCHITECTURE.md` (job model) | `server/jobs.py`, `tests/test_limits.py` (`test_jobs_queue_respects_max_jobs`), `Dockerfile`, `deploy/oracle-setup.sh` | 6 Scale |
| Presentation and documentation: understandable without a presenter | Entry screen (result sentence, one example, one button); `/guide`; `/help` | `README.md`, this guide, `docs/EVALUATOR_GUIDE.md`, `docs/README.md` | `tests/test_front_door.py` (`test_guide_shows_the_real_counts`), `tests/test_first_minute_browser.py` | 1 30-second tour |
| Technical depth and code quality | `/help` | `docs/TECHNICAL.md`, `docs/ARCHITECTURE.md`, `docs/API.md` | `server/middleware.py` (deny-by-default policy table), `tests/test_middleware.py`, `ui/tests/` | 7 Under the hood |
| Responsible AI: the officer decides; data stays on the server; no fact without a source | Observation, Decision screen (a re-grade needs a reason); "Not sourced - not shown as fact" | `docs/ETHICS.md`; `docs/SECURITY.md` (Gemini data handling) | `server/llm/gemini.py`, `server/api/system.py` (`AI_SEND_IMAGES` default off), `tests/test_security.py` (`test_images_are_never_sent_unless_enabled`, `test_ai_text_with_verdict_language_is_rejected`), `tests/test_v2_reviews.py` (`test_every_source_ref_is_resolvable`) | 5 Officer decides |
| Usability and accessibility: plain government-user interface | Entry to Overview in one click; keyboard map (`g` then `r`); Hindi switch; 390 px layout | `docs/USER_GUIDE.md` | `tests/test_first_minute_browser.py` (`test_t8_axe_and_layout_on_entry_guide_and_overview`, `test_t3_agent_reads_only_the_accessibility_tree`), `tests/smoke_desks_chrome.py`, `ui/tests/keymap.test.mjs` | 1 30-second tour, 8 Accessibility |
| Correctness evidence | Any source button: the page opens with the quoted text boxed | `docs/BENCHMARK.md`; `docs/TECHNICAL.md` section 8 | `tests/test_evidence_values.py` (`test_every_pdf_quote_is_verified_and_boxed`, `test_numeric_values_are_in_their_quote_unless_marked`), `server/showcase/import_analysis.py`, `data/nh753b/FINAL_ANALYSIS.json` | 4 Verify it yourself |
| End-to-end system across the four levels | Evaluator bar: each level step and the guided route open that role's own copy of the review at that level, with the earlier levels' hand-overs in History | `docs/EVALUATOR_GUIDE.md`; `docs/USER_GUIDE.md` section 9 | `tests/test_workflow.py` (`test_full_hand_off_with_conditions_and_audit`), `tests/test_v2_reviews.py` (`test_decisions_grades_and_movements_through_the_levels`), `tests/test_desks.py` (`test_signing_in_as_a_role_gives_the_sample_at_that_level`), `tests/test_guided_route.py` (`test_viewing_as_a_role_shows_that_roles_level`) | 4 Four levels |

## Provenance: what the 87 observations are

The sample review is an **analyst-verified analysis**, imported from `data/nh753b/FINAL_ANALYSIS.json` by
`server/showcase/import_analysis.py` and shown without being recomputed: every quote and every spreadsheet cell was
re-checked against the NHAI documents by hand (345 references). It is **not** the output of the rule-based engine in
`server/verify`, which runs on documents a user uploads and was tested on a constructed sample of 23 known defects
(`docs/BENCHMARK.md`), not on these documents. No language model is called for the sample. Counts on every screen are
computed from the imported data at request time (`tests/test_v2_reviews.py`, `test_importer_counts_equal_final_analysis`).

## Proofs that skip on a clean machine

A clean `pytest` run (no dataset, no browser opt-in) reports skipped tests: the browser proofs need `DRISHTI_E2E=1`, the evidence proofs need the NHAI folder.
Each skip says why (`-rs`) and each proof runs with one command. The accessibility proofs need axe-core, which is **not vendored**: fetch it once, then run.

| Proof | Skips when | Command |
|---|---|---|
| `tests/test_evidence_values.py` `test_every_pdf_quote_is_verified_and_boxed` | the NHAI documents or `pymupdf` are missing | `DRISHTI_DATASET_DIR=<folder> python -m pytest tests/test_evidence_values.py -rs` |
| `tests/test_first_minute_browser.py` `test_t8_axe_and_layout_on_entry_guide_and_overview`, `test_t3_agent_reads_only_the_accessibility_tree` | `DRISHTI_E2E` is not 1, or Playwright or Chrome are missing. **With `DRISHTI_E2E=1` and no axe they FAIL, they do not skip** | `pip install playwright && python -m playwright install chromium && python tests/fetch_axe.py && DRISHTI_E2E=1 python -m pytest tests/test_first_minute_browser.py -rs` |
| `tests/test_roles_browser.py` (16 roles x 7 screens: no raw tokens; one readiness; one count; real axe on History, Decision, the spreadsheet view) | as above | `DRISHTI_E2E=1 python -m pytest tests/test_roles_browser.py -rs` |

`python tests/fetch_axe.py` runs `npm pack axe-core@4.14.1` once (needs Node and network) and writes the file tests/.axe/axe.min.js (git-ignored, so it is not a tracked path); the tests find it there.
`AXE_JS=<path to any axe.min.js>` (for instance the one in node_modules/axe-core) works too. `tests/smoke_desks_chrome.py` and `tests/smoke_corridor_chrome.py`
take the path as an argument and fall back to the same discovery; none of them runs without axe.

The other tests, including the guided-route, access, retention and Gemini failure-path tests, run without any of this. For the
reasoning behind the numbers see `docs/ACCURACY_AND_LIMITATIONS.md` (verification method, standards coverage, what is not done) and
`docs/VALIDATION_LOGIC.md` (rules, severity, chainage).

## Public routes and why they are safe

`/guide`, `/llms.txt`, `/robots.txt`, `/sitemap.xml`, `/api/v2/evaluator/summary` and `/docs` serve one precomputed
file, `server/showcase/evaluator_summary.json`, built by `server/showcase/build_summary.py` from
`server/showcase/nh753b.json`. They never read a review, a session or a store. `tests/test_front_door.py`
(`test_summary_has_only_whitelisted_fields`, `test_public_pages_ignore_query_session_and_every_evaluator_copy`) proves the summary has a
fixed key set, no quotes or boxes, and the same bytes for every caller. `/evaluate` signs in as the evaluator and opens
the caller's own copy; it is rate limited and not indexed.

## Verify a claim yourself (two minutes)

1. Open `/evaluate/observations/F-02`. The source pane shows page 27 of the main report with the quoted total boxed.
2. Switch to the second source button: page 46 gives the other total.
3. Open `/api/v2/evaluator/summary` and compare the counts with the Overview; they are produced from the same data.

## Not in this repository

The source PDFs of the NH-753B submission are not in the repository (size and ownership). Without them every figure and
quote still appears, but the page image shows a plain notice instead of the page. Set `DRISHTI_DATASET_DIR` to the
folder (see `docs/OPERATIONS.md`).

## Still to set after recording

The repository address is set (<https://github.com/Arya202004/dpr-drishti>). The demo video address is not known yet:
until it is set the video link is **shown nowhere** (no dead link), and `python -m server.showcase.build_summary
--release-check` fails on purpose.

| Item | Where it is set |
|---|---|
| Demo video URL | `server/data/public_links.json` (`video`) or `DRISHTI_VIDEO_URL` |
| Video chapter timestamps | the demo video description, after recording |

Where the video link appears once set (all read `server/showcase/links.py`): the entry screen footer; the footer of `/guide`
and the other server pages; "Also" list of `/guide`; `/llms.txt` (Submission); `/api/v2/evaluator/summary` (`submission.video`);
`README.md` (top list, edited by hand). Nothing else needs changing.

Video chapters (fixed names): 1 30-second tour, 2 A finding and its source, 3 Checked, not checked, 4 Four levels,
5 Officer decides, 6 Scale, 7 Under the hood, 8 Accessibility. The timestamps are added to the video description when it is recorded.
