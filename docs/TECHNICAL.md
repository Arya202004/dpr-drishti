# DPR Drishti - technical documentation

Companion documents: [ARCHITECTURE.md](ARCHITECTURE.md) (module map), [API.md](API.md) (HTTP routes),
[OPERATIONS.md](OPERATIONS.md) (deployment, limits, cost), [BENCHMARK.md](BENCHMARK.md) (sample benchmark).

## 1. Overview

DPR Drishti is an assistive review tool for Detailed Project Reports of highway projects. A Flask process serves the
JSON API and the prebuilt React UI (`ui/dist`). Analyses run as background jobs that the UI polls; results are JSON files
under `store/`. The optional language model (Gemini) is an enhancer only: every feature works in rules-only mode.

Flow: upload -> ingest -> intel (facts, outline, citations) -> verify (rules, arithmetic, chainage, consistency) ->
cross-validate against supporting documents -> officer decisions -> four-level approval -> report and exports.

## 2. Verification checks

- **Structure**: chapters, sections and annexures compared with the reference outline.
- **Parameters and rules**: design values compared with the IRC / MoRTH baseline and with officer-enabled requirement
  packs. Only rules mapped to a known parameter are enforced; others are shown as reference text.
- **Citations**: missing edition, mixed or superseded editions, codes cited in the baseline but absent from the DPR.
- **Arithmetic**: column totals, quantity x rate = amount, serial gaps and duplicates, Critical when a cost total is wrong.
- **Chainage**: extent, reversal, stated length versus chainage difference, gaps and overlaps, curve length L = pi R delta / 180.
- **Consistency**: single-valued facts stated with different values, foreign project names, placeholders and TBD items,
  number-word mismatches, unresolved table or figure references, duplicated passages.
- **Document integrity**: hidden text, scanned or image-only pages, caption without figure, spreadsheet hygiene.
- **Cross-document**: parameter matrix (about 20 parameters, +-1 %), project extent, structure registers (type and
  chainage within 250 m), BOQ totals against DPR cost, coverage of document types the DPR mentions.

Each observation carries id, check, category, severity (Critical / Major / Minor / Advisory with a stated reason),
confidence, evidence (document, page, printed label, quote, value, table, bounding box), the requirement relied on, a
suggested action and the status "For officer review". A provenance guard re-finds every quote on its cited page.

## 3. Language-model use and limits

Gemini is called through a REST client wrapped by `server/llm/budget.py`: token-bucket rate limit (`GEMINI_RPM`), daily cap
(`GEMINI_DAILY_CALLS`, persisted in `store/usage.json`), exponential back-off on 429, a circuit breaker and a content-hash
response cache. Generated text is kept only if every number in it also occurs in the evidence. When the key is missing,
the quota is exhausted or the breaker is open, the UI shows a calm banner and the rule-based review continues. Two
pre-computed showcase analyses (`server/showcase`) let evaluators inspect complete output without any quota; they are
rules-only snapshots and labelled as such. The live Gemini path was exercised only with the offline test double during this
build; run `python -m server.llm.selftest` with a real key before relying on it.

## 3a. Computer vision and OCR

| Layer | Technology | Always on |
|---|---|---|
| Text, tables, hidden text | pdfplumber (parallel), pypdfium2 fast path for very large sheets | yes |
| Page visuals (figures, frames, title blocks) | OpenCV | yes |
| Scanned pages | Tesseract via pytesseract | only if the binary is installed and `OCR_ENABLED=1` |
| Drawing OCR | optional eDOCr2 adapter (`server/cv/edocr2_adapter.py`, installed with `setup_edocr2.bat`) | no |
| DXF drawings | ASCII DXF reader (`server/ingest/dxf.py`) | yes |
| Alignment | KML / KMZ / CSV readers (haversine length versus chainage) | yes |

Drawing geometry is not interpreted; sheets are read from text layers, OCR and title blocks.

## 4. Visual features

Alignment map (Leaflet, vendored in `ui/src/vendor`), 3D corridor (three.js, lazy chunk), KMZ export for Google Earth,
drawing viewer with evidence pins, structures register, review-quality panel, severity donut, category bars, chainage
heat-strip and approval funnel. Heavy libraries load only on the tab that needs them. Satellite tiles come from a public
tile service and need internet access; the street layer and all other features work offline except tiles.

## 5. Approval workflow

Four levels (PIU scrutiny, regional technical review, HQ specialised audit, final authority) defined in `server/approval.py`,
with per-level queues and briefs in `server/workflow.py`. Hand-offs require a note, a level can return a run with a reason,
the final level can approve, approve with conditions or reject. Every action is appended to a hash-chained log; the Report
and Sanction console show whether the chain verifies. Sign-in is a demonstration (role and name, no password); production
would sit behind single sign-on.

## 6. Standards library

Officers download `DPR_Drishti_Standards_Pack_Template.xlsx` (sheets: Instructions, Codes, Rules, ParameterKeys), fill it and
upload it under Standards. Rows with a valid parameter key, operator and numeric value are enforced while the pack is enabled
and cite pack, code, edition and clause. Uploading an IRC / MoRTH PDF or DOCX yields candidate rules that are never enforced
until an officer enables each one. Code: `server/library.py`, `check_library` in `server/verify/checks_data.py`.

## 7. Known limitations

- The built-in baseline derives from one public reference document and a public IRC edition catalogue; it is not an
  official clause library.
- Totals in multi-block tables can be mis-attributed; unit normalisation of cost facts can yield false "conflicting values".
- Heading detection depends on a parseable table of contents; rules extracted from prose are mostly informational.
- Drawing geometry is not interpreted; design quantities are not re-derived.
- Accuracy has not been measured on a statistical sample (see BENCHMARK.md). Use the tool as a triage aid.
- Storage is JSON files on one server; there is no multi-user authentication beyond the demonstration sign-in.

## 8. Testing

`python -m pytest tests -q` runs the API, workflow, limits, registry, alignment and consistency tests against an isolated
temporary store with the offline AI double. `python tests/benchmark.py` runs the seeded-error benchmark.
