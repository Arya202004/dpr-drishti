/**
 * @module   features/charts/ApprovalFunnel
 * @layer    ui
 * @stability stable
 *
 * Where the review stands. Top: the four approval levels with their state (done / current / waiting).
 * Below: an observation funnel (raised -> linked to evidence -> decided by the officer -> accepted), drawn as
 * centred bars with direct labels. The tool never approves; every step is an officer decision.
 * Props: {run}. Reads run.findings (decision, evidence) and run.approval.stages.
 */
import { Icon } from "../../app/ui";
import { DataTable } from "./shared";
import { useChartReveal } from "./useChartReveal";

const LEVELS = [
  { id: "piu", name: "Level 1", role: "PIU scrutiny" },
  { id: "ro", name: "Level 2", role: "Technical review" },
  { id: "hq", name: "Level 3", role: "Competent authority" },
  { id: "apex", name: "Level 4", role: "Final authority" },
];
const STATE = { current: ["In progress", "clock"], done: ["Completed", "ok"], pending: ["Waiting", "clock"] };

/** Normalise a stage record to current | done | pending. */
const stageState = (s, idx, current, overall) => {
  if (s?.status === "active" || (idx === current && overall === "in_progress")) return "current";
  if (idx < current || (s?.status && s.status !== "pending" && s.status !== "active")) return "done";
  return "pending";
};

export default function ApprovalFunnel({ run }) {
  const { ref, className } = useChartReveal();
  const findings = run?.findings || [];
  const n = findings.length;
  const linked = findings.filter(f => (f.evidence || []).length).length;
  const decided = findings.filter(f => f.decision === "accept" || f.decision === "dismiss").length;
  const accepted = findings.filter(f => f.decision === "accept").length;
  const steps = [
    ["Raised", n, "Observations produced by the review"],
    ["Linked to evidence", linked, "Cite a document, page and value"],
    ["Decided by officer", decided, "Accepted or dismissed"],
    ["Accepted", accepted, "Confirmed as valid"],
  ];
  const stages = run?.approval?.stages || [];
  const current = run?.approval?.current ?? 0;
  const W = 440, BAR = 30, GAP = 24, H = steps.length * (BAR + GAP);
  const label = "Review funnel: " + steps.map(s => `${s[0]} ${s[1]} of ${n}`).join(", ");
  return (
    <div>
      <div className="funnel-levels">
        {LEVELS.map((l, i) => {
          const st = stageState(stages[i], i, current, run?.approval?.state);
          return (
            <div key={l.id} className={`funnel-level ${st}`}>
              <small>{l.name}</small>
              <b>{l.role}</b>
              <div className="st"><Icon name={STATE[st][1]} size={13} />{STATE[st][0]}</div>
            </div>
          );
        })}
      </div>
      <svg ref={ref} className={`${className} funnel`} viewBox={`0 -16 ${W} ${H + 16}`} role="img" aria-label={label}>
        {steps.map(([name, v], i) => {
          const w = n ? Math.max(v ? 8 : 0, (v / n) * (W - 20)) : 0;
          return (
            <g key={name} transform={`translate(0 ${i * (BAR + GAP) + 12})`}>
              <g className="grow-x" style={{ transitionDelay: `${i * 90}ms`, transformOrigin: "center" }}>
                <rect x={(W - w) / 2} y="0" width={w} height={BAR} rx="5" fill={i === 3 ? "var(--ok)" : "var(--primary)"} opacity={1 - i * 0.14} />
              </g>
              <text className="fade tnum" x={W / 2} y={BAR / 2 + 5} textAnchor="middle" fontSize="13" fontWeight="700"
                style={{ fill: v / Math.max(1, n) > 0.25 ? "var(--on-primary)" : "var(--text)" }}>{v} of {n}</text>
              <text className="t-2" x="2" y="-5" fontSize="12.5">{name}</text>
            </g>
          );
        })}
      </svg>
      <p className="viz-note">Observations are advisory. Approval moves through four officer levels; nothing is approved automatically.</p>
      <DataTable columns={["Step", "Observations", "Out of"]} rows={steps.map(s => [s[0], s[1], n])} />
    </div>
  );
}
