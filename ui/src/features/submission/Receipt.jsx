/**
 * @module   features/submission/Receipt
 * @layer    ui
 * @stability stable
 *
 * Record receipt of a submission (COPY_DECK B14.1, UPL-01..UPL-14; URL /reviews/new) for the Project Director: one
 * form (National Highway, section, stage, draft or final, revision, date of receipt, optional e-Office number), one drop
 * area for every document with a role per file (suggested from the file name, editable), the review window computed by
 * the server, and the one primary action, enabled once a DPR main report is in the list. The upload shows real
 * progress; the server's answer opens the check progress page (Progress). Under the form: the submissions received
 * recently. Data: GET /api/v2/submissions/options, /window; POST /api/v2/submissions (multipart); desk payload for the
 * history. Rules of the list live in ./model.
 */
import { useEffect, useRef, useState } from "react";
import { api } from "../../app/api";
import { Alert, Button, Icon, Link, Skeleton } from "../../app/components";
import { t, useLang } from "../../app/i18n";
import { navigate, useRoute } from "../../app/router";
import { readDesk } from "../desk/model";
import { useDesk } from "../desk/useDesk";
import { ALLOWED_EXT, canRecord, checkFile, fileExt, sizeText, suggestRole } from "./model";
import Progress from "./Progress";
import "./strings";

const today = () => new Date().toISOString().slice(0, 10);

/**
 * @param {{me: object}} props `me` = GET /api/v2/me
 * @returns {JSX.Element}
 */
export default function Receipt({ me }) {
  useLang();
  const route = useRoute();
  const job = route.query.job;
  const [opt, setOpt] = useState(null);
  const [form, setForm] = useState({ nh: "", section: "", stage: "", draft_final: "draft", revision: "R1", received: today(), efile_no: "" });
  const [rows, setRows] = useState([]);
  const [notes, setNotes] = useState([]);
  const [win, setWin] = useState(null);
  const [pct, setPct] = useState(null);
  const [error, setError] = useState(null);
  const pick = useRef(null);
  const { desk } = useDesk(readDesk({ view: "all" }), "receipt");
  useEffect(() => { document.title = `${t("UPL-01")} - DPR Drishti`; }, []);
  useEffect(() => {
    api.get("/api/v2/submissions/options").then(o => { setOpt(o); setForm(f => ({ ...f, stage: f.stage || (o.stages.find(s => /dpr|detailed/i.test(s.label)) || o.stages[0]).id })); }).catch(e => setError(e));
  }, []);
  useEffect(() => {
    if (!form.stage) return;
    api.get(`/api/v2/submissions/window?${new URLSearchParams({ stage: form.stage, draft_final: form.draft_final, received: form.received })}`).then(setWin).catch(() => setWin(null));
  }, [form.stage, form.draft_final, form.received]);

  if (job) return <Progress id={job} />;
  if (!me.role.actions.includes("record_receipt")) return <main id="main" className="container"><Alert kind="warning">{t("UPL-23")}</Alert></main>;

  const set = k => e => setForm({ ...form, [k]: e.target.value });
  const add = list => {
    const next = [...rows];
    const msgs = [];
    Array.from(list).forEach(f => {
      const bad = checkFile(f, next.map(r => r.file), opt.max_mb || 0);
      if (bad && bad.code === "duplicate") msgs.push(t("ERR-13", { file: f.name }));
      else if (bad && bad.code === "type") msgs.push(t("ERR-10", { file: f.name }));
      else if (bad) msgs.push(t("ERR-11", { file: f.name, size: sizeText(f.size), limit: `${opt.max_mb} MB` }));
      else next.push({ file: f, name: f.name, role: suggestRole(f.name, opt.document_roles) });
    });
    setRows(next);
    setNotes(msgs);
  };
  const ok = opt ? canRecord(rows, opt.document_roles) : { ok: false, reason: "UPL-14r" };
  const send = async e => {
    e.preventDefault();
    const fd = new FormData();
    Object.entries(form).forEach(([k, v]) => fd.append(k, v));
    rows.forEach(r => { fd.append("files", r.file, r.name); fd.append("roles", r.role); });
    setPct(0);
    setError(null);
    try {
      const r = await api.upload("/api/v2/submissions", fd, setPct);
      navigate(`/reviews/new?job=${r.submission_id}`);
    } catch (x) { setError(x); setPct(null); }
  };

  const recent = desk ? desk.table.items.slice(0, 5) : null;
  return (
    <main id="main" className="container sub view-enter" tabIndex={-1}>
      <h1>{t("UPL-01")}</h1>
      {error ? <Alert kind="danger">{error.status === 0 ? t("ERR-14") : error.message}</Alert> : null}
      <form className="sub__form" onSubmit={send} noValidate>
        <div className="sub__grid">
          <Field id="su-nh" label={t("UPL-02a")}><input id="su-nh" className="form-control" value={form.nh} onChange={set("nh")} placeholder="NH-753B" required /></Field>
          <Field id="su-sec" label={t("UPL-02b")}><input id="su-sec" className="form-control" value={form.section} onChange={set("section")} required /></Field>
          <Field id="su-stage" label={t("UPL-03")}>
            {opt ? <select id="su-stage" className="form-select" value={form.stage} onChange={set("stage")}>{opt.stages.map(s => <option key={s.id} value={s.id}>{s.label}</option>)}</select> : <Skeleton h={36} />}
          </Field>
          <Field id="su-df" label={t("UPL-04")}>
            <select id="su-df" className="form-select" value={form.draft_final} onChange={set("draft_final")}><option value="draft">{t("UPL-04d")}</option><option value="final">{t("UPL-04f")}</option></select>
          </Field>
          <Field id="su-rev" label={t("UPL-05")}><input id="su-rev" className="form-control" value={form.revision} onChange={set("revision")} /></Field>
          <Field id="su-date" label={t("UPL-06")}><input id="su-date" type="date" className="form-control" value={form.received} max={today()} onChange={set("received")} /></Field>
          <Field id="su-ef" label={t("UPL-08")}><input id="su-ef" className="form-control" value={form.efile_no} onChange={set("efile_no")} /></Field>
        </div>
        <p className="sub__window" aria-live="polite">{win ? t("UPL-07", { days: win.days, due: win.due, basis: win.basis }) : <span className="skeleton" style={{ height: 16, width: 320 }} />}</p>
        <div className="sub__drop" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (opt) add(e.dataTransfer.files); }}>
          <Icon name="upload" size={20} />
          <button type="button" className="btn btn-link" disabled={!opt} onClick={() => pick.current.click()}>{t("UPL-09")}</button>
          <input ref={pick} className="visually-hidden" type="file" multiple accept={ALLOWED_EXT.map(x => `.${x}`).join(",")} aria-label={t("UPL-09")} onChange={e => { add(e.target.files); e.target.value = ""; }} />
        </div>
        {notes.length ? <ul className="sub__notes" role="status">{notes.map(n => <li key={n}>{n}</li>)}</ul> : null}
        {rows.length ? (
          <table className="table compact sub__files">
            <thead><tr><th scope="col">{t("UPL-10f")}</th><th scope="col" className="num">{t("UPL-10s")}</th><th scope="col">{t("UPL-10r")}</th><th scope="col">{t("UPL-10t")}</th><th scope="col"><span className="visually-hidden">{t("UPL-12x")}</span></th></tr></thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={r.name}>
                  <td>{r.name}</td><td className="num">{sizeText(r.file.size)}</td>
                  <td><select className="form-select" aria-label={`${t("UPL-10r")}: ${r.name}`} value={r.role} onChange={e => setRows(rows.map((x, j) => (j === i ? { ...x, role: e.target.value } : x)))}>{opt.document_roles.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}</select></td>
                  <td>{pct == null ? t("UPL-12r") : t("UPL-12u", { n: Math.round(pct * 100) })}</td>
                  <td><button type="button" className="btn btn-link" disabled={pct != null} aria-label={`${t("UPL-12x")} ${r.name}`} onClick={() => setRows(rows.filter((_, j) => j !== i))}><Icon name="close" size={12} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
        {pct != null ? <div className="sub__bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct * 100)} aria-label={t("UPL-12u", { n: Math.round(pct * 100) })}><span style={{ width: `${Math.round(pct * 100)}%` }} /></div> : null}
        <div className="sub__act">
          <span className="muted">{t("UPL-13")}</span>
          <Button variant="primary" type="submit" disabled={!ok.ok || pct != null || !form.nh.trim() || !form.section.trim()} reason={!ok.ok ? t(ok.reason) : undefined}>{t("UPL-14")}</Button>
        </div>
      </form>
      <section className="rv-section sub__recent" aria-labelledby="su-recent">
        <div className="rv-section__h"><h2 id="su-recent">{t("UPL-20")}</h2></div>
        {recent ? (
          <ul className="sub__list">
            {recent.map(r => <li key={r.id}><Link to={`/reviews/${r.id}`}>{r.title}</Link> <span className="muted">{t("UPL-21", { date: r.received })}</span></li>)}
          </ul>
        ) : <Skeleton h={48} />}
      </section>
    </main>
  );
}

/** One labelled form field. */
function Field({ id, label, children }) {
  return <div><label className="form-label" htmlFor={id}>{label}</label>{children}</div>;
}
