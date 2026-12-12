/**
 * @module   app/AiStatus
 * @layer    ui
 * @stability stable
 *
 * Header status chip for the optional language-model enhancer. Shown only when the AI is off, degraded or its
 * daily quota is exhausted (nothing at all when healthy). A click opens a popover that says precisely what
 * still works, so the product never looks broken and never contradicts "AI-assisted": the rule-based review
 * is complete on its own and the model only adds plain-language explanations.
 * Source: GET /api/system/status -> {ai:{state:"ok|degraded|exhausted", enabled, used_today, cap, resets_at}}.
 * Polls every 60 s; a missing endpoint renders nothing.
 */
import { useEffect, useRef, useState } from "react";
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

/** Chip label + explanation for each non-healthy state. */
function describe(ai) {
  if (ai.enabled === false) return { label: "Rules only", head: "AI explanations are not set up on this server",
    why: "No language-model key is configured, so observations carry rule-generated wording only." };
  if (ai.state === "exhausted") return { label: "AI quota used", head: "Today's AI quota is used up",
    why: `${ai.cap ? `${ai.used_today ?? 0} of ${ai.cap} AI calls were used today` : "No AI calls are allowed on this server right now"}${ai.resets_at ? `; the quota resets ${resetLabel(ai.resets_at)}` : ""}.` };
  return { label: "AI paused", head: "AI explanations are paused for now", why: "The language model is not answering right now. The server retries on its own." };
}

/** Header chip + popover; renders nothing while AI is healthy. */
export default function AiStatus() {
  const st = useSystemStatus(); const ai = st?.ai;
  const [open, setOpen] = useState(false); const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const out = e => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    const esc = e => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", out); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", out); document.removeEventListener("keydown", esc); };
  }, [open]);
  if (!ai || (ai.state === "ok" && ai.enabled !== false)) return null;
  const d = describe(ai);
  return <div className="menu-wrap ai-status" ref={box}>
    <button type="button" className={`ai-chip ${ai.state === "exhausted" ? "warn" : ""}`} aria-expanded={open} aria-controls="ai-pop" onClick={() => setOpen(!open)}>
      <Icon name="cpu" size={16} /><span className="ai-chip-t">{d.label}</span></button>
    {open && <div id="ai-pop" className="menu ai-pop" role="region" aria-label="AI status">
      <b>{d.head}</b>
      <p className="small">{d.why}</p>
      <p className="small"><b>Still working:</b> document reading, IRC / MoRTH checks, arithmetic and chainage checks, cross-document checks, the evidence drawer, approvals and all exports. Saved analyses open without any AI call.</p>
      <p className="small muted"><b>Not available:</b> the optional AI-written explanation of an observation.</p>
      <a className="small" href={hrefTo("/about")} onClick={() => setOpen(false)}>What the AI does and what it sends</a>
    </div>}
  </div>;
}
