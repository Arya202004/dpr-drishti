# Pages and route contract

Pages are default-exported React components, lazy-loaded by `app/App.jsx` (one chunk each). Each receives
`{ route }` where `route = { name, params, path }` from `app/router.js`.

| Route | File | Owner | Params | Notes |
|---|---|---|---|---|
| `/` | `Home.jsx` (+ `home/`) | U1 | - | Done: hero, upload, pipeline, tour |
| `/review/:runId/:tab?` | `Review.jsx` | U2 | runId, tab | stub. Mounts feature tabs; features take `{run, onOpenFinding}` |
| `/library/:runId?` | `Library.jsx` | U2 | runId? | stub. Reuse `app/RecentAnalyses` per section |
| `/report/:runId?` | `Report.jsx` | U2 | runId? | stub |
| `/approvals` | `Approvals.jsx` | U2 | - | stub. Branch on `useOfficer().level` (1..4) from `app/api` |
| `/standards` | `Standards.jsx` | U2 | - | stub |
| `/history` | `History.jsx` | U2 | - | stub. Target of the AI-status banner link |

## Conventions
- Page root: `<div className="page">` (max width, padding). Use `app/ui` primitives and tokens only; no hard-coded colours.
- Strings are English in JSX; add Hindi to `app/hi.json` keyed by the English text.
- Fetch with `useApi(url)` / `api.*`; open another route with `navigate("/review/" + id)`.
- Heavy features (Leaflet, three.js, charts) must be loaded with `import()` from inside the page/tab.
- Navigating: Review keeps the active tab in the URL (`/review/:runId/:tab`).
- Each file < 300 lines; module header block with `@module @layer @stability`.
