/**
 * @module   features/corridor/parts
 * @layer    ui
 * @stability stable
 *
 * Small pieces used only by the Corridor and Register screens. Grade marks, observation links, chainages and
 * segmented buttons are app-wide (app/components: GradeMark, ObsLink, Ch, Segmented).
 *
 *   <StateWords state label />            agreement symbol + words (COPY_DECK A2.6; colour never the only signal)
 *   <Sym state title? />                  the symbol alone (in tight cells; its words are in the title)
 *   <RefLink refs id short />             SourceRef by ref id from the payload's ref table
 *   <PlacedRef o />                       the SourceRef that states an observation's placement (o.chainage.ref)
 *   <LensLine lens on onToggle />         the role-lens line (label, note, "Show everything" / back)
 */
import { SourceRef } from "../../app/components";
import { t } from "../../app/i18n";
import { SYMBOL, kind } from "./model";
import "./strings";

/**
 * Agreement symbol alone.
 * @param {{state: string, title?: string}} props  with `title` the symbol is announced, else it is decorative
 */
export function Sym({ state, title }) {
  return <span className={`cor-sym cor-sym--${kind(state)}`} title={title} aria-hidden={title ? undefined : "true"}>{SYMBOL[state] || "?"}</span>;
}

/**
 * Agreement symbol followed by its words.
 * @param {{state: string, label: string}} props
 */
export function StateWords({ state, label }) {
  return <span className={`cor-state cor-state--${kind(state)}`}><Sym state={state} />{label}</span>;
}

/**
 * SourceRef of a payload ref id (nothing when the id is missing or unknown).
 * @param {{refs: object, id?: string, short?: boolean}} props
 */
export function RefLink({ refs, id, short = false }) {
  const r = id && refs[id];
  return r ? <SourceRef ref_={r} short={short} /> : null;
}

/**
 * The SourceRef whose quote states where an observation is placed (R-SRC: every pin opens its source).
 * @param {{o: object, short?: boolean}} props  `o` a review observation with `chainage` set
 */
export function PlacedRef({ o, short = true }) {
  const r = o && o.chainage && (o.refs || []).find(x => x.ref_id === o.chainage.ref);
  return r ? <SourceRef ref_={r} short={short} /> : null;
}

/**
 * The role-lens line shared by the Corridor and the Register: what the lens shows and the switch to everything.
 * @param {{lens: object, on: boolean, onToggle: () => void}} props  `on` false when "Show everything" is active
 */
export function LensLine({ lens, on, onToggle }) {
  if (!lens || lens.id === "all" || !lens.label_id) return null;
  const label = t(lens.label_id);
  return (
    <div className="cor-lens" role="status">
      {on ? <><strong>{label}.</strong> {t(lens.note_id)}</> : <>{t("LNS-22")}</>}
      <button type="button" className="btn btn-link" onClick={onToggle}>{on ? t("LNS-20") : t("LNS-21", { label: label.toLowerCase() })}</button>
    </div>
  );
}
