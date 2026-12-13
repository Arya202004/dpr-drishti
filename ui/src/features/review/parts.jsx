/**
 * @module   features/review/parts
 * @layer    ui
 * @stability stable
 *
 * Small pieces shared by the review workspace screens (Overview, Observations, Documents, History, Decision).
 * Shared UI for the whole application (GradeMark, ObsLink, Ch, Segmented) lives in app/components.
 *
 *   <Evidence value="Rs 52.69 crore" />             value with its numbers in bold tabular figures
 *   <Disclosure head="Why Critical" first="About Rs 8.4 crore ..." more="More">body</Disclosure>
 *   <Field label id error>control</Field>          label + control + inline error (forms of B5 / B10)
 *   <ReasonSelect codes={[{code,label}]} value onChange id />
 *   useFocusOnMount(ref)                           moves focus into an inline form when it opens
 */
import { useEffect } from "react";
import { t } from "../../app/i18n";
import { evidenceParts } from "./model";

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

/** Focus the first control inside `ref` once (an inline form that just opened). */
export function useFocusOnMount(ref) {
  useEffect(() => { ref.current?.querySelector("select, textarea, input, button")?.focus(); }, [ref]);
}

/**
 * The origin chip of an observation: "Reference analysis, for officer review", "Machine finding, for officer review" or "Officer
 * observation" (PRV-01, PRV-02, PRV-04); a finding the engine is unsure of gets a second chip, "Needs officer check" (PRV-03).
 * Chips only; the explanation is in Help, /guide and the export notes.
 */
export function ProvenanceChips({ obs }) {
  const p = obs.provenance || { kind: "reference" };
  const id = { reference: "PRV-01", machine: "PRV-02", officer: "PRV-04" }[p.kind] || "PRV-01";
  return (
    <span className="prv" data-origin={p.kind}>
      <span className="prv__chip">{t(id)}</span>
      {p.needs_check ? <span className="prv__chip prv__chip--check">{t("PRV-03")}</span> : null}
    </span>
  );
}
