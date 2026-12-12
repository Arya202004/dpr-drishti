/**
 * @module   features/quality/StackBar
 * @layer    ui
 * @stability stable
 *
 * Single stacked horizontal bar with direct labels (name, count, share) under each part, used by the quality panel.
 * Animated with scaleX only; segments carry an inline text label so colour is never the only cue.
 * Props: {total:number, label:string, parts:Array<[name, count, cssVarName]>}.
 */
import { DataTable } from "../charts/shared";
import { useChartReveal } from "../charts/useChartReveal";
import { injectStyles } from "../charts/injectStyles";
import { CHART_CSS, CHART_CSS_ID } from "../charts/chartStyles";

injectStyles(CHART_CSS_ID, CHART_CSS);
injectStyles("viz-stackbar", `
.sb-legend { list-style: none; margin: var(--s-2) 0 0; padding: 0; display: flex; flex-wrap: wrap; gap: 4px var(--s-4); font-size: 13px; color: var(--text-2); }
.sb-legend li { display: inline-flex; align-items: center; gap: 6px; }
.sb-legend i { width: 11px; height: 11px; border-radius: 3px; display: inline-block; }
.sb-legend b { color: var(--text); }
`);

export function StackBar({ total, label, parts }) {
  const { ref, className } = useChartReveal();
  let x = 0;
  const W = 300;
  const aria = `${label}: ` + parts.map(p => `${p[0]} ${p[1]} of ${total}`).join(", ");
  return (
    <div>
      <svg ref={ref} className={className} viewBox={`0 0 ${W} 22`} role="img" aria-label={aria}>
        <g className="grow-x">
          {parts.map(([name, n, v]) => {
            const w = total ? (n / total) * W : 0;
            const r = w > 0 && <rect key={name} x={x} y="0" width={w} height="22" fill={`var(${v})`} stroke="var(--surface)" strokeWidth="1.5" />;
            x += w;
            return r;
          })}
        </g>
      </svg>
      <ul className="sb-legend">
        {parts.map(([name, n, v]) => (
          <li key={name}>
            <i style={{ background: `var(${v})` }} aria-hidden="true" />
            {name} <b className="tnum">{n}</b>
            <span className="tnum"> ({total ? Math.round((n / total) * 100) : 0}%)</span>
          </li>
        ))}
      </ul>
      <DataTable summary="Show as table" columns={["Group", "Count", "Share"]} rows={parts.map(p => [p[0], p[1], total ? `${Math.round((p[1] / total) * 100)}%` : "0%"])} />
    </div>
  );
}
