# DPR Drishti v2 - interface foundation and contracts

This file is the hand-over for the screens built on the v2 foundation. Wording comes from
`redesign/COPY_DECK.md` (cite row ids in comments). Layout follows `redesign/NAVIGATION_IA.md`; visuals follow the
designer's mockups in `redesign/mockups/` and the single token file `styles/tokens.css`.

## 1. Layout of `ui/src`

| Path | What it is |
|---|---|
| `main.jsx` | entry; loads `styles/tokens.css`, `base.css`, `components.css`; mounts `app/App.jsx` (hydrates the server-rendered entry screen for a first visit in English, else renders into the empty frame) |
| `ssr.jsx`, `../ssr.mjs` | build-time server render of the entry screen from the boot data (`ui/build.sh`), written to `dist/entry.json`; never part of the browser bundle |
| `styles/tokens.css` | **the only token file**: palette with computed contrast, type, spacing, grid, rows, motion |
| `app/App.jsx` | shell: evaluator bar (stepper of the review chain, Act as, guide, reset; evaluator mode only), navbar (Reviews + inbox badge, Standards, Help, Administration; search, language link, user menu; collapsed behind Menu below 768 px), routed page, source pane, toasts |
| `app/router.js` | History-API router, real paths, `navigate(path,{replace})`, `setQuery(patch)`, `TABS` |
| `app/api.js` | `api.get/post/put/del/blob`, `ApiError {status, code, message, blockers}` |
| `app/session.js` | `useSession() -> {me}`, `signIn`, `signInEvaluator`, `actAs(role)`, `signOut`; `contextKey()` / `useContextKey()` / `onContextChange(fn)` - every data cache keys on it and empties when the acting role changes |
| `app/useReview.js` | `useReview(rid, part="full") -> {review, ready, reload}`; `part="overview"` accepts the slim bundle (`GET .../reviews/<rid>?view=overview`, `review.slim === true`, observations reduced to what the Overview reads), `"full"` needs the complete one - render a screen only when `ready`; `reloadReview(rid, part)`, `primeReview(review)` (keyed by session context) |
| `app/enter.js` | `enterEvaluator({prime})`: `POST /api/v2/enter` signs in as the evaluator and returns `me`, the Overview bundle and the Decision data in one answer; they prime `app/session.adopt`, `primeReview`, `primeDecision` |
| `app/boot.js` | `bootData() -> {summary, roles} \| null`: the public data the server embeds in the page (`<script type="application/json" id="boot">`); the entry screen and `useRoles` read it before asking the API |
| `app/useMedia.js` | `useNarrow()` / `isNarrow()`: the one 768 px breakpoint in script; a phone-only component is not mounted (and fetches nothing) on a desktop |
| `app/useRoles.js` | `useRoles()` role catalogue, fetched once |
| `app/grades.js` | `GRADES`, `gradeRank`, `gradeOf(o)` (the one grade accessor) |
| `app/i18n.js` | `t(id, vars)` by COPY_DECK row id, `useLang()`, `setLang()`, `register(table)` |
| `app/format.js` | officer formats (Indian grouping, Rs crore/lakh, chainage, IST dates, plurals) |
| `app/motion.js` | `DUR`, `EASE`, `flyTo`, `reorder`, `pulse`, `useReducedMotion` |
| `app/pageImage.js` | `pageUrl({rid, docId, page, width, hl})` cached page images (GET .../pages/<doc>/<n>, WebP when accepted, ETag), `paneWidth()` (the one width every source image asks for: 1200 desktop, 900 phone), `prefetchPage` (waits for the images on screen, then idle time) |
| `app/components/` | Button, Link, Badge, GradeTag, GradeMark, ObsLink, Ch, Segmented, StatusTag, AgreementTag, Alert, EmptyState, Skeleton, SummaryList, Breadcrumb, Tabs, Table, Modal, Drawer, ToastProvider/useToast, SourceRef/SourceRefs/SourceView/NotSourced/useSource, Icon |
| `pages/` | SignIn, Reviews (inbox), Review (frame), Static (Standards, Help, Administration) |
| `features/` | **stubs** for the next two agents (section 3) |

## 2. Rules every screen keeps

* One `btn-primary` per view (the review header already holds the role's primary action; an inline form may hold
  its own primary while open and the header primary is hidden then, OBD-37).
* Every fact from a document is followed by `<SourceRefs refs={...}/>`. No refs: `<NotSourced/>` (REF-10).
* Every count comes from the server bundle (`review.counts`, list lengths). Never hard-code or recompute differently.
* Grades: `<GradeTag grade={o.grade.display}/>`; when `o.grade.officer` exists show both ("System: Critical.
  Officer (L1): Major, provisional") - SEVERITY_FRAMEWORK 5.2. Gates use `o.grade.gate`.
* Status: `<StatusTag code={o.status.code}>{o.status.label}</StatusTag>`; agreement: `<AgreementTag state label/>`.
* Tables: `<Table>` (dense 32 px for working lists), numbers `num: true`, units in headers ("Amount (Rs crore)").
* URLs carry the view: tab, selected item (`/observations/F-04`), `?src=<ref_id>` (source pane), Corridor
  `?view=map&sel=<entity id>&ch=<metres>`. Clicking pushes; stepping (J/K), dragging and live filters replace.
* Motion only from `app/motion.js` / the CSS keyframes; never longer than 240 ms; nothing that counts up.
* Words: never "finding", "issue", "flag", "run", "analysis", "approve" (for an observation), "sanction" as a
  Drishti act, or any second colour scheme (COPY_DECK A5).

## 3. Screen contracts (stubs to replace)

Every feature module has `export default function X({ review, route, me, reload })`:

* `review` - the bundle of `GET /api/v2/reviews/<rid>` (shape in section 4);
* `route` - `{name, params:{rid, tab, item, page}, query}`;
* `me` - `GET /api/v2/me` (`role.actions` lists what the caller may do; `evaluator`, `act_as`);
* `reload()` - refetch the bundle after an action (the server is the source of truth).
* `review.lens` - the caller's role lens (server/lens.py): `mode` decide|propose|remark|read, default list `filter`,
  Overview lead block `first` tasks|brief|facts, `next_level`, and `insights` (computed sentences with observation ids).
  Screens adapt to it and to `review.permissions.actions`; they never test role names.
* A screen with its own source pane registers it with `useSource().setInlinePane(handler)`; SourceRef clicks then go
  to that pane instead of the drawer (the Observation detail does this).

### Agent A - review workspace

| File | Screen (COPY_DECK) | Data / actions |
|---|---|---|
| `features/review/Overview.jsx` | B3 Overview | `review.position`, `review.counts`, `review.facts`, `checked_and_ok`, `not_checked`; tasks from `GET .../decision` |
| `features/review/Observations.jsx` | B4 list + B5 detail (`route.params.item`) | `review.observations`; `GET .../observations/<oid>` (adds `history`, `index`, `total`); POST `decision`, `grade`, `countersign`, `remarks`, `proposal`; `POST .../observations` (OF-n); `POST .../bulk` |
| `features/review/Documents.jsx` | B6 Documents + viewers (`/documents/<doc_id>/p/<n>?hl=<ref_id>`) | `review.documents`; page image `POST /api/page`; cells/slide/KMZ `POST /api/page/view`; `<SourceView ref_={ref}/>` renders any ref |
| `features/review/History.jsx` | B9 History | `GET .../history?observation=&role=&person=&event=&level=&since=&until=&decisions_only=1&mine=1&order=newest` -> `{events, record_check, levels}`; each event has `sentence`, `label`, `at`, `interpreted` |
| `features/review/Decision.jsx` | B10 Decision page (`/reviews/<rid>/decision`) | `GET .../decision?action=` -> `{action, label, checklist, can_act, summary, draft, position}`; `PUT .../draft-note {text}`; `POST .../movements`; `POST .../certificates`; `POST .../pull-back`; `POST .../compliance` |

### Agent B - corridor and register

| File | Screen | Data |
|---|---|---|
| `features/corridor/Corridor.jsx` | B7 Line Diagram, Corridor Map (loaded only when opened), Road Preview, Sheet | `GET .../corridor` (structures, axis, bands, refs, lens projection), `review.observations` (`chainage` placement with its ref, or null = not placed); shared selection in the URL |
| `features/register/Register.jsx` | B8 Register (counts, structures, sign groups) | `GET .../corridor` (shared with Corridor) |

Leaflet assets stay in `src/vendor/leaflet` (copied to `dist/vendor`). The v1 map, 3D and drawing viewers can be
read from git history (`git show d5af528:ui/src/features/geo/AlignmentMap.jsx`), but they used the retired tokens.

## 4. API shapes (server/api/reviews.py; full list in docs/API.md)

```
GET /api/v2/reviews/<rid> ->
{ id, schema: "v2" | "engine", title, short_title, stage, stage_label, revision, graded_for,
  project: {name, nh, extent, length, civil_cost_cr, total_project_cost_cr, materiality_cr},
  extent: {key, label, value, refs[]},                  # design chainage fact (RHD-02)
  method: {kind: "analyst-verified review" | "rule-based checks", note, who, date, verification_steps, limits},
  showcase, sample_copy, archived,
  position: {level, level_label, level_short, holder_role, holder_title, status, with_you, since, received, day,
             window_days, window_basis, due, days_left, overdue_days, text, certificates, recommendation, outcome},
  counts: {observations, by_grade, by_system_grade, by_status, by_category, to_decide, decided,
           critical_to_decide, critical_to_decide_ids, documents, structures, structure_states, checked_and_ok, not_checked},
  permissions: {actions[], read_only, reason, primary: {action, label} | null},
  record_check: {ok, entries, checked_at, broken_at?, reason?},
  facts: [{key, label, value, refs[]}],
  documents: [{id, label, name, category, kind, pages, observations}],
  observations: [Observation], checked_and_ok: [{id, text}], not_checked: [{id, text}], rejected: [...] }

Observation = { id, number, title, category, kind, description, requirement: {text, source, status}, action,
  legacy_ids[], refs: [SourceRef], volumes[], chainage, source: "analyst" | "engine" | "officer", language_model,
  ai_wording?, evidence_category,
  grade: {system, officer: {grade, by, level, at, reason_code, reason_label, reason_text, dimension, provisional,
          countersigned} | null, display, gate, provisional, basis, consequence_class, magnitude, why, stage,
          materiality, would_be_higher, would_be_lower, rules},
  status: {code: to_decide|accepted|dismissed|referred|issued, label, level, by?, at?, why?, proposal?},
  decisions: {"1": {what, by, at, why}, ...}, remarks, events }

SourceRef = { ref_id, doc_id, doc_label, doc_title, kind: pdf|xlsx|pptx|kmz|derived, page, printed_page,
  locator: {sheet, range} | {slide} | {chainage}, bbox: [x0,y0,x1,y1] (PDF points, rotation applied, top-left),
  page_size, quote, quote_verified, evidence_line, value, label ("DPR - page 40"), aria }
```

Errors: `{error, code}` with 400 (rule; `blocked` carries `blockers` = checklist rows), 401, 403 (`forbidden`,
`wrong_level`, `out_of_scope`, `read_only`, `with_consultant`), 404. Show `error` as is: it is written as
"what happened + how to fix" (COPY_DECK C4).

## 5. Roles, reasons and events

`GET /api/v2/roles` returns levels, roles (NHAI titles, `actions`, `put_up_to`, `forward_to`), the permission
matrix, reason codes (`dismiss` DIS-01..06, `regrade` RGR-01..06 with `regrade_dimensions`, `return` RC-*,
`conditions` CON-01..06, `not_recommended` NRC-01..05), recommendations, certificates (kind, label, roles, basis),
event types with officer labels (HIS-15) and grade definitions.

## 6. Building and testing

```
NODE_PATH=<node_modules with react, react-dom, esbuild> sh ui/build.sh     # writes ui/dist
python -m pytest                                                            # includes tests/test_v2_reviews.py
```


## 6. Desks, evaluator mode, receipt, print (builder C2)

| Path | What it is |
|---|---|
| `pages/SignIn.jsx` | level diagram; each role row signs in as that role; "Explore as evaluator" |
| `features/desk/` | `Desk` (tabs, filter tiles, role columns, insights), `Insights`, `AppraisalHome` (mockup 12, reuses `features/review/Brief`), `useDesk` (stale-while-revalidate cache per acting role), `model.js` |
| `features/evaluator/` | `EvaluatorBar` (stepper, "View as", guided route n / N), `useGuide`, `model.js` |
| `features/submission/` | `Receipt` (upload with progress), `Progress` (named stages, "Not checked" apart), `model.js` |
| `features/export/` | Print / export menu and `printArtefact` / `downloadArtefact` (token-fetched, printed from a hidden `srcdoc` frame) |
| `features/info/` | Standards, Help (flow, glossary, grades, keyboard map, limits), Administration (roles, trail export, status) |
| `app/keymap.js`, `app/useKeys.js`, `app/components/KeyLegend.jsx` | keyboard map, single-key switch, legend on `?` |

Page images only through `app/pageImage.js`; `ui/tests/no_legacy_routes.test.mjs` guards against `POST /api/page`.
Browser checks: `tests/smoke_desks_chrome.py`.
