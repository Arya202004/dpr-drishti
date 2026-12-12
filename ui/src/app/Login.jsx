/**
 * @module   app/Login
 * @layer    ui
 * @stability stable
 *
 * Demonstration sign-in: pick a level of the DPR-Cell hierarchy, then a role, then enter a name.
 * No password (production would sit behind NHAI SSO). On success stores the officer via setOfficer().
 * Endpoints: GET /api/officers -> {stages, officers}; POST /api/login {id, name}.
 */
import { useEffect, useState } from "react";
import { api, setOfficer } from "./api";
import { Button, Callout, Card, Field, Icon, Skeleton } from "./ui";
import { Wordmark } from "./Logo";
import Switchers from "./Switchers";

const lastName = () => { try { return localStorage.getItem("lastname") || ""; } catch { return ""; } };

export default function Login() {
  const [dir, setDir] = useState(null); const [stage, setStage] = useState(null); const [oid, setOid] = useState("");
  const [name, setName] = useState(lastName()); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/api/officers").then(d => d.error ? setErr(d.error) : setDir(d)).catch(() => setErr("Cannot reach the server.")); }, []);
  const go = async () => {
    setErr(""); setBusy(true);
    try {
      const r = await api.post("/api/login", { id: oid, name });
      if (r.error) setErr(r.error); else { try { localStorage.setItem("lastname", name); } catch { /* ignore */ } setOfficer(r); }
    } catch { setErr("Cannot reach the server."); }
    setBusy(false);
  };
  return <main id="main" className="loginwrap">
    <div style={{ position: "fixed", top: 16, right: 16 }}><Switchers /></div>
    <Card className="logincard page-enter">
      <div style={{ marginBottom: 16 }}><Wordmark animate /></div>
      <h1 style={{ fontSize: 24, fontFamily: "var(--font-ui)" }}>Sign in as a checker</h1>
      <p className="muted small">Choose your level in the DPR Cell hierarchy, then your role.</p>
      {!dir && !err && <div className="stack"><Skeleton h={52} /><Skeleton h={52} /></div>}
      {dir && <>
        <div className="grid g2" role="group" aria-label="Level">
          {dir.stages.map((s, i) => <button key={s.id} type="button" className="lvl" aria-pressed={stage === s.id} onClick={() => { setStage(s.id); setOid(""); }}>
            <span className="n">{i + 1}</span><span><b>{s.name}</b><span className="tiny muted" style={{ display: "block" }}>{s.office}</span></span></button>)}
        </div>
        {stage && <div style={{ marginTop: 16 }} role="group" aria-label="Role"><div className="small" style={{ fontWeight: 600, marginBottom: 6 }}>Role</div>
          <div className="row">{dir.officers.filter(o => o.stage_id === stage).map(o =>
            <Button key={o.id} size="sm" variant={oid === o.id ? "primary" : "secondary"} aria-pressed={oid === o.id} onClick={() => setOid(o.id)}>{o.role}{(o.final || stage === "piu") ? " · approves" : ""}</Button>)}</div></div>}
        {oid && <div style={{ marginTop: 16 }}><Field label="Your name" id="login-name">
          <input id="login-name" className="input" value={name} onChange={e => setName(e.target.value)} placeholder="e.g. A. Kumar" autoComplete="name" onKeyDown={e => e.key === "Enter" && name.trim() && go()} /></Field></div>}
      </>}
      {err && <Callout tone="error" className="" >{err}</Callout>}
      <div style={{ marginTop: 16 }}><Button icon="user" disabled={!oid || !name.trim()} loading={busy} onClick={go}>Sign in</Button></div>
      <p className="tiny muted" style={{ marginTop: 12 }}><Icon name="shield" size={14} /> Demonstration sign-in: role and name only, no password. In production this sits behind NHAI single sign-on.</p>
    </Card>
  </main>;
}
