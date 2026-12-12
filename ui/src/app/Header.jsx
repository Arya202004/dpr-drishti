/**
 * @module   app/Header
 * @layer    ui
 * @stability stable
 *
 * Application header: logo/wordmark (home link), primary navigation (`aria-current` only on the exact route),
 * AI status chip, language + theme toggles, notification bell and the officer menu (name, role, level, sign out).
 * At phone width the header is two compact rows (controls, then a scrollable nav) instead of a tall stack.
 */
import { useEffect, useRef, useState } from "react";
import { api, setOfficer, useOfficer } from "./api";
import { hrefTo, navigate } from "./router";
import { Wordmark } from "./Logo";
import { Button, Icon } from "./ui";
import Switchers from "./Switchers";
import AiStatus from "./AiStatus";
import Bell from "./Bell";

const NAV = [["home", "/", "home", "Home"], ["library", "/library", "library", "Library"], ["report", "/report", "report", "Report"],
  ["approvals", "/approvals", "gavel", "Approvals"], ["standards", "/standards", "book", "Standards"], ["history", "/history", "history", "History"], ["about", "/about", "info", "About"]];

/** @param {{route:string, runId?:string|null}} props `route` is the active route name; `runId` deep-links Library/Report. */
export default function Header({ route, runId }) {
  const me = useOfficer(); const [open, setOpen] = useState(false); const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const f = e => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    const k = e => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k);
    return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); };
  }, [open]);
  const signOut = async () => { try { await api.post("/api/logout"); } catch { /* offline: still sign out locally */ } setOfficer(null); navigate("/"); };
  return <header className="app-header">
    <a href={hrefTo("/")} className="brand-link"><Wordmark /></a>
    <nav className="nav" aria-label="Primary">
      {NAV.map(([r, p, icon, label]) => <a key={r} href={hrefTo((r === "library" || r === "report") && runId ? `${p}/${runId}` : p)} aria-current={route === r ? "page" : undefined}><Icon name={icon} /><span>{label}</span></a>)}
    </nav>
    <span className="spacer" />
    <AiStatus /><Switchers /><Bell />
    {me && <div className="menu-wrap" ref={box}>
      <Button variant="secondary" size="sm" icon="user" aria-haspopup="menu" aria-expanded={open} label={me.name} onClick={() => setOpen(!open)}><span className="hide-sm">{me.name}</span></Button>
      {open && <div className="menu" role="menu">
        <div style={{ padding: "8px 12px" }}><b>{me.name}</b><div className="small muted">{me.role}</div><div className="small muted">Level {me.level} · {me.stage_name}</div></div>
        <button className="item" role="menuitem" type="button" onClick={signOut}><Icon name="logout" /> Sign out</button></div>}
    </div>}
  </header>;
}
