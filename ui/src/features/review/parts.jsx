/**
 * @module   features/review/parts
 * @layer    ui
 * @stability stable
 *
 * Small pieces shared by the review workspace screens (Overview, Observations, Documents, History, Decision).
 * Shared UI for the whole application lives in app/components; these are specific to the workspace hierarchy
 * (mockups README "text tiers": the grade is a glyph and a word in ink, not a tinted tag, inside dense tables).
 *
 *   <GradeMark grade="Critical" />                 glyph + word (shape carries the grade in greyscale)
 *   <ObsLink review={review} id="F-02" />           link to an observation's detail (push)
 *   <Evidence value="Rs 52.69 crore" />             value with its numbers in bold tabular figures
 *   <Disclosure head="Why Critical" first="About Rs 8.4 crore ..." more="More">body</Disclosure>
 *   <Field label id error>control</Field>          label + control + inline error (forms of B5 / B10)
 *   <ReasonSelect codes={[{code,label}]} value onChange id />
 *   useRoles()                                     GET /api/v2/roles, fetched once per session
 *   useFocusOnMount(ref)                           moves focus into an inline form when it opens
 */
import { useEffect, useState } from "react";
import { api } from "../../app/api";
import { Icon, Link } from "../../app/components";
import { evidenceParts } from "./model";

const GLYPH = { Critical: "critical", Major: "major", Minor: "minor", Advisory: "advisory" };

/**
 * Grade glyph and word.
 * @param {{grade: string, label?: string}} props  `label` replaces the word (e.g. a translated grade)
 */
export function GradeMark({ grade, label }) {
  return <span className={`rv-g rv-g--${grade}`}><Icon name={GLYPH[grade] || "advisory"} size={12} />{label || grade}</span>;
}

/** Link to one observation of the review (pushes history, NAVIGATION_IA 7.4). */
export function ObsLink({ review, id, children }) {
  return <Link to={`/reviews/${review.id}/observations/${encodeURIComponent(id)}`}>{children || id}</Link>;
}

/** A document value with its figures set in bold (mockup: "only the key values are in bold tabular figures"). */
export function Evidence({ value }) {
  return <>{evidenceParts(value).map((p, i) => (p.num ? <b key={i}>{p.text}</b> : <span key={i}>{p.text}</span>))}</>;
}

/**
 * Disclosure showing the first sentence when closed (mockup 05 "More" disclosures).
 * @param {{head: string, first?: string, more?: string, children: any, open?: boolean}} props
 */
export function Disclosure({ head, first, more = "More", children, open = false }) {
  return (
    <details className="od__disc" open={open || undefined}>
      <summary>
        <span className="od__dh">{head}</span>
        <span className="od__df">{first}</span>
        <span className="od__dm" aria-hidden="true">{more}</span>
      </summary>
      <div className="od__disc-body">{children}</div>
    </details>
  );
}

/** Label, control and an inline error message bound by id. */
export function Field({ label, id, error, help, children }) {
  return (
    <div className="rv-field">
      <label className="form-label" htmlFor={id}>{label}</label>
      {children}
      {help ? <div className="form-text" id={`${id}-help`}>{help}</div> : null}
      {error ? <div className="rv-err" role="alert">{error}</div> : null}
    </div>
  );
}

/** Select of reason codes; the code is shown with its label (COPY_DECK C2). */
export function ReasonSelect({ codes, value, onChange, id, placeholder = "Select" }) {
  return (
    <select id={id} className="form-select" value={value} onChange={e => onChange(e.target.value)}>
      <option value="">{placeholder}</option>
      {codes.map(c => <option key={c.code} value={c.code}>{c.code} - {c.label}</option>)}
    </select>
  );
}

let rolesPromise = null;
/** Role catalogue (reason codes, certificates, levels, recommendations), fetched once per session. */
export function useRoles() {
  const [cat, setCat] = useState(null);
  useEffect(() => {
    let live = true;
    rolesPromise = rolesPromise || api.get("/api/v2/roles").catch(e => { rolesPromise = null; throw e; });
    rolesPromise.then(c => live && setCat(c)).catch(() => {});
    return () => { live = false; };
  }, []);
  return cat;
}

/** Focus the first control inside `ref` once (an inline form that just opened). */
export function useFocusOnMount(ref) {
  useEffect(() => { ref.current?.querySelector("select, textarea, input, button")?.focus(); }, [ref]);
}
