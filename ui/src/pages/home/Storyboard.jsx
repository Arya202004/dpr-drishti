/**
 * @module   pages/home/Storyboard
 * @layer    ui
 * @stability stable
 *
 * The 5-stage storyboard strip: Upload -> Understand -> Verify -> Decide -> Approve. Each stage names its
 * purpose; stages 3, 4 and 5 double as tour targets (data-tour review / evidence / approval).
 */
import { Icon } from "../../app/ui";
import { Reveal } from "../../app/motion";

const TOUR = { Verify: "review", Decide: "evidence", Approve: "approval" };
const STAGES = [
  ["upload", "Upload", "DPR, schedules, drawings, BOQ, KMZ"],
  ["layers", "Understand", "Pages, tables, parameters read into structure"],
  ["shield", "Verify", "IRC / MoRTH rules and cross-document checks"],
  ["eye", "Decide", "Officer accepts or dismisses, with evidence"],
  ["verified", "Approve", "Four levels, hash-chained activity log"],
];

export default function Storyboard() {
  return <ol className="story" aria-label="How it works">
    {STAGES.map(([icon, name, text], i) => <Reveal as="li" delay={i * 70} key={name} data-tour={TOUR[name]} className="story-step">
      <span className="story-n">{i + 1}</span><Icon name={icon} size={22} /><b>{name}</b><span className="small muted">{text}</span></Reveal>)}
  </ol>;
}
