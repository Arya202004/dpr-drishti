/**
 * @module   features/review/FlowStepper
 * @layer    ui
 * @stability stable
 *
 * The 5-step review flow (verify -> supporting documents -> cross-check -> summary -> approval), drawn as a slim
 * single row (a horizontally scrollable strip on phones). Completion gating lives in `computeFlow` (shared.js):
 * step 1 is done only when every DPR observation has an officer decision. Each step jumps to its tab or page.
 *
 * Props: run, tab (active tab id), onGoTab(tabId), onGoLibrary().
 */
import { Icon } from "../../app/ui";
import { computeFlow } from "./shared";

const MARK = { done: "check", bad: "close" };

/** @param {{run:object, tab:string, onGoTab:(id:string)=>void, onGoLibrary:()=>void}} props */
export default function FlowStepper({ run, tab, onGoTab, onGoLibrary }) {
  const steps = computeFlow(run, tab);
  const go = step => (step.target === "library" ? onGoLibrary() : onGoTab(step.target));
  return <nav className="flow compact" aria-label="Review progress">
    <ol>
      {steps.map((s, i) => <li key={s.id} className={`flow-step ${s.state}`}>
        <button type="button" onClick={() => go(s)} aria-current={s.state === "active" ? "step" : undefined}>
          <span className="flow-dot">{MARK[s.state] ? <Icon name={MARK[s.state]} size={14} /> : i + 1}</span>
          <span className="flow-text"><strong>{s.label}</strong><span className="tiny muted">{s.sub}</span></span>
        </button>
      </li>)}
    </ol>
  </nav>;
}
