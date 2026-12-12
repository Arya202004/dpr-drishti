/**
 * @module   features/charts/CategoryBars
 * @layer    ui
 * @stability stable
 *
 * Horizontal bars of observations per category, sorted by count, each bar stacked by severity. Bars start at
 * zero, labels sit directly on the bars (category above, total at the end). Animated with scaleX only.
 * Props: {findings: Array<{category?:string, severity?:string}>, max?: number}.
 */
import { useMemo } from "react";
import { SEVERITIES, sevVar } from "./severity";
import { DataTable } from "./shared";
import { useChartReveal } from "./useChartReveal";

const W = 360, ROW = 40, LEFT = 0, BAR_W = 300;

/** Group findings by category into [{name, total, by:{sev:n}}] sorted by total, folding the tail into "Other". */
export function groupByCategory(findings, max = 7) {
  const map = new Map();
  findings.forEach(f => {
    const k = f.category || "Uncategorised";
    const g = map.get(k) || { name: k, total: 0, by: Object.fromEntries(SEVERITIES.map(s => [s, 0])) };
    g.total += 1;
    if (g.by[f.severity] != null) g.by[f.severity] += 1;
    map.set(k, g);
  });
  const all = [...map.values()].sort((a, b) => b.total - a.total || a.name.localeCompare(b.name));
  if (all.length <= max) return all;
  const head = all.slice(0, max - 1), rest = all.slice(max - 1);
  const other = { name: `Other (${rest.length} categories)`, total: 0, by: Object.fromEntries(SEVERITIES.map(s => [s, 0])) };
  rest.forEach(g => { other.total += g.total; SEVERITIES.forEach(s => { other.by[s] += g.by[s]; }); });
  return [...head, other];
}

export default function CategoryBars({ findings, max = 7 }) {
  const { ref, className } = useChartReveal();
  const groups = useMemo(() => groupByCategory(findings || [], max), [findings, max]);
  const top = Math.max(1, ...groups.map(g => g.total));
  const height = groups.length * ROW + 6;
  const label = "Observations by category: " + groups.map(g => `${g.name} ${g.total}`).join(", ");
  if (!groups.length) return <p className="viz-note">No observations to chart.</p>;
  return (
    <div>
      <svg ref={ref} className={`${className} cat`} viewBox={`0 0 ${W} ${height}`} role="img" aria-label={label}>
        <line className="axis" x1={LEFT} x2={LEFT} y1="0" y2={height - 6} />
        {groups.map((g, i) => {
          const y = i * ROW;
          let x = LEFT;
          return (
            <g key={g.name} transform={`translate(0 ${y})`}>
              <text x={LEFT + 2} y="12" fontSize="13" className="t-2">{g.name}</text>
              <g className="grow-x" style={{ transitionDelay: `${i * 60}ms` }}>
                {SEVERITIES.map(s => {
                  const w = (g.by[s] / top) * BAR_W;
                  if (!w) return null;
                  const r = <rect key={s} x={x} y="18" width={Math.max(2, w)} height="14" fill={sevVar(s)} stroke="var(--surface)" strokeWidth="1" />;
                  x += w;
                  return r;
                })}
              </g>
              <text className="fade tnum" x={LEFT + (g.total / top) * BAR_W + 6} y="30" fontSize="13" fontWeight="700"
                style={{ transitionDelay: `${400 + i * 60}ms` }}>{g.total}</text>
            </g>
          );
        })}
      </svg>
      <p className="viz-note">Bars are stacked by severity (Critical, Major, Minor, Advisory from the left).</p>
      <DataTable columns={["Category", "Total", ...SEVERITIES]} rows={groups.map(g => [g.name, g.total, ...SEVERITIES.map(s => g.by[s])])} />
    </div>
  );
}
