# DPR Drishti v2 - design foundation

The interface follows the redesign brief: one light theme, the government officer's perspective, colour only where it
carries meaning, Bootstrap semantics (navbar, breadcrumb, nav-tabs, table, dl, alert, badge, buttons, modal), one
primary action per view, and every fact from a document carrying its source reference (R-SRC).

* **Tokens:** `src/styles/tokens.css` is the single token file (colours with their computed WCAG contrast, type,
  4/8-point spacing, 12-column grid, row heights, radius, motion). Change a value there; components follow.
* **Components:** `src/app/components/` (contracts at the top of each file).
* **Screens and their contracts:** `src/README_V2.md`.
* **Motion:** `src/app/motion.js` - purposeful only, 120-240 ms, standard easing, all skipped under
  `prefers-reduced-motion`. No counting animations, no decorative loops.
* **Formats:** `src/app/format.js` - Indian grouping, Rs crore / lakh, `Km 162+950`, `13 Dec 2026, 14:05 IST`.

Build: `ui/build.sh` (esbuild) writes `ui/dist`, which the Flask app serves; unknown paths fall back to
`index.html`, so real URLs such as `/reviews/<id>/observations/F-04?src=r_0001` work after a reload.
