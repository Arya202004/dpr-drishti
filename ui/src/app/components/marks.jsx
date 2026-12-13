/**
 * @module   app/components/marks
 * @layer    ui
 * @stability stable
 *
 * Inline marks shared by the review workspace, the Corridor and the Register (mockups README "text tiers": inside
 * dense tables the grade is a glyph and a word in ink, not a tinted tag).
 *
 *   <GradeMark grade="Critical" />            glyph + word (shape carries the grade in greyscale)
 *   <GradeMark grade="Major" bare />          glyph only; the word is its accessible name and tooltip
 *   <ObsLink rid="753b2026a1" id="F-02" />    link to an observation's detail (push, NAVIGATION_IA 7.4)
 *   <ObsLink rid id grade title />            the same with the grade glyph before the id and the title as tooltip
 *   <Ch m={119700} />                         a chainage in monospace "119+700"; the accessible name says "Km 119+700"
 */
import { chainage, chainageShort } from "../format";
import { Link } from "./basic";
import Icon from "./Icon";

const GLYPH = { Critical: "critical", Major: "major", Minor: "minor", Advisory: "advisory" };

/**
 * Grade glyph and word.
 * @param {{grade: string, label?: string, bare?: boolean}} props  `label` replaces the word (a translated grade);
 *   `bare` shows the glyph alone with the word as its accessible name.
 */
export function GradeMark({ grade, label, bare = false }) {
  const g = GLYPH[grade] ? grade : "Advisory";
  if (bare) return <span className={`grade-mark grade-mark--${g}`} role="img" aria-label={grade} title={grade}><Icon name={GLYPH[g]} size={11} /></span>;
  return <span className={`grade-mark grade-mark--${g}`}><Icon name={GLYPH[g]} size={12} />{label || grade}</span>;
}

/**
 * Link to one observation of a review.
 * @param {{rid: string, id: string, grade?: string, title?: string, children?: any}} props  `grade` adds its glyph
 */
export function ObsLink({ rid, id, grade, title, children }) {
  return (
    <Link to={`/reviews/${rid}/observations/${encodeURIComponent(id)}`} className="obs-link" title={title ? `${id}: ${title}` : undefined}>
      {grade ? <GradeMark grade={grade} bare /> : null}{children || id}
    </Link>
  );
}

/**
 * A chainage in monospace without "Km"; the accessible name and tooltip carry the full form (FMT-01/02).
 * @param {{m: number, existing?: boolean, strong?: boolean, className?: string}} props
 */
export function Ch({ m, existing = false, strong = false, className = "" }) {
  if (m == null) return null;
  const full = chainage(m, existing);
  return <span className={`ch${strong ? " ch--strong" : ""} ${className}`.trim()} aria-label={full} title={full}>{chainageShort(m)}</span>;
}
