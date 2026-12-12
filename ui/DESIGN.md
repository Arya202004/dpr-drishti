# DPR Drishti - design language and UI foundation

Metaphor: an eye (lens) focusing on a road corridor. Logo = eye whose iris is a road vanishing to a horizon, teal
outline and saffron signal on ink navy, in a rounded square (`src/favicon.svg`, `<Logo/>`).

## Layout of `ui/src`
| Path | Purpose |
|---|---|
| `main.jsx` | entry; imports styles in order, i18n, theme, mounts `app/App.jsx` |
| `styles/tokens.css` | colour, space, radius, shadow, motion, type tokens (light + dark) with the contrast table |
| `styles/base.css` | reset, type, layout helpers (`.page .row .stack .grid.g2/g3/g4`), focus ring, skip-link, print, reduced motion |
| `styles/components.css` | primitives and shell styles; `styles/home.css` Home page |
| `app/` | shell (`App Header Login Bell Switchers AiStatusBanner Tour Logo RecentAnalyses`), `api.js`, `router.js`, `i18n.js` + `hi.json`, `motion.jsx`, `theme.js`, `ui.jsx` (+ `ui/*.jsx`) |
| `pages/` | routed pages, lazy chunks; contract in `pages/README.md` |
| `features/**` | owned by U2/U3, dynamic-imported by pages |

## Tokens (use `var(--x)`, never hard-coded colours)
Surfaces `--bg --surface --surface-2 --surface-3`; text `--text --text-2 --muted`; lines `--border --border-strong`;
action `--primary --on-primary`; accent `--accent` (decorative), `--accent-text` (text-safe teal), `--signal` (saffron);
severity `--sev-{critical,major,minor,advisory}` (fills/pins), `-text` (text-safe), `-tint` (chip background);
`--ok --ok-text --ok-tint`. Spacing `--s-1..7` = 4/8/12/16/24/32/48. Radius `--r-sm/md/lg/pill`. Shadow `--sh-1..3`.
Motion `--d-fast 120ms --d-base 200ms --d-slow 320ms --ease`. Type `--font-ui --font-display --font-mono`
(system stacks only, no remote fonts; use `.tnum` for chainages and figures).
Theme: `<html data-theme="light|dark">` forces; none = follows the OS. Toggle with `useTheme()/setTheme()`.

## Motion rules
Purposeful, 120-320 ms, ease-out. Page change = fade+rise (`<PageTransition>`), lists = `<Reveal>` / staggered,
numbers = `<CountUp>`, hero route line draws once. Everything degrades under `prefers-reduced-motion`
(global CSS rule + `usePrefersReducedMotion()`): final state shown instantly.

## Accessibility
Skip-link, landmarks (header/nav/main/footer), `aria-current` on nav, 44 px targets (`.btn`, `.tab`, `.nav a`; `size="sm"`
is 36 px for dense toolbars only), visible 3 px focus ring, dialogs trap focus + Esc, severity = colour + icon + label.

Checked with axe-core 4 (rule sets wcag2a, wcag2aa, wcag21a/aa, wcag22aa and best-practice) on every route in light and
dark theme, on every Review tab and on the open evidence drawer: 0 critical, 0 serious, 0 moderate issues at release.
Rules learned along the way: an accessible name must contain the visible text as whole words ("Notifications, 8 unread",
not "Notifications (8 unread)"); a dialog is a `div`, not an `aside`; headings inside the drawer continue under its `h2`
(use `h3`); every scrolling `role="region"` on a page needs its own label; map clusters are spaced at least 92 px apart
so each target stays 24 px clear. Forced-colours mode is handled for the verdict stats, meters, toasts and attention
groups (outline/border with `CanvasText`/`Highlight`); chart series also differ by shape or label, never colour alone.
Reduced motion: every animation has a `prefers-reduced-motion` branch (count-ups show the final value, the route
line is drawn at once). Toasts are `role="status"` (errors `role="alert"`).

## Component catalogue (`import {...} from "../app/ui"`)
- `Button {variant primary|secondary|ghost|signal|danger, size, icon, iconOnly+label, loading, href}`
- `Card {interactive, flat}`; `Chip {tone, icon, onRemove}`; `SeverityChip {sev, count}`; `Badge {count}`
- `Tabs {tabs, value, onChange}` + `TabPanel`; `Drawer {open,onClose,title,wide,footer}`; `Modal`; `Tooltip {text}`
- `ToastProvider` (mounted in App) + `useToast()(text,{tone,onClick})`
- `Skeleton`, `EmptyState {icon,title,action}`, `Callout {tone info|warn|error}`, `Field`, `Meter`, `Icon {name}` (registry in `ui/Icon.jsx`; add names there)
- Shell extras: `RecentAnalyses {kind, limit, onOpen}`, `useOfficer()` -> `{..., level 1..4, isFinal}`, `useSystemStatus()`, `Logo`, `Wordmark`
- Motion: `Reveal Stagger CountUp PageTransition useInView usePrefersReducedMotion`

## Data and i18n
`api.get/post/patch/del` (officer headers automatic), `pollJob(id,onTick)`, `useApi(url)`. Write English in JSX; add Hindi to
`app/hi.json` keyed by the exact English text (patterns for numeric strings live in `i18n.js`). Document-derived text is not translated.

## Build
`NODE_PATH=<npmtools>/node_modules ESBUILD=<npmtools>/node_modules/.bin/esbuild sh ui/build.sh` -> `ui/dist` (ESM, code-split
pages in `dist/chunks`, `main.css`). Optional `VENDOR_DIR` or `src/vendor` is copied to `dist/vendor` (for Leaflet etc.).
