/**
 * @module   app/PrivacyLine
 * @layer    ui
 * @stability stable
 *
 * One honest sentence, next to the Analyse button, about what leaves the server. It follows the live status:
 *  - AI on: short text excerpts only (never the files; page images only if the operator set AI_SEND_IMAGES=1);
 *  - AI off / paused / this visitor's allowance used: nothing is sent to any outside service.
 * Also says that AI is optional. Source: GET /api/system/status (`ai`, `privacy`).
 *
 * Props: none.
 */
import { Icon } from "./ui";
import { useSystemStatus } from "./AiStatus";
import { hrefTo } from "./router";

// One whole sentence per state, so the Hindi switch can translate each as a unit.
const PRIVACY_ON = "AI is on (optional): short text excerpts - never your files and no page images - go to Google's Gemini language model to read hard pages and word observations. Everything also works with AI off.";
const PRIVACY_ON_IMAGES = "AI is on (optional): short text excerpts and, because the operator enabled it, page images of drawings go to Google's Gemini language model. Your files themselves are never sent. Everything also works with AI off.";
const PRIVACY_OFF = "AI is off or paused: nothing from your documents is sent to any outside service. The rule-based review is complete on its own.";

/** @returns {JSX.Element|null} */
export default function PrivacyLine() {
  const st = useSystemStatus();
  if (!st) return null;
  const ai = st.ai || {}; const v = ai.visitor;
  const on = ai.enabled !== false && ai.state !== "exhausted" && (!v || v.state === "ok");
  const text = !on ? PRIVACY_OFF : st.privacy?.send_images ? PRIVACY_ON_IMAGES : PRIVACY_ON;
  return <p className="tiny muted privacy-line" data-ai={on ? "on" : "off"}><Icon name="shield" size={14} /> {text} <a href={hrefTo("/about/privacy")}>Exactly what is sent</a></p>;
}
