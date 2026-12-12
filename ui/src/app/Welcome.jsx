/**
 * @module   app/Welcome
 * @layer    ui
 * @stability stable
 *
 * First screen. One click on an "Explore as an evaluator" card signs in as a ready-made officer of that
 * approval level (Level 1-4) so the whole product can be seen immediately; the display name is optional.
 * Below it a normal officer sign-in (one select for role, one for name) for real use. There are no
 * progressively revealed steps and no permanently disabled buttons: missing input is explained inline.
 * Demonstration sign-in: role and name only, no password (production sits behind NHAI single sign-on).
 *
 * Endpoints: GET /api/officers -> {stages, officers}; POST /api/login {id, name, visitor} -> {officer, token}.
 */
import { useEffect, useId, useState } from "react";
import { api, getVisitor, setOfficer, takeSessionNotice } from "./api";
import { Button, Callout, Card, Field, Icon, Skeleton } from "./ui";
import { Wordmark } from "./Logo";
import Switchers from "./Switchers";
import SiteFooter from "./SiteFooter";

const LEVEL_BLURB = [
  ["Scrutiny desk", "Triage the observations, then forward the file with a scrutiny note."],
  ["Technical review", "Second look at what Level 1 escalated and every Critical item."],
  ["Decision brief", "A one-page brief with charts to recommend, return or forward."],
  ["Sanction console", "Executive summary, risk register and tamper-evidence before sanction."],
];
const lastName = () => { try { return localStorage.getItem("lastname") || ""; } catch { return ""; } };

/** The officer used for an evaluator card: the stage's final authority (Level 2-4), else its first role. */
const personaFor = (dir, stage, idx) => {
  const list = dir.officers.filter(o => o.stage_id === stage.id);
  return (idx > 0 && list.find(o => o.final)) || list[0];
};

export default function Welcome() {
  const [dir, setDir] = useState(null); const [err, setErr] = useState(""); const [busy, setBusy] = useState("");
  const [notice] = useState(takeSessionNotice);
  const [name, setName] = useState(lastName()); const [oid, setOid] = useState(""); const [formErr, setFormErr] = useState("");
  const nameId = useId(); const roleId = useId(); const nameId2 = useId();
  useEffect(() => { api.get("/api/officers").then(d => (d.error ? setErr(d.error) : setDir(d))).catch(() => setErr("Cannot reach the server. Check the connection and reload.")); }, []);

  const signIn = async (id, who, key) => {
    setErr(""); setBusy(key);
    try {
      const r = await api.post("/api/login", { id, name: who, visitor: getVisitor() });
      if (r.error) setErr(r.error); else { try { localStorage.setItem("lastname", who); } catch { /* ignore */ } setOfficer(r); }
    } catch { setErr("Cannot reach the server. Check the connection and reload."); }
    setBusy("");
  };
  const explore = (o, i) => signIn(o.id, name.trim() || "Evaluator", "lvl" + i);
  const officerSignIn = e => {
    e.preventDefault();
    if (!oid) return setFormErr("Choose your role first.");
    if (!name.trim()) return setFormErr("Enter your name so decisions are recorded under it.");
    setFormErr(""); signIn(oid, name.trim(), "form");
  };

  return <main id="main" className="loginwrap welcome">
    <div className="welcome-top"><Wordmark animate /><Switchers /></div>
    <div className="welcome-body page-enter">
      <h1 className="welcome-title">Review a highway DPR with evidence, <span className="grad">not guesswork</span>.</h1>
      <p className="welcome-lead">DPR Drishti checks a Detailed Project Report against IRC / MoRTH baselines and its own schedules, and shows the page, table and value behind every observation. The officer always decides.</p>
      {notice && <Callout tone="info" icon="info">{notice}</Callout>}
      {err && <Callout tone="error">{err}</Callout>}

      <Card className="explore" aria-labelledby="explore-h">
        <div className="row explore-head"><h2 id="explore-h"><Icon name="compass" /> Explore as an evaluator</h2><span className="chip ok">No password</span></div>
        <p className="small muted">Pick the approval level you want to see. You are signed in at once with a ready-made officer of that level and land on the home screen with a sample DPR one click away.</p>
        <div className="field name-field"><label htmlFor={nameId}>Your name <span className="muted">(optional)</span></label>
          <input id={nameId} className="input" value={name} onChange={e => setName(e.target.value)} placeholder="Shown in the audit trail, e.g. A. Kumar" autoComplete="name" /></div>
        {!dir && !err && <div className="grid g4"><Skeleton h={150} /><Skeleton h={150} /><Skeleton h={150} /><Skeleton h={150} /></div>}
        {dir && <ul className="persona-grid" aria-label="Approval levels">
          {dir.stages.map((s, i) => { const o = personaFor(dir, s, i); const [title, blurb] = LEVEL_BLURB[i] || [s.name, s.purpose]; return o && <li key={s.id}>
            <button type="button" className="persona" onClick={() => explore(o, i)} aria-busy={busy === "lvl" + i}>
              <span className="persona-n" aria-hidden="true">{i + 1}</span>
              <span className="persona-title">Level {i + 1} · {title}</span>
              <span className="persona-blurb">{blurb}</span>
              <span className="persona-who tiny muted">{o.role} · {s.office}</span>
              <span className="persona-go">{busy === "lvl" + i ? <Icon name="spinner" className="spin" size={16} /> : <Icon name="next" size={16} />} {`Explore Level ${i + 1}`}</span>
            </button></li>; })}
        </ul>}
      </Card>

      <Card className="officer-signin" aria-labelledby="officer-h">
        <h2 id="officer-h" className="small-h"><Icon name="user" /> Officer sign-in</h2>
        <form className="officer-form" onSubmit={officerSignIn} noValidate>
          <Field label="Role" id={roleId}>
            <select id={roleId} className="input" value={oid} onChange={e => { setOid(e.target.value); setFormErr(""); }} aria-describedby="signin-help">
              <option value="">Select your level and role…</option>
              {dir && dir.stages.map((s, i) => <optgroup key={s.id} label={`Level ${i + 1} · ${s.name}`}>
                {dir.officers.filter(o => o.stage_id === s.id).map(o => <option key={o.id} value={o.id}>{o.role}{o.final ? " (approves)" : ""}</option>)}</optgroup>)}
            </select></Field>
          <Field label="Your name" id={nameId2}>
            <input id={nameId2} className="input" value={name} onChange={e => { setName(e.target.value); setFormErr(""); }} placeholder="e.g. A. Kumar" autoComplete="name" /></Field>
          <Button type="submit" icon="user" loading={busy === "form"}>Sign in</Button>
        </form>
        <p id="signin-help" className={`small ${formErr ? "crit-text" : "muted"}`} role={formErr ? "alert" : undefined}>
          {formErr || "Demonstration sign-in: role and name only, no password. In production this sits behind NHAI single sign-on."}</p>
      </Card>
    </div>
    <SiteFooter />
  </main>;
}
