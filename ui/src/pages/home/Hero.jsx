/**
 * @module   pages/home/Hero
 * @layer    ui
 * @stability stable
 *
 * Home hero: headline, primary CTA slot, a map-like grid on which a survey route line draws itself with
 * observation pins popping along it, and count-up trust stats. All SVG/CSS; the draw animation is skipped
 * (line fully drawn) under reduced motion via home.css.
 *
 * Props: children (CTA buttons).
 */
import { CountUp } from "../../app/motion";
import { useBenchmark } from "../../app/useBenchmark";

/** Stat tiles; the first one is read live from the scored sample analysis (empty until one is stored). */
const statsFor = B => [
  B ? { v: B.extended_found ?? B.found, of: "/ " + (B.extended_total ?? B.total), label: "planted defects found in the built-in sample (known misses shown)" }
    : { v: 0, label: "planted-defect score appears once a sample analysis is stored", text: "-" },
  { v: 100, suffix: "%", label: "of observations cite page, table or clause" },
  { v: 4, label: "approval levels with a tamper-evident log" },
  { v: 0, label: "automatic approvals - the officer decides" },
];

function RouteArt() {
  return <svg className="hero-art" viewBox="0 0 600 300" aria-hidden="true" preserveAspectRatio="xMidYMid slice">
    <defs><pattern id="hg" width="30" height="30" patternUnits="userSpaceOnUse"><path d="M30 0H0V30" fill="none" stroke="var(--hero-grid)" strokeWidth="1" /></pattern></defs>
    <rect width="600" height="300" fill="url(#hg)" />
    <path d="M-10 250C80 240 120 150 210 160S330 250 400 190 520 60 620 70" className="route-base" />
    <path d="M-10 250C80 240 120 150 210 160S330 250 400 190 520 60 620 70" className="route-line" pathLength="1" />
    {[[125, 190, "var(--sev-critical)"], [255, 192, "var(--sev-major)"], [400, 190, "var(--sev-advisory)"], [505, 105, "var(--sev-minor)"]].map(([x, y, c], i) =>
      <g key={i} className="route-pin" style={{ animationDelay: 1.1 + i * 0.35 + "s" }}><circle cx={x} cy={y} r="9" fill={c} opacity=".25" /><circle cx={x} cy={y} r="4.5" fill={c} /></g>)}
  </svg>;
}

export default function Hero({ children }) {
  const { B } = useBenchmark();
  const STATS = statsFor(B);
  return <section className="hero" aria-labelledby="hero-title">
    <RouteArt />
    <div className="hero-copy">
      <span className="chip accent">AI-assisted · officer-decided</span>
      <h1 id="hero-title">See the whole <span className="grad">DPR</span> clearly, before you sanction it.</h1>
      <p>Upload a Detailed Project Report and get an evidence-linked review in minutes: missing sections, IRC / MoRTH deviations, arithmetic and chainage errors, and cross-checks with schedules, drawings and BOQ. Every observation is for the officer to accept or dismiss.</p>
      <div className="row">{children}</div>
    </div>
    <dl className="stats">
      {STATS.map(s => <div key={s.label} className="stat"><dt>{s.text ? s.text : <CountUp value={s.v} />}{s.suffix || ""}{s.of && <small> {s.of}</small>}</dt><dd>{s.label}</dd></div>)}
    </dl>
    <p className="tiny muted hero-note">The sample benchmark is a self-made test document, not a statistical claim about real-world accuracy.</p>
  </section>;
}
