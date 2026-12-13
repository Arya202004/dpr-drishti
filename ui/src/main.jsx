/**
 * @module   main
 * @layer    ui
 * @stability stable
 *
 * Entry point: loads the three style layers in cascade order (tokens, base, components) and mounts <App/>.
 * Pages and feature screens are code-split (see app/App.jsx and pages/Review.jsx).
 */
import { createRoot } from "react-dom/client";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/components.css";
import App from "./app/App.jsx";

createRoot(document.getElementById("root")).render(<App />);
