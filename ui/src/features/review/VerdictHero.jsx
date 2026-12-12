/**
 * @module   features/review/VerdictHero
 * @layer    ui
 * @stability stable
 *
 * Hero card at the top of the Review page: animated verdict (icon, label, reason), the package verdict
 * when supporting documents were cross-validated, count-up severity statistics and an officer-decision
 * progress meter. The verdict is advisory; the wording never says "approved" or "rejected".
 *
 * Props: run (run payload). Side effects: none (navigation links only).
 */
import { CountUp } from "../../app/motion";
import { Button, Icon, Meter, SeverityChip, Tooltip } from "../../app/ui";
import { hrefTo } from "../../app/router";
import { SEVERITIES, SEV_FILL, VERDICT_STYLE, countBySeverity, scopeOf } from "./shared";

/** One animated severity statistic. */
function SeverityStat({ sev, value }) {
  return <div className="vh-stat" style={{ "--c": SEV_FILL[sev] }}>
    <strong className="vh-num"><CountUp value={value} duration={900} /></strong>
    <SeverityChip sev={sev} />
  </div>;
}

/** Package-level verdict line (verdict including supporting documents). */
function PackageVerdict({ pkg }) {
  const style = VERDICT_STYLE[pkg.state] || VERDICT_STYLE.revise;
  return <div className="vh-package" style={{ "--c": style.color }}>
    <Icon name={style.icon} />
    <div><strong style={{ color: style.text }}>{pkg.label}</strong>
      <span className="small muted"> {pkg.reason}{pkg.stale ? " (re-run cross-validation to refresh)" : ""}</span></div>
  </div>;
}

/** @param {{run: object}} props */
export default function VerdictHero({ run }) {
  const v = run.verdict;
  if (!v) return null;
  const style = VERDICT_STYLE[v.state] || VERDICT_STYLE.revise;
  const dpr = run.findings.filter(f => scopeOf(f) === "dpr");
  const counts = countBySeverity(dpr);
  const decided = dpr.filter(f => f.decision).length;
  const ratio = dpr.length ? decided / dpr.length : 1;
  return <section className="vh card" style={{ "--c": style.color }} aria-label="Verification result">
    <div className="vh-main">
      <div className={`vh-badge ${v.state}`} aria-hidden="true"><Icon name={style.icon} size={34} /></div>
      <div className="vh-copy">
        <div className="tiny muted vh-eyebrow">Result of the IRC / MoRTH-based verification (indicative; the officer decides)</div>
        <h2 className="vh-label" style={{ color: style.text }}>{v.label}</h2>
        <p className="vh-reason">{v.reason}</p>
        <p className="tiny muted">{v.basis}</p>
        {v.package && <PackageVerdict pkg={v.package} />}
      </div>
      <div className="vh-stats">{SEVERITIES.map(s => <SeverityStat key={s} sev={s} value={counts[s]} />)}</div>
    </div>
    <div className="vh-foot">
      <div className="vh-progress">
        <div className="row small"><strong className="tnum">{decided} / {dpr.length}</strong><span className="muted">DPR observations decided by the officer</span>
          <Tooltip text="Nothing is approved automatically: every observation waits for an officer decision."><Icon name="info" size={15} /></Tooltip></div>
        <Meter value={ratio} label="Officer decisions recorded" />
      </div>
      <div className="row no-print">
        <Button variant="secondary" size="sm" icon="book" href={hrefTo(`/standards?run=${run.id}`)}>Add IRC / MoRTH rule template</Button>
        <Button variant="secondary" size="sm" icon="report" href={hrefTo(`/report/${run.id}`)}>Review report</Button>
      </div>
    </div>
  </section>;
}
