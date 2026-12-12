/**
 * @module   features/approval/charts
 * @layer    ui
 * @stability beta
 *
 * Tiny dependency-free SVG visuals for the approval views: severity donut, chainage heat-strip and a stacked
 * decision bar. Colours come from severity tokens; every visual has a text alternative (role="img" + aria-label)
 * and a legend, so colour is never the only channel.
 */
import { t } from "./t";

export const SEVS = ["Critical", "Major", "Minor", "Advisory"];
const col = s => `var(--sev-${s.toLowerCase()})`;

/** Donut of severity counts. @param {{counts:Record<string,number>, size?:number}} p */
export function SeverityDonut({ counts, size = 150 }) {
  const total = SEVS.reduce((a, s) => a + (counts[s] || 0), 0);
  const r = 52, C = 2 * Math.PI * r; let off = 0;
  const label = SEVS.map(s => `${counts[s] || 0} ${s}`).join(", ");
  return <div className="row" style={{ gap: "var(--s-4)", flexWrap: "nowrap" }}>
    <svg width={size} height={size} viewBox="0 0 140 140" role="img" aria-label={`${t("Severity mix")}: ${label}`} style={{ flex: "none" }}>
      <circle cx="70" cy="70" r={r} fill="none" stroke="var(--surface-3)" strokeWidth="18" />
      {total > 0 && SEVS.map(s => { const n = counts[s] || 0; if (!n) return null; const len = n / total * C; const el =
        <circle key={s} className="ap-arc" cx="70" cy="70" r={r} fill="none" stroke={col(s)} strokeWidth="18" strokeDasharray={`${len} ${C - len}`} strokeDashoffset={-off} transform="rotate(-90 70 70)" />;
        off += len; return el; })}
      <text x="70" y="68" textAnchor="middle" fontSize="24" fontWeight="700" fill="var(--text)" className="tnum">{total}</text>
      <text x="70" y="86" textAnchor="middle" fontSize="10" fill="var(--muted)">{t("observations")}</text>
    </svg>
    <ul className="stack" style={{ listStyle: "none", margin: 0, padding: 0, gap: 6 }}>
      {SEVS.map(s => <li key={s} className="row small" style={{ gap: 8 }}><i aria-hidden="true" style={{ width: 12, height: 12, borderRadius: 3, background: col(s) }} />
        <span className="tnum" style={{ minWidth: 22, fontWeight: 600 }}>{counts[s] || 0}</span><span className="muted">{t(s)}</span></li>)}
    </ul>
  </div>;
}

/** Heat-strip along the corridor; one cell per chainage bin, tinted by the worst severity. @param {{bins:object[]}} p */
export function HeatStrip({ bins }) {
  if (!bins || !bins.length) return <p className="small muted">{t("No observation carries a chainage, so there is nothing to place along the corridor.")}</p>;
  const worst = b => SEVS.find(s => b.counts[s]) || null;
  const summary = bins.filter(b => b.total).map(b => `${b.label}: ${b.total}`).join("; ");
  return <div>
    <div role="img" aria-label={`${t("Chainage heat-strip")}. ${summary}`} style={{ display: "flex", gap: 2, height: 34 }}>
      {bins.map((b, i) => { const w = worst(b); return <span key={i} title={`${b.label}: ${b.total}`} className="ap-cell"
        style={{ flex: 1, minWidth: 3, borderRadius: 3, background: w ? col(w) : "var(--surface-3)", opacity: w ? 1 : .6, animationDelay: Math.min(i * 12, 400) + "ms" }} />; })}
    </div>
    <div className="row tiny muted tnum" style={{ justifyContent: "space-between", marginTop: 4 }}>
      <span>{bins[0].label.split(" - ")[0]}</span><span>{bins[bins.length - 1].label.split(" - ")[1]}</span></div>
  </div>;
}

/** Stacked bar of parts. @param {{parts:{label:string,value:number,tone:string}[], label:string}} p tone = CSS colour */
export function StackBar({ parts, label }) {
  const total = parts.reduce((a, p) => a + p.value, 0) || 1;
  return <div>
    <div role="img" aria-label={`${label}: ${parts.map(p => `${p.value} ${p.label}`).join(", ")}`} style={{ display: "flex", height: 12, borderRadius: 8, overflow: "hidden", background: "var(--surface-3)" }}>
      {parts.map(p => p.value > 0 && <i key={p.label} style={{ width: p.value / total * 100 + "%", background: p.tone }} />)}</div>
    <div className="row tiny muted" style={{ gap: 12, marginTop: 4 }}>{parts.map(p => <span key={p.label}><i aria-hidden="true" style={{ display: "inline-block", width: 8, height: 8, borderRadius: 2, background: p.tone, marginRight: 4 }} />{t(p.label)} <b className="tnum">{p.value}</b></span>)}</div>
  </div>;
}
