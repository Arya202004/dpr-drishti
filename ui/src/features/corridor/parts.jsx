/**
 * @module   features/corridor/parts
 * @layer    ui
 * @stability stable
 *
 * Small pieces shared by the Corridor and Register screens (both owned by this feature area; not app-wide).
 *
 *   <StateWords state label />            agreement symbol + words (COPY_DECK A2.6; colour never the only signal)
 *   <Sym state />                         the symbol alone (in tight cells; its words are in the title)
 *   <GradeGlyph grade size />             observation grade shape (diamond, triangle, dot, bar) as inline SVG
 *   <Segmented label items value onChange />   segmented buttons (COR-05, REG section switch); role "radiogroup"
 *   <Ch m existing />                     a chainage in monospace "119+700" (Km prefix in the accessible name)
 *   <RefLink refs id short />             SourceRef by ref id from the payload's ref table
 *   <ObsLink rid o />                     observation id link with its grade glyph and title in the tooltip
 */
import { SourceRef } from "../../app/components";
import { Link } from "../../app/components";
import { chainage } from "../../app/format";
import { SYMBOL, gradeOf, kind } from "./model";

export function Sym({ state, title }) {
  return <span className={`cor-sym cor-sym--${kind(state)}`} title={title} aria-hidden={title ? undefined : "true"}>{SYMBOL[state] || "?"}</span>;
}

export function StateWords({ state, label }) {
  return <span className={`cor-state cor-state--${kind(state)}`}><Sym state={state} />{label}</span>;
}

const GRADE_PATH = {
  Critical: h => `M${h} 0 L${2 * h} ${h} L${h} ${2 * h} L0 ${h}Z`,
  Major: h => `M${h} 0 L${2 * h} ${2 * h} L0 ${2 * h}Z`,
};
export function GradeGlyph({ grade, size = 10 }) {
  const h = size / 2;
  const g = grade || "Advisory";
  return (
    <svg className={`cor-grade cor-grade--${g.toLowerCase()}`} width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
      {GRADE_PATH[g] ? <path d={GRADE_PATH[g](h)} /> : g === "Minor" ? <circle cx={h} cy={h} r={h * 0.9} /> : <rect x="0" y={h - 1.6} width={size} height="3.2" />}
    </svg>
  );
}

export function Segmented({ label, items, value, onChange, size }) {
  const onKey = e => {
    const i = items.findIndex(it => it.id === value);
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const next = items[(i + d + items.length) % items.length];
    onChange(next.id, { replace: true });
    requestAnimationFrame(() => e.currentTarget.querySelector(`[data-id="${CSS.escape(next.id)}"]`)?.focus());
  };
  return (
    <div className={`cor-seg${size === "sm" ? " cor-seg--sm" : ""}`} role="radiogroup" aria-label={label} onKeyDown={onKey}>
      {items.map(it => (
        <button key={it.id} type="button" role="radio" data-id={it.id} aria-checked={it.id === value} tabIndex={it.id === value ? 0 : -1}
          title={it.title} onClick={() => onChange(it.id)}>
          {it.label}{it.count != null ? <b className="cor-seg__n">{it.count}</b> : null}
        </button>
      ))}
    </div>
  );
}

/** "119+700" in monospace; the accessible name carries "Km" (FMT-01). */
export function Ch({ m, existing = false, strong = false, className = "" }) {
  if (m == null) return null;
  const full = chainage(m, existing);
  return <span className={`cor-ch${strong ? " cor-ch--strong" : ""} ${className}`} aria-label={full} title={full}>{full.replace(/^Km /, "").replace(" (existing)", "")}</span>;
}

export function RefLink({ refs, id, short = false }) {
  const r = id && refs[id];
  return r ? <SourceRef ref_={r} short={short} /> : null;
}

export function ObsLink({ rid, o, glyph = true }) {
  if (!o) return null;
  return (
    <Link to={`/reviews/${rid}/observations/${o.id}`} className="cor-obs" title={`${o.id}: ${o.title}`}>
      {glyph ? <GradeGlyph grade={gradeOf(o)} /> : null}{o.id}
    </Link>
  );
}
