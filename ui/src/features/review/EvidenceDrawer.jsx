/**
 * @module   features/review/EvidenceDrawer
 * @layer    ui
 * @stability stable
 *
 * Slide-in evidence drawer for one observation: details + evidence list on the left, the highlighted
 * document page on the right, and a decision bar. Keyboard: A accept, D dismiss, J next, K previous, Esc
 * close (shortcuts are ignored while typing in a field). Focus is trapped inside and restored to the
 * opener by the Drawer primitive. "Explain with AI" asks the server for an evidence-grounded explanation
 * and degrades to a calm note when the language model is unavailable.
 *
 * Props: finding (current, from live run state), list (ordered findings used for J/K), onSelect(finding),
 * onClose, onDecide(finding, d), onUpdated(finding), runId, run, onGoTab(tabId) (opens a tab and closes the drawer).
 */
import { useCallback, useEffect, useState } from "react";
import { api, useApi } from "../../app/api";
import { Button, Drawer, SeverityChip, useToast } from "../../app/ui";
import DecisionBar from "./DecisionBar";
import LocateLinks from "./LocateLinks";
import EvidenceDetails from "./EvidenceDetails";
import PageViewer from "./PageViewer";
import { SEV_TEXT } from "./shared";

/** Index of the evidence item to open first: the submission itself, else the first one. */
const firstEvidence = f => Math.max(0, (f.evidence || []).findIndex(e => e.role === "target" || e.role === "dpr"));

/** Is a keyboard event aimed at a text field (where shortcuts must not fire)? */
const typing = e => /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable || !!e.target.closest?.(".modal");

/** "Explain with AI" button with its own busy state. */
function ExplainButton({ finding, runId, onUpdated }) {
  const { data: health } = useApi("/api/health");
  const { data: sys } = useApi("/api/system/status");
  const spent = sys?.ai && (sys.ai.state === "exhausted" || sys.ai.remaining === 0 || sys.ai.calls_per_run === 0);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  if (finding.ai_observation) return null;
  if (!health?.ai) return <p className="tiny muted">AI explanations are off on this server; the rule-based review is unaffected.</p>;
  const mine = sys?.ai?.visitor;
  if (mine?.state === "allowance_used") return <p className="tiny muted">You have used today's AI allowance ({mine.allowance} calls per visitor). This observation keeps its rule-based wording and saved AI wording stays available; your allowance renews when the daily quota resets.</p>;
  if (mine?.state === "reserve") return <p className="tiny muted">AI wording is paused for visitors today to keep a reserve for the team. The rule-based review and every saved analysis keep working.</p>;
  if (spent) return <p className="tiny muted">The AI wording allowance is used up for now. This observation keeps its rule-based wording; nothing else is affected.</p>;
  const run = async () => {
    setBusy(true);
    const res = await api.post(`/api/runs/${runId}/findings/${finding.id}/explain`).catch(e => ({ error: String(e.message || e) }));
    setBusy(false);
    if (res.error) toast(res.error, { tone: "error" }); else onUpdated(res);
  };
  return <div><Button variant="secondary" size="sm" icon="sparkles" loading={busy} onClick={run}>Explain with AI</Button>
    <span className="tiny muted"> Grounded in the evidence. Sends this observation's text excerpt to the AI model; {mine ? `${mine.remaining} of ${mine.allowance} AI calls left today for you.` : "uses part of today's AI allowance."}</span></div>;
}

/** @param {object} props see module header. */
export default function EvidenceDrawer({ finding, list, onSelect, onClose, onDecide, onUpdated, runId, run, onGoTab }) {
  const [evIndex, setEvIndex] = useState(() => firstEvidence(finding));
  useEffect(() => setEvIndex(firstEvidence(finding)), [finding.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const idx = list.findIndex(f => f.id === finding.id);
  const go = useCallback(step => { const n = list[idx + step]; if (n) onSelect(n); }, [list, idx, onSelect]);

  useEffect(() => {
    const onKey = e => {
      if (typing(e) || e.ctrlKey || e.metaKey || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === "a" && onDecide) { e.preventDefault(); onDecide(finding, "accept"); }
      else if (k === "d" && onDecide) { e.preventDefault(); onDecide(finding, "dismiss"); }
      else if (k === "j") { e.preventDefault(); go(1); }
      else if (k === "k") { e.preventDefault(); go(-1); }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [finding, go, onDecide]);

  const title = <span className="ed-title"><SeverityChip sev={finding.severity} /> <span style={{ color: SEV_TEXT[finding.severity] }} className="tnum">{finding.id}</span> <span className="ed-title-text">{finding.title}</span></span>;
  const footer = <DecisionBar finding={finding} position={idx >= 0 ? `${idx + 1} of ${list.length}` : ""} canPrev={idx > 0} canNext={idx >= 0 && idx < list.length - 1}
    onDecide={onDecide ? d => onDecide(finding, d) : undefined} onPrev={() => go(-1)} onNext={() => go(1)} />;
  return <Drawer open wide onClose={onClose} title={title} footer={footer}>
    <div className="ed-grid">
      <EvidenceDetails finding={finding} evidenceIndex={evIndex} onSelectEvidence={setEvIndex}
        aiSlot={<>{run && <LocateLinks finding={finding} run={run} onGo={onGoTab} />}{!(run && (run.showcase || run.pinned)) && <ExplainButton finding={finding} runId={runId} onUpdated={onUpdated} />}</>} />
      <PageViewer evidence={(finding.evidence || [])[evIndex]} />
    </div>
  </Drawer>;
}
