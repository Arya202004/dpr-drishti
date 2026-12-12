/**
 * @module   features/charts/SeverityDonut
 * @layer    ui
 * @stability stable
 *
 * Donut of observations by severity with direct labels (name, count, share) instead of a legend.
 * Each row carries the severity shape glyph so it never relies on colour alone. Animated on mount with
 * stroke-dasharray only. Props: {counts: Record<severity,number>}. Accessible via role="img" and a data table.
 */
import { SEVERITIES, SEV_META, sevVar, sevTextVar } from "./severity";
import { DataTable } from "./shared";
import { useChartReveal } from "./useChartReveal";

const R = 52, C = 2 * Math.PI * R, GAP = 2;

export default function SeverityDonut({ counts }) {
  const { ref, className } = useChartReveal();
  const total = SEVERITIES.reduce((n, s) => n + (counts[s] || 0), 0);
  const label = total
    ? `Observations by severity, ${total} in total: ` + SEVERITIES.map(s => `${counts[s] || 0} ${s}`).join(", ")
    : "No observations";
  let start = 0;
  const arcs = SEVERITIES.map(s => {
    const n = counts[s] || 0;
    const len = total ? (n / total) * C : 0;
    const arc = { s, n, len: Math.max(0, len - (n && total > n ? GAP : 0)), start };
    start += len;
    return arc;
  });
  return (
    <div>
      <svg ref={ref} className={`${className} narrow`} viewBox="0 0 340 170" role="img" aria-label={label}>
        <g transform="translate(85 85) rotate(-90)">
          <circle r={R} fill="none" stroke="var(--surface-2)" strokeWidth="22" />
          {arcs.map(a => (
            <circle key={a.s} className="seg-arc" r={R} strokeWidth="22" stroke={sevVar(a.s)}
              strokeDasharray={className.includes("on") ? `${a.len} ${C - a.len}` : `0 ${C}`} strokeDashoffset={-a.start} />
          ))}
        </g>
        <text x="85" y="84" textAnchor="middle" fontSize="28" fontWeight="700" className="tnum">{total}</text>
        <text x="85" y="102" textAnchor="middle" fontSize="11" className="t-muted">observations</text>
        {arcs.map((a, i) => {
          const y = 34 + i * 34, m = SEV_META[a.s];
          return (
            <g key={a.s} transform={`translate(170 ${y})`} className="fade" style={{ transitionDelay: `${300 + i * 90}ms` }}>
              <path d={m.path} transform="translate(0 -14) scale(.9)" fill={sevVar(a.s)} stroke="var(--surface)" strokeWidth="1.5" strokeLinejoin="round" />
              <text x="26" y="0" fontSize="14" fontWeight="600" fill={sevTextVar(a.s)} style={{ fill: sevTextVar(a.s) }}>{a.s}</text>
              <text x="170" y="0" textAnchor="end" fontSize="16" fontWeight="700" className="tnum">{a.n}</text>
              <text x="170" y="13" textAnchor="end" fontSize="10.5" className="t-muted tnum">{total ? Math.round((a.n / total) * 100) : 0}%</text>
            </g>
          );
        })}
      </svg>
      <DataTable columns={["Severity", "Observations", "Share"]}
        rows={arcs.map(a => [a.s, a.n, total ? `${Math.round((a.n / total) * 100)}%` : "0%"])} />
    </div>
  );
}
