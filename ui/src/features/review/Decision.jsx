/**
 * @module   features/review/Decision
 * @layer    ui
 * @stability stable
 *
 * Decision page (COPY_DECK B10; mockup 11), reached from the header's primary action. Question: "Can I take my
 * level's action now, and on what note?" Left (white): the readiness headline, the one primary act - disabled with
 * its reasons beside it while a blocking checklist row is not done (DEC-05) - and the other legitimate outcomes
 * (Return to the previous level, Return to consultant for compliance), the checklist with a link to fix each row,
 * the certificate forms of the role, and the summary of what is being sent. Right (source zone): the note for file
 * as paper, auto-saved as a draft (not part of the record until sent), with the NHAI-style template (C3) and Print.
 *
 * The page is the same for every role; what it shows comes from the server: `action` and `label` (the role's act),
 * the checklist rows, permissions (`return_to_level`, `return_for_compliance`), the role catalogue (certificates the
 * role records, reason codes, recommendation values). No role name is written in this file.
 *
 * Acts: forward / put_up (CNF-10/11), return_to_level (CNF-13), return_for_compliance (CNF-12), recommend (CNF-16),
 * record_outcome (CNF-17), reserved_decision (CNF-18), record_certificate; then `reload()`. After a hand-off the page
 * says what happened and offers Pull back until the receiver opens it (DEC-13, CNF-20).
 * Printable on A4 (the note prints on its own page).
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../app/api";
import { Alert, Icon, Link, Modal, Skeleton, useToast } from "../../app/components";
import { t, useLang } from "../../app/i18n";
import { dateTime } from "../../app/format";
import { GradeMark, ObsLink } from "../../app/components";
import { GRADES } from "../../app/grades";
import { blockerText, noteTemplate, shortLabel } from "./model";
import { useRoles } from "../../app/useRoles";
import { Field, ReasonSelect } from "./parts";
import { useDecisionPage } from "./useReviewData";

const SAVE_DELAY = 1200;
const WORDS = { forward: "forward", put_up: "put up", recommend: "record the recommendation", record_outcome: "record the outcome", reserved_decision: "record the decision", record_certificate: "submit the report" };
const isMove = a => a === "forward" || a === "put_up";
const reasonOf = blockerText;

/**
 * Decision page of a review for the signed-in role.
 * @param {{review: object, me: object, reload: () => Promise<void>}} props
 */
export default function Decision({ review, me, reload }) {
  useLang();
  const { data, error } = useDecisionPage(review);
  const roles = useRoles();
  // Kept here, not in the page: after a hand-off the checklist is fetched again (new review version), and the
  // confirmation of what was sent must survive that reload.
  const [sent, setSent] = useState(null);
  if (error) return <div className="container"><Alert kind="warning">{error.message}</Alert></div>;
  if (!data || !roles) return <div className="container" aria-busy="true"><Skeleton h={28} w="40%" /><div style={{ height: 12 }} /><Skeleton h={320} /></div>;
  return <DecisionPage review={review} me={me} reload={reload} data={data} roles={roles} sent={sent} setSent={setSent} />;
}

/** The Decision page body for one checklist fetch (see module header). */
function DecisionPage({ review, me, reload, data, roles, sent, setSent }) {
  const toast = useToast();
  const perms = review.permissions.actions;
  const [note, setNote] = useState(data.draft ? data.draft.text : "");
  const [saved, setSaved] = useState(data.draft ? data.draft.saved : "");
  const [saving, setSaving] = useState(false);
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({ value: "", conditions: [], reason_code: "", reason_text: "", minutes_ref: "", outcome: "", authority: "", reference: "", date: "" });
  const [ret, setRet] = useState({ code: "", text: "" });
  const timer = useRef(null);
  const noteBox = useRef(null);

  useEffect(() => {
    const id = window.location.hash.slice(1);
    const el = id && document.getElementById(id);
    if (el) { el.scrollIntoView({ block: "center" }); (el.querySelector("a, button, textarea, input") || el).focus?.(); }
  }, []);

  const saveDraft = useCallback(async text => {
    setSaving(true);
    try {
      const r = await api.put(`/api/v2/reviews/${review.id}/draft-note`, { text });
      setSaved(r.saved || "");
    } catch (e) {
      toast(e.message);
    } finally {
      setSaving(false);
    }
  }, [review.id, toast]);
  const onNote = text => {
    setNote(text);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => saveDraft(text), SAVE_DELAY);
  };
  useEffect(() => () => clearTimeout(timer.current), []);

  const rows = data.checklist.map(r => (r.id === "note_written" ? { ...r, done: Boolean(note.trim()) && Boolean(saved), reason: note.trim() ? "" : r.reason } : r));
  const blockers = rows.filter(r => r.blocking && !r.done);
  const allowed = perms.includes(data.action) && data.action !== "record_certificate"; // a report is submitted through its certificate form
  const canAct = allowed && !blockers.length && (data.action !== "recommend" || form.value) && (data.action !== "record_outcome" || (form.outcome && form.reference));
  const doneCount = rows.filter(r => r.done).length;
  const info = rows.filter(r => !r.blocking && !r.done);
  const words = WORDS[data.action] || data.label.toLowerCase();
  const myCerts = roles.certificates.filter(c => c.roles.includes(me.role.id));
  const level = review.position.level;
  const prevLevel = roles.levels.find(l => l.n === level - 1);
  const accepted = review.observations.filter(o => o.status.code === "accepted");
  const byGrade = GRADES.map(g => [g, accepted.filter(o => o.grade.display === g).length]);
  const recLabels = Object.fromEntries((roles.recommendations || []).map(r => [r.code, r.label]));

  const move = async (action, extra = {}) => {
    try {
      const r = await api.post(`/api/v2/reviews/${review.id}/movements`, { action, note, ...extra });
      setModal(null);
      setSent({ action, event: r.event });
      await reload();
    } catch (e) {
      setModal(m => (m ? { ...m, error: e.message } : m));
      if (!modal) toast(e.message);
    }
  };
  const pullBack = async () => {
    try {
      await api.post(`/api/v2/reviews/${review.id}/pull-back`, {});
      setModal(null);
      setSent(null);
      await reload();
    } catch (e) {
      setModal(m => ({ ...m, error: e.message }));
    }
  };
  const primaryBody = () => {
    if (isMove(data.action)) return { title: `${data.label}?`, body: `The review and your note go to the next ${data.action === "put_up" ? "officer" : "level"}. You will not be able to change the note. You can pull the review back until it is opened. ${review.counts.to_decide} observations go forward with no decision at your level.`, run: () => move(data.action) };
    if (data.action === "recommend") return { title: `Record "${recLabels[form.value] || form.value}"?`, body: `The committee recommendation, ${form.conditions.length} conditions and the minutes reference ${form.minutes_ref || "(not entered)"} will be recorded under your name. This cannot be changed; a later change is recorded as a new entry.`, run: () => move("recommend", { value: form.value, conditions: form.conditions, minutes_ref: form.minutes_ref, reason_code: form.reason_code, reason_text: form.reason_text }) };
    if (data.action === "record_outcome") return { title: "Record the external outcome and close the review?", body: `Outcome "${form.outcome}" by ${form.authority || "(not entered)"}, reference ${form.reference} dated ${form.date || "(not entered)"}. The review moves to Closed.`, run: () => move("record_outcome", { outcome: form.outcome, authority: form.authority, reference: form.reference, date: form.date }) };
    return { title: `${data.label}?`, body: "Your decision is recorded under your name.", run: () => move(data.action, { value: form.value }) };
  };

  // After a hand-off the file is no longer with this role: show what was sent (with Pull back and History) and nothing to act on.
  const handedOff = Boolean(sent) && ["forward", "put_up", "return_to_level", "return_for_compliance"].includes(sent.action);
  useEffect(() => { if (sent) window.scrollTo({ top: 0 }); }, [sent]);

  return (
    <div className="dp rv-root rv-quiet">
      <div className="dp__left">
        <section className="rv-section" aria-labelledby="dp-head">
          <p className="rv-lbl">{t("DEC-00")}</p>
          {sent ? <Sent review={review} sent={sent} onPullBack={() => setModal({ kind: "pull" })} /> : null}
          {handedOff ? <h2 id="dp-head" className="visually-hidden">{t("DEC-00")}</h2> : <>
          <h2 id="dp-head" className="dp__head">{canAct ? t("DEC-00r", { action: data.label.charAt(0).toLowerCase() + data.label.slice(1) }) : t("DEC-00n", { action: words })}</h2>
          <p className="dp__sub">
            {rows.length ? t("DEC-00c", { d: doneCount, n: rows.length }) : null}
            {info.map(r => <span key={r.id}><span className="rv-sep">·</span>{shortLabel(r.label)} ({t("DEC-04i")})</span>)}
          </p>
          <p className="dp__sub">{t("DEC-02", { role: me.role.title, level: review.position.level_label })}</p>

          {data.action === "recommend" ? <Recommend form={form} setForm={setForm} roles={roles} review={review} /> : null}
          {data.action === "record_outcome" ? <Outcome form={form} setForm={setForm} /> : null}

          <div className="dp__acts">
            {allowed ? (
              <button type="button" className="btn btn-primary" aria-disabled={canAct ? undefined : "true"} aria-describedby={canAct ? undefined : "dp-reason"}
                onClick={() => canAct && setModal({ kind: "primary" })}>
                {canAct ? null : <Icon name="lock" size={14} />}{data.label}
              </button>
            ) : null}
            {perms.includes("return_to_level") && prevLevel ? (
              <button type="button" className="btn btn-secondary" onClick={() => setModal({ kind: "return_level" })}>{t("DEC-RL-01", { level: prevLevel.name })}</button>
            ) : null}
          </div>
          {allowed && !canAct ? (
            <p className="dp__reason" id="dp-reason">{t("DEC-05", { action: data.label, reasons: blockers.map(reasonOf).join("; ") || "complete the fields above" })}.</p>
          ) : null}
          {!allowed ? <p className="dp__reason">{review.permissions.reason || "Your role does not take this act on this review now."}</p> : null}

          <table className="rv-table flush dp__check">
            <caption className="visually-hidden">Before you {words}</caption>
            <tbody>
              {rows.map(r => (
                <tr key={r.id} id={r.id}>
                  <td>{r.id === "note_written" ? <button type="button" className="rv-link" onClick={() => noteBox.current?.focus()}>{r.label}</button> : r.label}
                    {r.observations && r.observations.length ? <span className="rv-ids"> {r.observations.slice(0, 8).map(id => <ObsLink key={id} rid={review.id} id={id} />)}</span> : null}</td>
                  <td>{!r.blocking ? t("DEC-04i") : r.done ? (r.certificate ? review.position.certificates?.[r.certificate]?.date || "" : r.id === "note_written" ? `draft ${saved}` : "") : r.observations ? `${r.observations.length} without a decision` : r.reason}</td>
                  <td>{r.blocking ? <span className={`rv-state rv-state--${r.done ? "done" : "todo"}`}>{r.done ? t("DEC-04d") : t("DEC-04n")}</span> : <span className="rv-state rv-state--info" />}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {myCerts.length ? <Certificates review={review} certs={myCerts} reload={reload} /> : null}
          </>}
        </section>

        {handedOff ? null : <Summary review={review} data={data} />}

        {!handedOff && perms.includes("return_for_compliance") ? (
          <details className="rv-section dp__ret">
            <summary><strong>{t("DEC-RET-01")}</strong><span className="rv-meta">{t("DEC-RET-02", { n: accepted.length })}</span></summary>
            <p className="dp__help">{accepted.length} accepted {accepted.length === 1 ? "observation" : "observations"} will be issued to the consultant: {byGrade.map(([g, n]) => `${n} ${g}`).join(", ")}. Compliance due 7 days from issue.</p>
            <Field label={t("OBD-33")} id="ret-code"><ReasonSelect id="ret-code" codes={roles.reasons.return} value={ret.code} onChange={v => setRet({ ...ret, code: v })} /></Field>
            <Field label={t("OBD-35")} id="ret-text"><textarea id="ret-text" className="form-control" rows={2} value={ret.text} onChange={e => setRet({ ...ret, text: e.target.value })} /></Field>
            <button type="button" className="btn btn-secondary" disabled={!accepted.length} onClick={() => setModal({ kind: "return_consultant" })}>{t("DEC-RET-06")}</button>
          </details>
        ) : null}
      </div>

      {handedOff ? null : <section className="dp__right" aria-labelledby="dp-note">
        <div className="dp__note-h">
          <h2 id="dp-note">{t("DEC-07")}</h2>
          <span className="rv-meta" aria-live="polite">{saving ? t("DEC-10s") : saved ? t("DEC-10", { time: saved }) : t("DEC-10u")}</span>
          <span className="dp__links">
            <button type="button" className="rv-link" onClick={() => onNote(noteTemplate({ review, decision: data, me, now: dateTime(new Date().toISOString()) }) + (note.trim() ? `\n\n${note}` : ""))}>{t("DEC-09")}</button>
            <button type="button" className="rv-link" onClick={() => window.print()}>{t("DEC-12")}</button>
          </span>
        </div>
        <div className="dp__paper">
          <span className="dp__stamp">{t("DEC-14")}</span>
          <label htmlFor="dp-note-text" className="visually-hidden">{t("DEC-07")}</label>
          <textarea id="dp-note-text" ref={noteBox} value={note} onChange={e => onNote(e.target.value)} spellCheck="true" />
        </div>
      </section>}

      {modal && modal.kind === "primary" ? (() => {
        const m = primaryBody();
        return <Modal title={m.title} onClose={() => setModal(null)} onConfirm={m.run} confirmLabel={data.label}><p>{m.body}</p>{modal.error ? <p className="rv-err" role="alert">{modal.error}</p> : null}</Modal>;
      })() : null}
      {modal && modal.kind === "return_level" ? (
        <Modal title={t("CNF-13", { level: prevLevel.label })} onClose={() => setModal(null)} confirmLabel={t("DEC-RL-01", { level: prevLevel.name })}
          onConfirm={() => move("return_to_level", { reason_code: modal.code || "", reason_text: modal.text || "" })}>
          <p>The review goes back to {prevLevel.label} with your reason. Decisions already recorded stay in the record.</p>
          <Field label={t("OBD-33")} id="rl-code"><ReasonSelect id="rl-code" codes={roles.reasons.return} value={modal.code || ""} onChange={v => setModal({ ...modal, code: v })} /></Field>
          <Field label={t("OBD-35")} id="rl-text" error={modal.error}><textarea id="rl-text" className="form-control" rows={2} value={modal.text || ""} onChange={e => setModal({ ...modal, text: e.target.value })} /></Field>
        </Modal>
      ) : null}
      {modal && modal.kind === "return_consultant" ? (
        <Modal title={t("CNF-12", { n: accepted.length })} onClose={() => setModal(null)} confirmLabel={t("DEC-RET-06")}
          onConfirm={() => move("return_for_compliance", { reason_code: ret.code, reason_text: ret.text })}>
          <p>{accepted.length} accepted {accepted.length === 1 ? "observation" : "observations"} will be issued to the consultant: {byGrade.map(([g, n]) => `${n} ${g}`).join(", ")}. Reason: {(roles.reasons.return.find(r => r.code === ret.code) || {}).label || "not selected"}. Compliance due 7 days from issue.</p>
          {modal.error ? <p className="rv-err" role="alert">{modal.error}</p> : null}
        </Modal>
      ) : null}
      {modal && modal.kind === "pull" ? (
        <Modal title={t("CNF-20", { review: review.short_title })} onClose={() => setModal(null)} onConfirm={pullBack} confirmLabel={t("DEC-17")}>
          <p>It returns to your Inbox. The pull-back is recorded in History.</p>
          {modal.error ? <p className="rv-err" role="alert">{modal.error}</p> : null}
        </Modal>
      ) : null}
    </div>
  );
}

/** DEC-13: what was sent, to whom, and the Pull back offer. */
function Sent({ review, sent, onPullBack }) {
  const ev = sent.event || {};
  const to = ev.to_whom ? `${ev.to_whom.role_title}${ev.to_whom.office ? `, ${ev.to_whom.office}` : ""}` : "";
  const handOff = ["forward", "put_up", "return_to_level", "return_for_compliance"].includes(sent.action);
  return (
    <div className="dp__alert dp__alert--ok" role="status">
      {ev.label || "Recorded"}{to ? ` to ${to}` : ""} on {ev.at}. {ev.extra?.note_no ? `Note ${ev.extra.note_no} is in History. ` : ""}
      {handOff && !sent.pulled ? <button type="button" className="rv-link" onClick={onPullBack}>{t("DEC-17")}</button> : null}
      {" "}<Link to={`/reviews/${review.id}/history`}>History</Link>
    </div>
  );
}

/** Certificates the role records (DEC-PD-10..13, DEC-RO-02/03 ...): one inline form each, from the role catalogue. */
function Certificates({ review, certs, reload }) {
  const toast = useToast();
  const [open, setOpen] = useState(null);
  const [f, setF] = useState({ date: "", details: "", remark: "" });
  const [err, setErr] = useState("");
  const on = review.position.certificates || {};
  const save = async kind => {
    try {
      await api.post(`/api/v2/reviews/${review.id}/certificates`, { kind, ...f });
      const c = certs.find(x => x.kind === kind);
      setOpen(null);
      setF({ date: "", details: "", remark: "" });
      await reload();
      toast(t("TST-10", { certificate: c.label }));
    } catch (e) { setErr(e.message); }
  };
  return (
    <div style={{ marginTop: "var(--s-4)" }}>
      {certs.map(c => (
        <div key={c.kind} className="dp__cert" id={`cert_${c.kind}`}>
          <div style={{ display: "flex", gap: "var(--s-3)", alignItems: "baseline" }}>
            <strong style={{ fontSize: "var(--fs-14)" }}>{c.label}</strong><span className="rv-meta">{c.basis}</span>
            <span style={{ marginLeft: "auto" }}>
              {on[c.kind] ? <span className="rv-state rv-state--done">{on[c.kind].date || t("DEC-04d")}</span>
                : <button type="button" className="rv-link" aria-expanded={open === c.kind} onClick={() => { setErr(""); setOpen(open === c.kind ? null : c.kind); }}>{t("DEC-16")}</button>}
            </span>
          </div>
          {open === c.kind ? (
            <form className="rv-form" onSubmit={e => { e.preventDefault(); save(c.kind); }} aria-label={c.label}>
              <div className="rv-form__row">
                <Field label={t("DEC-16d")} id={`c-${c.kind}-d`}><input id={`c-${c.kind}-d`} type="date" className="form-control" value={f.date} onChange={e => setF({ ...f, date: e.target.value })} /></Field>
                <Field label={t("DEC-16i")} id={`c-${c.kind}-i`}><input id={`c-${c.kind}-i`} className="form-control" value={f.details} onChange={e => setF({ ...f, details: e.target.value })} /></Field>
              </div>
              <Field label={t("DEC-16r")} id={`c-${c.kind}-r`} error={err}><textarea id={`c-${c.kind}-r`} className="form-control" rows={2} value={f.remark} onChange={e => setF({ ...f, remark: e.target.value })} /></Field>
              <div className="rv-form__actions"><button type="submit" className="btn btn-secondary">{t("DEC-16")}</button><button type="button" className="btn btn-link" onClick={() => setOpen(null)}>{t("OBD-38")}</button></div>
            </form>
          ) : null}
        </div>
      ))}
    </div>
  );
}

/** DEC-06: what is being sent, by grade and decision at this level. */
function Summary({ review, data }) {
  const cols = [["accepted", "OVR-22a"], ["dismissed", "OVR-22d"], ["regraded", "OVR-22r"], ["referred", "OVR-22f"], ["to_decide", "OVR-22t"]];
  const total = useMemo(() => {
    const out = { total: 0 };
    cols.forEach(([k]) => { out[k] = GRADES.reduce((n, g) => n + ((data.summary[g] || {})[k] || 0), 0); });
    out.total = data.total;
    return out;
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps
  const rowTotal = g => ["accepted", "dismissed", "referred", "to_decide", "issued"].reduce((n, k) => n + ((data.summary[g] || {})[k] || 0), 0);
  return (
    <section className="rv-section" aria-labelledby="dp-sum">
      <div className="rv-section__h"><h2 id="dp-sum">{t("DEC-06")}</h2><span className="rv-meta">{t("DEC-06s", { level: `Level ${review.position.level}` })}</span></div>
      <table className="rv-table flush">
        <caption className="visually-hidden">All {data.total} observations on this review, decisions at your level.</caption>
        <thead><tr><th>{t("OVR-22g")}</th>{cols.map(([k, id]) => <th key={k} className="num">{t(id)}</th>)}<th className="num">{t("OVR-22n")}</th></tr></thead>
        <tbody>
          {GRADES.map(g => <tr key={g}><td><GradeMark grade={g} /></td>{cols.map(([k]) => <td key={k} className="num">{(data.summary[g] || {})[k] || 0}</td>)}<td className="num"><strong>{rowTotal(g)}</strong></td></tr>)}
          <tr className="total"><td>{t("OVR-22n")}</td>{cols.map(([k]) => <td key={k} className="num">{total[k]}</td>)}<td className="num">{total.total}</td></tr>
        </tbody>
      </table>
    </section>
  );
}

/** DEC-MEM-03..08: committee recommendation with conditions and reasons (values from the role catalogue). */
function Recommend({ form, setForm, roles, review }) {
  const open = review.observations.filter(o => o.grade.gate === "Critical" && o.status.code === "accepted");
  const reasonCodes = form.value === "not_recommended" ? roles.reasons.not_recommended : roles.reasons.return;
  return (
    <div className="rv-form" style={{ borderLeftColor: "var(--line-strong)" }}>
      <p className="dp__help" style={{ marginTop: 0 }}>{t("DEC-MEM-02")}</p>
      <fieldset className="dp__radio">
        <legend className="form-label">{t("DEC-MEM-04")}</legend>
        {roles.recommendations.map(r => (
          <label key={r.code}><input type="radio" name="rec" value={r.code} checked={form.value === r.code} onChange={() => setForm({ ...form, value: r.code })} />{r.label}</label>
        ))}
      </fieldset>
      {form.value === "recommended" && open.length ? <p className="rv-err">"Recommended" is not available: {open.length} Critical observations are accepted and not complied ({open.map(o => o.id).join(", ")}). Choose "Recommended with conditions" with a condition for each, or "Returned for revision".</p> : null}
      {form.value === "recommended_with_conditions" ? (
        <div>
          <p className="form-label">{t("DEC-MEM-07")}</p>
          {form.conditions.map((c, i) => (
            <div key={i} className="dp__cond">
              <ReasonSelect id={`cond-${i}`} codes={roles.reasons.conditions} value={c.code} onChange={v => setForm({ ...form, conditions: form.conditions.map((x, j) => (j === i ? { ...x, code: v } : x)) })} />
              <input className="form-control" aria-label={`Condition ${i + 1} text`} value={c.text} onChange={e => setForm({ ...form, conditions: form.conditions.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)) })} />
              <button type="button" className="btn btn-link" onClick={() => setForm({ ...form, conditions: form.conditions.filter((_, j) => j !== i) })}>Remove</button>
            </div>
          ))}
          <button type="button" className="rv-link" onClick={() => setForm({ ...form, conditions: [...form.conditions, { code: "", text: "" }] })}>{t("DEC-MEM-07a")}</button>
        </div>
      ) : null}
      {form.value === "not_recommended" || form.value === "returned_for_revision" ? (
        <div className="rv-form__row">
          <Field label={t("OBD-33")} id="rec-code"><ReasonSelect id="rec-code" codes={reasonCodes} value={form.reason_code} onChange={v => setForm({ ...form, reason_code: v })} /></Field>
          <Field label={t("DEC-MEM-08")} id="rec-text"><input id="rec-text" className="form-control" value={form.reason_text} onChange={e => setForm({ ...form, reason_text: e.target.value })} /></Field>
        </div>
      ) : null}
      <Field label={t("DEC-MEM-03")} id="rec-min"><input id="rec-min" className="form-control" value={form.minutes_ref} onChange={e => setForm({ ...form, minutes_ref: e.target.value })} /></Field>
    </div>
  );
}

/** DEC-EXT-02/03: the external outcome as stated in the order. */
function Outcome({ form, setForm }) {
  const field = (k, id, type = "text") => (
    <Field label={t(id)} id={`ext-${k}`}><input id={`ext-${k}`} type={type} className="form-control" value={form[k]} onChange={e => setForm({ ...form, [k]: e.target.value })} /></Field>
  );
  return (
    <div className="rv-form" style={{ borderLeftColor: "var(--line-strong)" }}>
      <p className="dp__help" style={{ marginTop: 0 }}>{t("DEC-EXT-03")}</p>
      <div className="rv-form__row">{field("outcome", "DEC-EXT-02o")}{field("authority", "DEC-EXT-02a")}</div>
      <div className="rv-form__row">{field("reference", "DEC-EXT-02r")}{field("date", "DEC-EXT-02d", "date")}</div>
    </div>
  );
}
