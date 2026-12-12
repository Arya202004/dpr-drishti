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
- **Which routes need a token:** every `POST`, `PATCH`, `DELETE` (uploads, decisions, bulk decisions, AI wording, approval
  actions, deletes, seeding), with a short public exception list for evaluators (sample run, page images, presence
  pings, login/logout). All `GET`s are open so saved analyses can be browsed without signing in.
- **CSRF:** the token travels in an `Authorization` header, not a cookie, so a malicious page cannot make a browser send it.
- **Role rules** are enforced server-side in `server/approval.py` (only the current stage acts, only authorised roles).
- **Known limit:** any signed-in officer can open any run (no per-office scoping); `GET /api/runs` lists all runs.
  Because anyone can sign in with any role, the roles are *attribution*, not access control, until real SSO is used.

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

- The AI layer is optional. With no `GEMINI_API_KEY`, nothing leaves the server and every feature works rules-only.
- With a key, Google's Gemini API receives only: short text excerpts of an observation (title, description, quoted evidence)
  when an officer asks for AI wording; up to four pages of extracted text at a time when reading parameters the rules could
  not parse; and the text of a report summary when one is requested. **Page images and drawings are not sent** unless the
  operator sets `AI_SEND_IMAGES=1`. The uploaded files themselves are never sent, and no officer names are sent.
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

No per-office data scoping, no password or SSO, no TLS termination in the app (use Caddy/ALB), in-memory rate limiting and
jobs (single worker only), no malware scanning of uploads, no antivirus on Office macros (they are never executed), no
penetration test.
