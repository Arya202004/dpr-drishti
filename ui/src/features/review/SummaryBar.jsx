/**
 * @module   features/review/SummaryBar
 * @layer    ui
 * @stability stable
 *
 * Slim summary (about 44 px) that slides in above the sticky tab strip once the hero has scrolled away:
 * verdict, the four severity counts and decided / total. It repeats the hero figures from the same selector.
 *
 * Props: run, show (true while the hero is out of view).
 */
import { Icon, SeverityChip } from "../../app/ui";
import { SEVERITIES, VERDICT_STYLE } from "./shared";
import { runCounts } from "./counts";

/** @param {{run:object, show:boolean}} props */
export default function SummaryBar({ run, show }) {
  const v = run.verdict; if (!v) return null;
  const style = VERDICT_STYLE[v.state] || VERDICT_STYLE.revise; const c = runCounts(run);
  return <div className={`sumbar ${show ? "on" : ""}`} aria-hidden={show ? undefined : true} hidden={!show}>
    <span className="sumbar-v" style={{ color: style.text }}><Icon name={style.icon} size={16} /> {v.label}</span>
    <span className="sumbar-c">{SEVERITIES.map(s => <SeverityChip key={s} sev={s} count={c.dpr.bySev[s]} />)}</span>
    <span className="small muted tnum sumbar-p">{c.dpr.decided}/{c.dpr.n} decided</span>
  </div>;
}
