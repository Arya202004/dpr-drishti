# DPR Drishti - questions a reviewer is likely to ask

Twenty questions from a judge or an AI reviewer, with a short answer and where to check it: a route on the running site, a
file, or a test. Answers state limits plainly. For questions from officers using the tool see [FAQ.md](FAQ.md); for the
criteria map see [REVIEWER_GUIDE.md](REVIEWER_GUIDE.md).

<!-- counts:start -->
NH-753B sample review (NH-753B Sagbara-Netrang - Draft DPR R1): **87 observations** - 3 Critical, 22 Major, 42 Minor, 20 Advisory - from 15 documents.
215 structures compared; 345 quotes confirmed on their page; 37 checks with no observation; 24 not checked.
<!-- counts:end -->

**1. Is the NH-753B result what the software produced?**
No. The 87 observations are an analyst-verified analysis, imported and shown without recomputation. The rule engine runs on
documents a user uploads and has not been run on the NH-753B documents. This is stated on the README, `/guide` and Help.
*Proof:* `data/nh753b/FINAL_ANALYSIS.json`; `server/showcase/import_analysis.py`; `tests/test_gate2_docs.py`
(`test_readme_says_the_87_observations_are_an_analyst_verified_import`); [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 2.

**2. Then how do I know the observations are right?**
Each was recomputed from the documents by an analyst and re-checked by an independent second reviewer; five findings were rejected
and others were lowered, raised or corrected. A machine confirms that every quote is on its cited page and that every shown
number is in its quote or marked as derived. Whether a defect is real is human judgement, not a test.
*Proof:* [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 1; `rejected` in the data;
`tests/test_evidence_values.py` (runs fully with `DRISHTI_DATASET_DIR`).

**3. Does it approve a DPR on its own?**
No. Accepting, dismissing, re-grading and forwarding are officer actions; only Level 4 concludes; sanction is outside the system and
is recorded as an external outcome. A plain approval is refused while a confirmed Critical is open.
*Proof:* `server/workflow.py`, `server/approval.py`; `tests/test_workflow.py` (`test_only_level_four_can_conclude`);
`tests/test_security.py` (`test_plain_final_approval_is_blocked_on_an_invalid_dpr`, `test_forward_message_says_forwarded_not_approved`).

**4. Can every observation be traced to a page?**
Yes. Each carries source references: document, page (or sheet and range, or slide), the quote, and a box. The source button opens
the page with the quote boxed. A fact without a source is shown as "not sourced".
*Proof:* `/evaluate/observations/F-02`; `server/sourceref.py`; `tests/test_v2_reviews.py` (`test_every_source_ref_is_resolvable`);
route `GET /api/v2/reviews/<rid>/refs/<ref_id>`.

**5. What if a quote is not on the cited page?**
The engine re-finds each quote on its page and marks the observation unverified when it cannot; the card then says the quote was
not matched. For the sample, all 345 quotes were found (see the counts block).
*Proof:* `server/verify/evidence.py` (`verify_quotes`); `tests/test_evidence_values.py`; [VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) section 4.

**6. How does it deal with two chainage systems?**
It keeps the existing and the design chainage apart, maps existing to design by interpolation through 81 paired boxes read from the
drawings with the residual stated (median 11.6 m, 90th percentile 35.8 m), leaves chainage inside realignments unmapped, and places
an observation on the corridor only when a source states one design chainage. It does not guess. The engine does not infer the
mapping for uploads.
*Proof:* `crosswalk` in `data/nh753b/FINAL_ANALYSIS.json`; `server/corridor/geo.py` (`DESIGN_DOCS`, `observation_place`);
`tests/test_corridor.py` (`test_observation_is_placed_only_where_a_quote_states_its_one_chainage`); observation F-11;
[VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) section 2.3.

**7. How are structures reconciled across documents?**
One row per structure (215 in the sample) with every document's claim beside it (840 claims) and an agreement state with printed
tolerances (agree up to 2 m; minor 3 to 25 m; material above 25 m). For uploads, `match_registers` reports missing, extra, moved,
retyped and re-spanned structures separately.
*Proof:* `/evaluate/register`; `server/verify/schedule_match.py`; `tests/test_registry.py`;
[ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 1.4.

**8. Who decided what is Critical, and is it official policy?**
The grades are Drishti's draft framework, not NHAI policy, and every grade is labelled provisional. Critical means the safety basis,
cost, scope or a statutory pre-condition is wrong and correcting it needs re-survey, re-design, re-estimation or a decision of the
competent authority. The card shows the basis, the consequence class, the magnitude and the materiality.
*Proof:* `/evaluate/observations/F-02` (grade card); `server/severity.py` (`DEFINITIONS`); `GET /api/v2/help` (`grades`,
`materiality`); the footer of every print (`server/printing.py`); [VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) section 3.

**9. Why one percent of civil cost as materiality?**
It is a starting value taken by analogy with audit materiality; it has not been validated with officers. For NH-753B it gives
Rs 7.90 Cr on a civil cost of Rs 790.08 Cr. The cut points of the size tiers (0.05, 0.25 and 1 of materiality) are fixed by a test so
a change is deliberate.
*Proof:* `server/grading.py`; `tests/test_submissions.py` (`test_materiality_is_one_percent_of_civil_cost`);
[FUTURE_WORK.md](FUTURE_WORK.md) B3.

**10. Can an officer overrule a grade?**
Yes, with a coded reason and text; lowering a Critical or Major needs at least 20 characters and stays provisional until a later
level countersigns; both the system grade and the officer grade stay visible.
*Proof:* `server/severity.py` (`validate_regrade`); `tests/test_v2_reviews.py` (`test_grade_rules_unit`,
`test_decisions_grades_and_movements_through_the_levels`).

**11. What leaves the server, and is an AI model involved?**
The optional language model (Gemini) is used only for uploaded files, only with a key, and only for wording and summaries; short text
excerpts go to it, page images only if the operator sets `AI_SEND_IMAGES=1`. The sample review never calls it. With no key,
everything else works.
*Proof:* `GET /api/system/status` (`privacy`); `server/llm/gemini.py`; `tests/test_security.py`
(`test_images_are_never_sent_unless_enabled`, `test_privacy_statement_is_exact_and_marks_ai_optional`);
[ETHICS.md](ETHICS.md) "Privacy: what leaves the server".

**12. Can the model invent a finding, a number or a verdict?**
It cannot create a finding, grade or source. Its wording is discarded unless every number in it occurs in the evidence, and text with
verdict language is rejected.
*Proof:* `server/llm/gemini.py` (`grounded`); `tests/test_security.py` (`test_ai_text_with_verdict_language_is_rejected`);
`tests/test_gemini_failures.py`.

**13. Is the audit trail tamper-evident?**
Every action is an append-only event signed with HMAC-SHA256 and chained to the previous one; the chain head is kept outside the run
file. Editing, removing or re-ordering an event fails the record check. Every mutation and every denied request is also written to
a chained access log.
*Proof:* `server/trail.py`; `tests/test_v2_reviews.py` (`test_trail_is_append_only_chained_and_detects_edits_removals_and_reorders`);
`tests/test_middleware.py` (`test_audit_chain_detects_an_edit`); `/evaluate/history` (record check).

**14. Is the sign-in real? Who can do what?**
The sign-in is a demonstration: a role, no password, labelled as such. The permission matrix is nevertheless enforced on the server
for every route, and a route without a declared policy is refused; roles are attribution, not authentication, until single sign-on
is added.
*Proof:* `server/middleware.py` (`POLICY`); `tests/test_middleware.py` (`test_every_api_route_has_a_policy`,
`test_permission_matrix_per_role_and_endpoint`); [SECURITY.md](SECURITY.md).

**15. Which standards does it check against, and what is missing?**
38 documents are catalogued: 10 in use (66 clause-level rules, mostly from IRC:SP:84-2014), 25 held but not yet read, 3 not
available. A finding cannot cite a document that has not been read. The MoRTH 6th revision gate (from 01.01.2027) is announced, not
applied.
*Proof:* `/standards`; `server/data/standards_catalog.json`; `server/standards.py`; `tests/test_desks.py`
(`test_standards_help_and_admin`); [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 4.

**16. What is the accuracy?**
On real DPRs it is not known. On a synthetic corpus written by the same team the engine finds 46 of 48 seeded defects with no
false-positive documents; on the bundled sample it finds all 11 core planted defects and misses 3 kept on purpose. Treat both as
regression guards.
*Proof:* `docs/BENCHMARK.md`; `python tests/corpus/score.py`; `server/demo/ground_truth.json`; `tests/test_registry.py`
(`test_quality_benchmark_finds_all_planted_defects`).

**17. What does it miss, and what false alarms does it raise?**
Misses: spans on drawings compared with schedules, a count in prose against a register, the same quantity in two chapters, wording the
lexicon does not read. False alarms: "chainage outside the extent" on reach sheets, blank cells on total rows, differences from the one
reference project. All are listed with their mitigations.
*Proof:* [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 5; `server/verify/common.py` (`SEV_CEIL_EXACT`).

**18. What was not checked in the sample?**
24 checks could not be run and are listed with the reason; 37 checks ran and found nothing, also listed. Both are kept apart from the
87 observations so that an empty result is not read as a pass.
*Proof:* Overview, "Coverage of the checks"; `not_checked` and `checked_and_ok` in the data;
`tests/test_gate2_server.py` (`test_a_crashed_cross_check_is_recorded_as_not_checked`).

**19. Does it scale, and what does a review cost?**
One process on a small VM (target AWS t3.medium, about USD 40 a month if run continuously). Caches, queues, uploads, sample copies and AI use
have configured ceilings; extra analyses wait with a visible queue position. A figure for a full-size upload on the production
host has not been measured; page speed is measured on a laptop. The growth path is a database, a job queue and more workers behind
existing seams.
*Proof:* [OPERATIONS.md](OPERATIONS.md); [PERFORMANCE.md](PERFORMANCE.md); `tests/test_limits.py` (`test_jobs_queue_respects_max_jobs`);
[ARCHITECTURE.md](ARCHITECTURE.md) section 9.

**20. Can I run it, and what do I need?**
Python 3.10 or newer, three commands (create a venv, `pip install -r requirements.txt`, `python -m server.app`), then `/evaluate`.
The built interface is committed, so Node is not needed. The NHAI source PDFs are not in the repository: without them every
observation and quote appears, and the page image is replaced by a notice; set `DRISHTI_DATASET_DIR` to see pages. A clean run of
the tests passes except the browser and dataset tests, which skip with a stated reason.
*Proof:* [README.md](../README.md); `requirements.lock`, `requirements-py310.lock`; `tests/test_python_compat.py`;
`python -m pytest tests -rs`.
