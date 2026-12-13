/**
 * @module   features/review/ObservationForms
 * @layer    ui
 * @stability stable
 *
 * Inline forms of the Observation detail (COPY_DECK B5.1 re-grade, B5.2 dismiss, OBD-21 refer, OBD-23 remark, B5.3
 * proposal). Each opens in place under the action row (not a modal), holds the view's one primary while open, moves
 * focus into itself, closes with Cancel or Esc and reports the server's sentence when the record refuses the act.
 *
 *   <ObservationForm kind="dismiss|grade|refer|remark|propose_dismiss|propose_grade" obs review lens roles
 *                    onDone={(result) => ...} onCancel />
 *
 * Data out: POST /api/v2/reviews/<rid>/observations/<oid>/{decision|grade|remarks|proposal}. `onDone` receives
 * `{kind, body}` after the server accepted the act (the caller shows the toast and reloads the bundle).
 * Rows: OBD-30..OBD-45, OBD-21f/h/b, OBD-23f/b, OBD-50, ERR-07, ERR-08.
 */
import { useEffect, useRef, useState } from "react";
import { api } from "../../app/api";
import { t } from "../../app/i18n";
import { GRADES } from "../../app/grades";
import { Field, ReasonSelect, useFocusOnMount } from "./parts";

const ENDPOINT = { accept: "decision", dismiss: "decision", refer: "decision", grade: "grade", remark: "remarks", propose_dismiss: "proposal", propose_grade: "proposal" };

/** Minimum reason length per SEVERITY_FRAMEWORK 4.2 (mirrors the server rule; the server decides). */
function minGradeText(from, to) {
  const order = GRADES;
  const down = order.indexOf(to) > order.indexOf(from);
  const jump = Math.abs(order.indexOf(to) - order.indexOf(from)) >= 2;
  return (down && (from === "Critical" || from === "Major")) || jump ? 20 : 5;
}

/**
 * One inline form of the detail.
 * @param {{kind: string, obs: object, review: object, lens: object, roles: object|null, onDone: (r: object) => void, onCancel: () => void}} props
 */
export function ObservationForm({ kind, obs, review, lens, roles, onDone, onCancel }) {
  const box = useRef(null);
  const [code, setCode] = useState("");
  const [text, setText] = useState("");
  const [grade, setGrade] = useState("");
  const [dim, setDim] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useFocusOnMount(box);
  useEffect(() => {
    const onKey = e => { if (e.key === "Escape") onCancel(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel]);

  const reasons = roles ? roles.reasons : { dismiss: [], regrade: [], regrade_dimensions: [] };
  const current = obs.grade.display;
  const id = `of-${kind}`;
  const spec = {
    accept: { title: t("OBD-40a", { id: obs.id }), submit: t("OBD-40b") },
    dismiss: { title: t("OBD-40", { id: obs.id }), submit: t("OBD-44") },
    grade: { title: t("OBD-30", { id: obs.id }), submit: t("OBD-37") },
    refer: { title: t("OBD-21f", { id: obs.id, level: lens.next_level || "" }), submit: t("OBD-21b") },
    remark: { title: t("OBD-23f", { id: obs.id }), submit: t("OBD-23b") },
    propose_dismiss: { title: t("OBD-50d"), submit: t("OBD-50d") },
    propose_grade: { title: t("OBD-50g"), submit: t("OBD-50g") },
  }[kind];

  const body = () => {
    if (kind === "accept") return { action: "accept", reason_code: code, reason_text: text };
    if (kind === "dismiss") return { action: "dismiss", reason_code: code, reason_text: text };
    if (kind === "refer") return { action: "refer", reason_text: text };
    if (kind === "grade") return { grade, reason_code: code, reason_text: text, dimension: dim };
    if (kind === "remark") return { text };
    if (kind === "propose_dismiss") return { decision: "dismiss", reason_text: text };
    return { grade, reason_text: text };
  };
  const check = () => {
    if ((kind === "accept" || kind === "dismiss" || kind === "grade") && !code) return t("ERR-08");
    if ((kind === "grade" || kind === "propose_grade") && !grade) return "Choose the new grade.";
    if (kind === "grade" && text.trim().length < minGradeText(current, grade)) return "Write at least 20 characters. A lowered Critical or Major grade needs a reason the next level can check.";
    if (kind === "dismiss" || kind === "accept") {
      const row = (kind === "accept" ? reasons.accept || [] : reasons.dismiss).find(r => r.code === code);
      const min = (row && row.min_text) || 5;
      if (text.trim().length < min) return `Write the reason (at least ${min} characters).`;
    }
    if ((kind === "refer" || kind === "remark") && text.trim().length < (kind === "refer" ? 5 : 2)) return kind === "refer" ? t("OBD-21h") : "Write the remark.";
    return "";
  };
  const submit = async e => {
    e.preventDefault();
    const problem = check();
    if (problem) { setErr(problem); return; }
    setBusy(true);
    setErr("");
    const b = body();
    try {
      const res = await api.post(`/api/v2/reviews/${review.id}/observations/${encodeURIComponent(obs.id)}/${ENDPOINT[kind]}`, b);
      onDone({ kind, body: b, res });
    } catch (ex) {
      setErr(ex.message);
      setBusy(false);
    }
  };

  return (
    <form className="rv-form" ref={box} onSubmit={submit} aria-labelledby={`${id}-h`}>
      <h3 id={`${id}-h`}>{spec.title}</h3>
      {kind === "grade" ? <p className="form-text">{t("OBD-31", { grade: obs.grade.system })}</p> : null}
      {kind === "grade" || kind === "propose_grade" ? (
        <div className="rv-form__row">
          <Field label={t("OBD-32")} id={`${id}-g`}>
            <select id={`${id}-g`} className="form-select" value={grade} onChange={e => setGrade(e.target.value)}>
              <option value="">Select</option>
              {GRADES.filter(g => g !== current).map(g => <option key={g} value={g}>{g}</option>)}
            </select>
          </Field>
          {kind === "grade" ? (
            <Field label={t("OBD-34")} id={`${id}-dim`}>
              <select id={`${id}-dim`} className="form-select" value={dim} onChange={e => setDim(e.target.value)}>
                <option value="">Select</option>
                {(reasons.regrade_dimensions || []).map(d => <option key={d.code} value={d.code}>{d.label}</option>)}
              </select>
            </Field>
          ) : null}
        </div>
      ) : null}
      {kind === "accept" || kind === "dismiss" || kind === "grade" ? (
        <Field label={t("OBD-33")} id={`${id}-code`}>
          <ReasonSelect id={`${id}-code`} codes={kind === "accept" ? reasons.accept || [] : kind === "dismiss" ? reasons.dismiss : reasons.regrade} value={code} onChange={setCode} />
        </Field>
      ) : null}
      <Field label={kind === "remark" ? t("OBD-23") : t("OBD-35")} id={`${id}-text`} error={err}>
        <textarea id={`${id}-text`} className="form-control" rows={3} value={text} onChange={e => setText(e.target.value)}
          />
      </Field>
      <div className="rv-form__actions">
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving" : spec.submit}</button>
        <button type="button" className="btn btn-link" onClick={onCancel}>{t("OBD-38")}</button>
      </div>
    </form>
  );
}
