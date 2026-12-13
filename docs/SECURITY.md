# DPR Drishti - security and privacy notes

Honest scope: this is a hackathon-grade deployment with real controls where they are cheap and effective, and clearly
stated limits where they are not. It is **not** a replacement for the organisation's single sign-on, network controls
or an independent security assessment.

## Authentication and authorisation

- **Sign-in** is "role + name" (a demonstration; there is no password). `POST /api/login` returns a bearer token:
  `<payload>.<signature>`, payload = officer id, name, issue and expiry time, signature = HMAC-SHA256 with a key derived
  from the server secret. Lifetime 12 hours. Tokens are verified on every request; tampering, a token signed with a
  different secret, or expiry gives `401` with `token_invalid` / `token_expired`.
- **Identity comes only from the token.** The old `X-Officer` headers are ignored unless the server is started with
  `DRISHTI_ALLOW_HEADER_AUTH=1`, which exists for tests and local development and must not be set in production.
- **Which routes need a token:** every `POST`, `PATCH`, `DELETE` (uploads, decisions, AI wording, approval actions,
  deletes, seeding, `POST /api/demo`, `POST /api/runs/<id>/clone`), with a short public list of read-only, static
  routes that return no review data (the list below is checked against the code by `tests/test_gate2_docs.py`).
  Page images and presence pings need a signed-in role. **Run data is not anonymous**: every `/api/runs/<id>...` read also needs a token (`401` without).
- **Who can see and change a run** (`server/access.py`, one gate in front of every `/api/runs/<id>` route):
  - *Saved sample analyses (showcase / pinned) are read only for everyone.* Reads work for any signed-in visitor; any
    change (decide, delete, upload, approve) returns `403 read_only`. `POST /api/runs/<id>/clone` makes an owned, unpinned,
    editable deep copy ("Copy of ..."), rate limited, at most 8 copies per visitor.
  - *Every other run belongs to its owner.* The owner is the token's visitor id (a random id the browser keeps, so several
    evaluators who pick the same role do not share runs), falling back to the role id. Other signed-in callers get `404`
    (not `403`), so existence is not revealed.
  - *Routed officers:* once a run has been forwarded, officers at a level at or above its current approval stage (or who
    already acted on it) can read it and act at their level. Seeded queue samples are owner-only.
  - History, the approvals queue, notifications and the dashboard list only what the caller may open.
- **CSRF:** the token travels in an `Authorization` header, never in a cookie, so a malicious page cannot make a browser
  send it. The only cookie is `drishti_visitor` (a random visitor id that lets a returning visitor find their own sample
  copy; `SameSite=Lax`; it carries no credential and is not accepted as one). Downloads use an authenticated fetch (not a
  bare link) for the same reason.
- **Role rules** are enforced server-side in `server/approval.py` (only the current stage acts, only authorised roles).
- **Known limit:** anyone can sign in with any role, so roles are attribution, not strong access control, until real SSO is
  used; the per-visitor id is a convenience for isolation, not an identity.

## Public routes in the API (no token)

<!-- public-routes:start -->
- `GET /api/health`
- `GET /api/officers`
- `POST /api/login`
- `POST /api/v2/enter` (the same sign-in as the evaluator, with the first screens in the answer; same rate limit as `/api/login`)
- `POST /api/logout`
- `GET /api/v2/roles`
- `GET /api/v2/evaluator/summary`
- `GET /api/v2/help`
- `GET /api/v2/help/<topic>`
<!-- public-routes:end -->

Everything else under `/api` needs a signed-in role; this list is the whole of `server.middleware.POLICY` with kind
`public`. Sample page images and quotes are not public (`POST /api/page`, `GET .../pages/...` need a role).

## Public pages (no token)

`/guide`, `/llms.txt`, `/robots.txt`, `/sitemap.xml`, `/docs` and `/api/v2/evaluator/summary` are public on purpose.
They serve one precomputed file of the NHAI sample (titles, counts, grades, page numbers) and the `docs/` folder; they
read no review, session or store, ignore the query string, and return the same bytes to every caller. Quotes, page
images and any evaluator's copy are not in that file. `/evaluate` signs a visitor in as the evaluator on their own copy;
it is rate limited per client and the token is handed over in the URL fragment so it never reaches a server log. See
`tests/test_front_door.py`.

## Rate limits and AI allowance

- Rate-limit keys are the token subject (visitor id, else role id) plus the client IP. The IP comes from the last
  `X-Forwarded-For` entry only when the TCP peer is the local reverse proxy (127.0.0.1 / ::1, i.e. Caddy); otherwise the
  header is ignored, so it cannot be forged to dodge limits.
- AI is metered per visitor per day (`AI_CALLS_PER_TOKEN_DAY`, default 25), per IP (`AI_CALLS_PER_IP_DAY`, default 4x that),
  and a global reserve (`AI_RESERVE_CALLS`, default 40 calls of the daily cap) is kept for the team: visitors are told
  clearly (`429 ai_allowance` / `ai_reserve`, and an AI status chip) and the rule-based review continues.

## Response headers

Every response carries a Content-Security-Policy (`default-src 'self'`; images and connections also allow
`server.arcgisonline.com` and `tile.openstreetmap.org` for map tiles; `blob:` / `data:` for images and workers; inline
styles allowed; `object-src 'none'`; `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
`Referrer-Policy: same-origin` and a restrictive `Permissions-Policy`. The app has no inline scripts.

## Approval safeguards

- Undecided Criticals block every forward.
- Final approval is refused while a confirmed Critical is open or the verdict is "Not valid as submitted". The only route is
  *approve with conditions* with at least one condition **and** a written rationale (>= 15 characters), stored as
  `override` inside the hash-chained log entry.
- Dismissing a Critical or Major observation (single or bulk) needs a written reason, and it is surfaced to later levels as
  "dismissed - second look".
- Responses carry an accurate `outcome` (`forwarded`, `returned`, `approved`, ...), so a hand-off is never reported as an approval.

## Tamper-evident audit log

Each approval entry stores `prev` (the previous entry's hash) and `hash = HMAC-SHA256(key, prev + canonical entry)` where the
key is derived from the server secret. The chain head (`count`, `head`) is also written, signed, to `store/audit_anchor.json`,
outside the run file. Verification detects: edited entries, stripped hash fields, re-ordering, truncation (including to
empty), an unsigned entry appended after signed ones, a rewritten-and-rehashed entry (cannot be signed without the secret),
and a modified anchor. Logs written by earlier releases (unkeyed 16-character hash) still load and are reported as
`legacy-unsigned` (chain-checked but not provable), never as `tampered` unless they are actually inconsistent.
**Limits:** someone who holds both the server secret and write access to the store can rewrite history; officer
decisions on individual observations are timestamped and attributed but are not part of the chain; the anchor lives on the
same disk (back it up elsewhere for stronger guarantees).

## Gemini (AI) data handling

- The AI layer is optional. With no `GEMINI_API_KEY`, or while AI is paused or a visitor's allowance is used, nothing
  leaves the server and every feature works rules-only.
- When AI is on, Google's Gemini API receives text excerpts only: up to four pages of extracted text at a time (at most
  3,500 characters per page) when reading parameters the rules could not parse; an observation's title, calculation
  description and up to three quoted evidence lines for AI wording; the figures of a report for the optional summary;
  and, if a standards pack is enabled, the text of its requirement rows. **Page images are sent only if the operator sets
  `AI_SEND_IMAGES=1`.** The uploaded files themselves are never sent, and no officer names, decisions or audit data are sent.
- `GET /api/system/status` -> `privacy` states this for the running server, and the UI privacy note reads it from there.
- Responses are cached on the server (`store/cache/llm_cache.json`) keyed by a content hash; this cache holds model output
  derived from the excerpts above.
- Output guards: generated text is discarded if it contains a number absent from the evidence or verdict language
  ("fully compliant", "approved", ...); extracted facts must contain their value inside the quoted page text; a rule operator
  proposed by the model is accepted only if the rule's wording backs it. Document text is fenced in prompts and labelled as
  data, which reduces but does not eliminate prompt-injection risk; the model never decides anything, officers do.
- Quota use is bounded: per-run call cap (`AI_CALLS_PER_RUN`), on-demand wording only for Critical/Major/top-N, content-hash
  cache, daily cap and circuit breaker (see `docs/OPERATIONS.md`).

## Uploads and request handling

- DPR uploads are limited to PDF/DOCX/XLSX, supporting uploads to a short allowlist; for PDF and Office files the first
  bytes must match the extension. Empty, mismatched or unsupported files get a plain-language `400` (`bad_file`).
- Every upload is written to a uniquely named temp file and then moved to a content-hash folder, so simultaneous uploads of
  equally named files cannot overwrite each other.
- `/api/page` clamps `width` to 300-1800 px, validates the page against the document and rejects malformed bodies.
- Rate limits (per officer or IP) protect login, analysis starts, AI routes, page rendering, exports and seeding; exceeded
  limits return `429` with `Retry-After`.
- Errors are JSON with a stable `code`; stack traces stay in the server log. Background-job failures are translated to
  short sentences ("This PDF could not be opened...").
- Responses carry `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN` and `Referrer-Policy: same-origin`.
  No CSP is set because the bundled UI uses inline styles.
- CSV exports neutralise cells that start with `=`, `+`, `-`, `@` (spreadsheet formula injection).

## Secrets

`GEMINI_API_KEY` and `DRISHTI_SECRET` come from the environment (or, for the secret, a generated `store/.secret` with
owner-only permissions where the OS supports it). Neither is returned by any endpoint, logged, or committed.
`deploy/oracle-setup.sh` generates the secret into the service's private env file.

## Not done (residual risks)

No password or SSO (runs are scoped to their owner and routed officers, see above), no TLS termination in the app (use Caddy/ALB), in-memory rate limiting and
jobs (single worker only), no malware scanning of uploads, no antivirus on Office macros (they are never executed), no
penetration test.
