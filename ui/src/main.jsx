/**
 * @module   main
 * @layer    ui
 * @stability stable
 *
 * Entry point. Loads styles in cascade order, initialises i18n + theme, mounts <App/>.
 * Pages are code-split in app/App.jsx; heavy features (maps, 3D, charts) must be dynamic-imported by their pages.
 */
import { createRoot } from "react-dom/client";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/components.css";
import "./styles/home.css";
import "./app/i18n";
import "./app/theme";
import App from "./app/App.jsx";

createRoot(document.getElementById("root")).render(<App />);
