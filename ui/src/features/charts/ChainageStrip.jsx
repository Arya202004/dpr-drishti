/**
 * @module   features/charts/ChainageStrip
 * @layer    ui
 * @stability stable
 *
 * Observations along the corridor: one stacked column per chainage bin (from `/api/runs/<id>/timeline`),
 * heights = number of observations, colours = severity, with a chainage axis underneath. Bins that hold
 * observations are keyboard-focusable; choosing one lists its observations as buttons that open the finding.
 * States the denominator honestly ("8 of 56 observations quote a chainage").
 * Props: {timeline, run, onOpenFinding}.
 */
import { useMemo, useState } from "react";
import { SEVERITIES, sevVar, findingById } from "./severity";
import { DataTable, SevGlyph } from "./shared";
import { useChartReveal } from "./useChartReveal";

const W = 760, H = 164, PAD_L = 8, PAD_R = 8, BASE = 118, MAXH = 92;

/** Chainage in metres to "12+400". */
const fmt = m => `${Math.floor(m / 1000)}+${String(Math.round(m % 1000)).padStart(3, "0")}`;
const worst = counts => SEVERITIES.find(s => counts[s] > 0);

export default function ChainageStrip({ timeline, run, onOpenFinding }) {
  const { ref, className } = useChartReveal();
  const [sel, setSel] = useState(null);
  const bins = timeline?.bins || [];
  const topCount = Math.max(1, ...bins.map(b => b.total));
  const bw = bins.length ? (W - PAD_L - PAD_R) / bins.length : 0;
  const filled = useMemo(() => bins.filter(b => b.total > 0), [bins]);
  const label = `Observations along the corridor from chainage ${fmt(timeline?.range?.[0] ?? 0)} to ${fmt(timeline?.range?.[1] ?? 0)}. `
    + `${timeline?.located ?? 0} of ${timeline?.total ?? 0} observations quote a chainage.`;
  if (!bins.length) {
    return <p className="viz-note">None of the {timeline?.total ?? 0} observations quotes a chainage, so they cannot be placed along the corridor.</p>;
  }
  const ticks = Array.from({ length: Math.min(6, bins.length) }, (_, i) => Math.round((i * (bins.length - 1)) / Math.max(1, Math.min(6, bins.length) - 1)));
  const open = id => onOpenFinding && onOpenFinding(findingById(run, id));
  const activate = (b, e) => { if (e.type === "keydown" && e.key !== "Enter" && e.key !== " ") return; e.preventDefault(); setSel(b); };
  return (
    <div>
      <div className="strip-scroll" tabIndex={0} role="region" aria-label="Chainage strip (scrolls sideways when wide)"><svg ref={ref} className={className} viewBox={`0 0 ${W} ${H}`} role="group" aria-label={label}>
        <line className="axis" x1={PAD_L} x2={W - PAD_R} y1={BASE} y2={BASE} />
        {bins.map((b, i) => {
          const x = PAD_L + i * bw;
          if (!b.total) return <line key={i} className="grid-line" x1={x + bw / 2} x2={x + bw / 2} y1={BASE - 3} y2={BASE} />;
          let y = BASE;
          const cell = (
            <g className="grow-y" style={{ transitionDelay: `${Math.min(i, 40) * 18}ms` }}>
              {SEVERITIES.map(s => {
                const h = (b.counts[s] / topCount) * MAXH;
                if (!h) return null;
                y -= h;
                return <rect key={s} x={x + 1} y={y} width={Math.max(3, bw - 2)} height={h} fill={sevVar(s)} stroke="var(--surface)" strokeWidth=".8" />;
              })}
            </g>
          );
          return (
            <g key={i} className="hit" tabIndex={0} role="button" aria-label={`${b.label}: ${b.total} observation${b.total > 1 ? "s" : ""}, worst ${worst(b.counts)}`}
              onClick={e => activate(b, e)} onKeyDown={e => activate(b, e)}>
              <rect className="focus-ring" x={x - 1} y={BASE - MAXH - 4} width={Math.max(5, bw) + 2} height={MAXH + 8} rx="3" />
              {cell}
              <text className="fade tnum" x={x + bw / 2} y={BASE - (b.total / topCount) * MAXH - 6} textAnchor="middle" fontSize="11" fontWeight="700">{b.total}</text>
            </g>
          );
        })}
        {ticks.map(i => (
          <g key={i}>
            <line className="axis" x1={PAD_L + i * bw + bw / 2} x2={PAD_L + i * bw + bw / 2} y1={BASE} y2={BASE + 5} />
            <text className="t-muted tnum" x={Math.min(W - 24, Math.max(24, PAD_L + i * bw + bw / 2))} y={BASE + 20} textAnchor="middle" fontSize="11">{fmt(bins[i].start_m)}</text>
          </g>
        ))}
        <text className="t-muted" x={W - PAD_R} y={H - 2} textAnchor="end" fontSize="10.5">chainage (km+m), bins of {timeline.bin_m} m</text>
      </svg></div>
      <p className="viz-note">
        <b>{timeline.located} of {timeline.total}</b> observations quote a chainage and are placed here;{" "}
        {timeline.unlocated} are not tied to a location. Select a column to list its observations.
      </p>
      {sel && (
        <div className="strip-pick" role="group" aria-label={`Observations in ${sel.label}`}>
          <strong style={{ fontSize: 13, alignSelf: "center" }} className="tnum">{sel.label}:</strong>
          {sel.ids.map(id => {
            const f = findingById(run, id);
            return (
              <button key={id} type="button" onClick={() => open(id)}>
                <SevGlyph sev={f.severity} /> <span className="tnum">{id}</span>
                <span className="t">{f.title}</span>
              </button>
            );
          })}
        </div>
      )}
      <DataTable columns={["Chainage range", "Total", ...SEVERITIES]} rows={filled.map(b => [b.label, b.total, ...SEVERITIES.map(s => b.counts[s])])} />
    </div>
  );
}
