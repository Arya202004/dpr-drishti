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
| Feasibility: runs on a real NHAI DPR, says what it did not check | Overview, Coverage; `/evaluate/register` (structures compared) | `docs/TECHNICAL.md` section 10 Known limitations; `docs/BENCHMARK.md` (seeded corpus, misses stated) | `tests/benchmark.py`, `tests/test_registry.py` (`test_quality_benchmark_finds_all_planted_defects`), `tests/test_v2_reviews.py` (`test_importer_counts_equal_final_analysis`) | 3 Checked, not checked |
| Scale and sustainability | Reviews list and desks per role | `docs/OPERATIONS.md` (AI quota maths, monthly cost estimate); `docs/ARCHITECTURE.md` (job model) | `server/jobs.py`, `tests/test_limits.py` (`test_jobs_queue_respects_max_jobs`), `Dockerfile`, `deploy/oracle-setup.sh` | 6 Scale |
| Presentation and documentation: understandable without a presenter | Entry screen (result sentence, one example, one button); `/guide`; `/help` | `README.md`, this guide, `docs/EVALUATOR_GUIDE.md`, `docs/README.md` | `tests/test_front_door.py` (`test_guide_shows_the_real_counts`), `tests/test_first_minute_browser.py` | 1 30-second tour |
| Technical depth and code quality | `/help` | `docs/TECHNICAL.md`, `docs/ARCHITECTURE.md`, `docs/API.md` | `server/middleware.py` (deny-by-default policy table), `tests/test_middleware.py`, `ui/tests/` | 7 Under the hood |
| Responsible AI: the officer decides; data stays on the server; no fact without a source | Observation, Decision screen (a re-grade needs a reason); "Not sourced - not shown as fact" | `docs/ETHICS.md`; `docs/SECURITY.md` (Gemini data handling) | `server/llm/gemini.py`, `server/api/system.py` (`AI_SEND_IMAGES` default off), `tests/test_security.py` (`test_images_are_never_sent_unless_enabled`, `test_ai_text_with_verdict_language_is_rejected`), `tests/test_v2_reviews.py` (`test_every_source_ref_is_resolvable`) | 5 Officer decides |
| Usability and accessibility: plain government-user interface | Entry to Overview in one click; keyboard map (`g` then `r`); Hindi switch; 390 px layout | `docs/USER_GUIDE.md` | `tests/test_first_minute_browser.py` (`test_t8_axe_and_layout_on_entry_guide_and_overview`, `test_t3_agent_reads_only_the_accessibility_tree`), `tests/smoke_desks_chrome.py`, `ui/tests/keymap.test.mjs` | 1 30-second tour, 8 Accessibility |
| Correctness evidence | Any source button: the page opens with the quoted text boxed | `docs/BENCHMARK.md`; `docs/TECHNICAL.md` section 8 | `tests/test_evidence_values.py` (`test_every_pdf_quote_is_verified_and_boxed`, `test_numeric_values_are_in_their_quote_unless_marked`), `server/showcase/import_analysis.py`, `data/nh753b/FINAL_ANALYSIS.json` | 4 Verify it yourself |
| End-to-end system across the four levels | Evaluator bar (step through the four levels, place kept); History | `docs/EVALUATOR_GUIDE.md`; `docs/USER_GUIDE.md` section 9 | `tests/test_workflow.py` (`test_full_hand_off_with_conditions_and_audit`), `tests/test_v2_reviews.py` (`test_decisions_grades_and_movements_through_the_levels`), `tests/test_desks.py` (`test_signing_in_as_a_role_gives_the_sample_at_that_level`) | 4 Four levels |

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

## Placeholders to fill after recording and deployment

One place, so nothing is missed. `python -m server.showcase.build_summary --release-check` fails while any remains.

| Item | Where it is set |
|---|---|
| Repository URL | `server/data/public_links.json` or `DRISHTI_REPO_URL` |
| Demo video URL | `server/data/public_links.json` or `DRISHTI_VIDEO_URL` |
| Video chapter timestamps | [to fill after recording] |

Video chapters (fixed names): 1 30-second tour, 2 A finding and its source, 3 Checked, not checked, 4 Four levels,
5 Officer decides, 6 Scale, 7 Under the hood, 8 Accessibility. Timestamps for each: [to fill after recording].
