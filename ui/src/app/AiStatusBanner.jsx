/**
 * @module   app/AiStatusBanner
 * @layer    ui
 * @stability stable
 *
 * Calm, global notice when the language-model enhancer is degraded or its quota is exhausted. The
 * product never errors out: rule-based review continues and saved analyses stay available.
 * Source: GET /api/system/status -> {ai:{state:"ok|degraded|exhausted", used_today, cap, resets_at}, ...}.
 * Polls every 60 s; a missing endpoint (404) or network failure renders nothing.
 */
import { useEffect, useState } from "react";
import { api } from "./api";
import { Icon } from "./ui";
import { hrefTo } from "./router";

/** Poll /api/system/status. @returns {object|null} the status payload. */
export function useSystemStatus() {
  const [s, setS] = useState(null);
  useEffect(() => {
    let live = true;
    const f = () => api.get("/api/system/status").then(d => live && setS(d && !d.error ? d : null)).catch(() => live && setS(null));
    f(); const t = setInterval(f, 60000); return () => { live = false; clearInterval(t); };
  }, []);
  return s;
}

/** Friendly local date-time for an ISO timestamp (falls back to the raw text). */
const resetLabel = iso => { const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }); };

export default function AiStatusBanner() {
  const st = useSystemStatus(); const ai = st?.ai;
  if (!ai || ai.state === "ok") return null;
  const exhausted = ai.state === "exhausted";
  return <div className={`ai-banner ${exhausted ? "exhausted" : ""}`} role="status">
    <Icon name="info" />
    <span>AI explanations paused — rule-based review continues; saved analyses are available{exhausted && ai.resets_at ? <span className="muted"> (daily quota resets {resetLabel(ai.resets_at)})</span> : null}</span>
    <a href={hrefTo("/history")}>Open saved analyses</a>
  </div>;
}
