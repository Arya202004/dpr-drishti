/**
 * @module   features/charts/shared
 * @layer    ui
 * @stability stable
 *
 * Small React pieces reused by the visual features: severity glyph, skeleton, error note, collapsible data table
 * (the text alternative that accompanies every chart), and a hook that injects the shared styles.
 *
 * Side effects: injects the shared stylesheet once.
 */
import { Callout, Skeleton } from "../../app/ui";
import { SEV_META, sevVar } from "./severity";
import { useStyles } from "./injectStyles";
import { VIZ_CSS, VIZ_CSS_ID } from "./vizStyles";

/** Mount once per feature root so shared classes exist. */
export function useVizStyles() { useStyles(VIZ_CSS_ID, VIZ_CSS); }

/**
 * Severity marker: shape + glyph + optional label (never colour alone).
 * @param {{sev:string, size?:number, label?:boolean}} props
 */
export function SevGlyph({ sev, size = 16, label = false }) {
  const m = SEV_META[sev] || SEV_META.Advisory;
  return (
    <span className="viz-sevtag" style={{ color: `var(${m.text})` }}>
      <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
        <path d={m.path} fill={sevVar(sev)} stroke="var(--surface)" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
      {label ? sev : <span className="sr-only">{sev}</span>}
    </span>
  );
}

/** Placeholder shown while a feature loads its data. */
export function VizSkeleton({ height = 260, label = "Loading" }) {
  return (
    <div className="viz-skel" role="status" aria-label={label}>
      <Skeleton h={22} w="40%" />
      <Skeleton h={height} />
      <Skeleton h={14} w="70%" />
    </div>
  );
}

/** Error / unavailable note that never blocks the rest of the page. */
export function VizError({ children, tone = "warn" }) {
  return <Callout tone={tone}>{children}</Callout>;
}

/**
 * Collapsible table version of a chart, for screen readers and exact values.
 * @param {{summary:string, columns:string[], rows:Array<Array<string|number>>}} props
 */
export function DataTable({ summary = "Show as table", columns, rows }) {
  return (
    <details className="viz-details">
      <summary>{summary}</summary>
      <div className="viz-table-wrap" tabIndex={0} role="region" aria-label="Chart data table" style={{ marginTop: 8 }}>
        <table className="viz-table">
          <thead><tr>{columns.map((c, i) => <th key={c} className={i ? "num" : ""} scope="col">{c}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={j ? "num" : ""}>{v}</td>)}</tr>)}</tbody>
        </table>
      </div>
    </details>
  );
}

/**
 * Download a CSV built in the browser (UTF-8 BOM so spreadsheet apps read Devanagari/units correctly).
 * @param {string} filename File name.
 * @param {Array<Array<unknown>>} rows Header row first.
 */
export function downloadCsv(filename, rows) {
  const q = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const text = "﻿" + rows.map(r => r.map(q).join(",")).join("\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
