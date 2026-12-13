# Documentation index

| Document | What it is for | Audience |
|---|---|---|
| [REVIEWER_GUIDE.md](REVIEWER_GUIDE.md) | Judging criteria mapped to screens, docs, code and tests | Judges |
| [EVALUATOR_GUIDE.md](EVALUATOR_GUIDE.md) | A guided walk through the product | Judges |
| [USER_GUIDE.md](USER_GUIDE.md) | Task-by-task use, the four approval levels | Officers |
| [FAQ.md](FAQ.md) | Questions people ask | Everyone |
| [ETHICS.md](ETHICS.md) | Responsible use, privacy, limits, misuse | Judges, officers |
| [SECURITY.md](SECURITY.md) | Authentication, headers, audit chain, residual risks | Reviewers, operators |
| [TECHNICAL.md](TECHNICAL.md) | How the review works: ingest, checks, evidence | Engineers |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Module map, data stores, middleware | Engineers |
| [API.md](API.md) | HTTP routes | Engineers |
| [OPERATIONS.md](OPERATIONS.md) | Running, limits, cost, backups, dataset folder | Operators |
| [BENCHMARK.md](BENCHMARK.md) | Seeded-corpus measurement and its limits | Judges, engineers |
| [GAP_ANALYSIS.md](GAP_ANALYSIS.md) | Requirements against what was built | Judges |

The same list is served at `/docs` on a running site. Counts quoted anywhere come from `_generated/counts.md`, which
`python -m server.showcase.build_summary` rewrites from the analysed data.
