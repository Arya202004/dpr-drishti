/**
 * @module   features/review/VerdictHero
 * @layer    ui
 * @stability stable
 *
 * Compact hero at the top of the Review page (about 150 px tall so the tabs sit above the fold on a laptop):
 * verdict, one-line reason, severity counts and the officer-decision meter. All numbers come from `runCounts`
 * (counts.js); the scope ("54 DPR + 2 cross-document = 56") is always spelled out. The verdict is advisory;
 * the wording never says "approved" or "rejected". A slim sticky copy of these figures is `SummaryBar`.
 *
 * Props: run (run payload). Side effects: none (navigation links only).
 */
import { CountUp } from "../../app/motion";
import { Button, Icon, Meter, SeverityChip, Tooltip } from "../../app/ui";
import { hrefTo } from "../../app/router";
import { SEVERITIES, SEV_FILL, VERDICT_STYLE } from "./shared";
import { runCounts, scopeLabel } from "./counts";

/** One animated severity statistic. */
const SeverityStat = ({ sev, value }) => <div className="vh-stat" style={{ "--c": SEV_FILL[sev] }}>
  <strong className="vh-num"><CountUp value={value} duration={600} /></strong><SeverityChip sev={sev} /></div>;

/** Package-level verdict line (verdict including supporting documents). */
function PackageVerdict({ pkg }) {
  const style = VERDICT_STYLE[pkg.state] || VERDICT_STYLE.revise;
  return <div className="vh-package" style={{ "--c": style.color }}><Icon name={style.icon} size={16} />
    <div><strong style={{ color: style.text }}>{pkg.label}</strong><span className="small muted"> {pkg.reason}{pkg.stale ? " (re-run cross-validation to refresh)" : ""}</span></div></div>;
}

/** @param {{run: object}} props */
export default function VerdictHero({ run }) {
  const v = run.verdict;
  if (!v) return null;
  const style = VERDICT_STYLE[v.state] || VERDICT_STYLE.revise;
  const c = runCounts(run);
  return <section className="vh card compact" style={{ "--c": style.color }} aria-label="Verification result">
    <div className="vh-main">
      <div className={`vh-badge ${v.state}`} aria-hidden="true"><Icon name={style.icon} size={26} /></div>
      <div className="vh-copy">
        <div className="tiny muted vh-eyebrow">Indicative IRC / MoRTH result - the officer decides</div>
        <h2 className="vh-label" style={{ color: style.text }}>{v.label}</h2>
        <p className="vh-reason">{v.reason}</p>
        {v.package && <PackageVerdict pkg={v.package} />}
        {v.basis && <details className="vh-basis tiny muted"><summary>Basis of this result</summary>{v.basis}</details>}
      </div>
      <div className="vh-stats" role="group" aria-label={`Severity counts, ${scopeLabel(c)}`}>{SEVERITIES.map(s => <SeverityStat key={s} sev={s} value={c.dpr.bySev[s]} />)}</div>
    </div>
    <div className="vh-foot">
      <div className="vh-progress">
        <div className="row small"><strong className="tnum">{c.dpr.decided} / {c.dpr.n}</strong><span className="muted">DPR observations decided by the officer</span>
          <Tooltip text="Nothing is approved automatically: every observation waits for an officer decision."><Icon name="info" size={15} /></Tooltip>
          {c.cross.n > 0 && <span className="tiny muted">+ {c.cross.n} cross-document ({c.all.n} in total)</span>}</div>
        <Meter value={c.dpr.n ? c.dpr.decided / c.dpr.n : 1} label="Officer decisions recorded" />
      </div>
      <div className="row no-print">
        <Button variant="secondary" size="sm" icon="book" className="hide-sm" href={hrefTo(`/standards?run=${run.id}`)}>Add IRC / MoRTH rule template</Button>
        <Button variant="secondary" size="sm" icon="report" href={hrefTo(`/report/${run.id}`)}>Review report</Button>
      </div>
    </div>
  </section>;
}
