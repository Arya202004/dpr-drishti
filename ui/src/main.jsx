/**
 * @module   main
 * @layer    ui
 * @stability stable
 *
 * Entry point: loads the style layers in cascade order (tokens, base, components, then the feature styles of the
 * review workspace and the corridor) and mounts <App/>. Pages and feature screens are code-split (see app/App.jsx and
 * pages/Review.jsx); their CSS is imported here because the bundler does not load CSS of lazily loaded chunks, so all
 * styles are in main.css and no orphan chunk CSS is emitted.
 */
import { createRoot, hydrateRoot } from "react-dom/client";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/components.css";
import "./features/review/review.css";
import "./features/corridor/corridor.css";
import "./features/desk/desk.css";
import "./features/evaluator/evaluator.css";
import "./features/submission/submission.css";
import "./features/info/info.css";
import "./features/export/export.css";
import { getToken } from "./app/api";
import App from "./app/App.jsx";
import { getChosenLang } from "./app/i18n";

const root = document.getElementById("root");
// The server renders the entry screen into the page for a first visit in English; a returning visitor (a token is
// stored) or one who chose Hindi starts from the empty frame instead, because their first screen is not the rendered one.
if (root.hasAttribute("data-ssr") && !getToken() && getChosenLang() === "en") hydrateRoot(root, <App />);
else createRoot(root).render(<App />);
