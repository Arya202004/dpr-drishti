/**
 * @module   app/Bell
 * @layer    ui
 * @stability stable
 *
 * Notification bell. Polls GET /api/notifications every 4 s, shows an unread badge, a dropdown list,
 * and a toast for the newest unread item. Clicking an item routes by `kind`
 * (template -> standards, cross -> library, otherwise -> review). POST /api/notifications/read marks all read.
 * The accessible names are translated here (the Hindi switch only rewrites visible text, not aria-label).
 */
import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { t, useLang } from "./i18n";
import { navigate } from "./router";
import { Badge, Button, useToast } from "./ui";

const route = n => n.kind === "template" ? "/standards" : n.kind === "cross" ? `/library/${n.run}` : `/review/${n.run}`;

export default function Bell() {
  const [N, setN] = useState({ items: [], unread: 0 }); const [open, setOpen] = useState(false);
  const last = useRef(null); const box = useRef(null); const toast = useToast(); useLang();
  useEffect(() => {
    let on = true;
    const f = () => api.get("/api/notifications").then(n => {
      if (!on || !n || !n.items) return; setN(n);
      const fresh = n.items.find(x => x.unread);
      if (last.current === null) last.current = fresh ? fresh.id : "";   // first load: remember, never toast old items
      else if (fresh && fresh.id !== last.current) { last.current = fresh.id; toast(fresh.text, { onClick: () => navigate(route(fresh)), actionLabel: "Open" }); }
    }).catch(() => {});
    f(); const t = setInterval(f, 4000); return () => { on = false; clearInterval(t); };
  }, [toast]);
  useEffect(() => {
    if (!open) return undefined;
    const out = e => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    const esc = e => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", out); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", out); document.removeEventListener("keydown", esc); };
  }, [open]);
  const read = () => api.post("/api/notifications/read").then(() => setN(n => ({ items: n.items.map(x => ({ ...x, unread: false })), unread: 0 })));
  return <div className="menu-wrap" ref={box}>
    <Button variant="ghost" size="sm" icon="bell" label={`${t("Notifications")}${N.unread ? `, ${N.unread} ${t("unread")}` : ""}`} aria-expanded={open} onClick={() => { setOpen(!open); if (!open) read(); }}><Badge count={N.unread} /></Button>
    {open && <div className="menu" style={{ width: 340 }} role="region" aria-label={t("Notifications")}>
      <div style={{ padding: "6px 10px", fontWeight: 700 }}>Notifications</div>
      <div style={{ maxHeight: 360, overflow: "auto" }}>
        {N.items.length === 0 && <div className="muted small" style={{ padding: 12 }}>Nothing yet.</div>}
        {N.items.map(n => <div key={n.id} className={"note" + (n.unread ? " un" : "")} role="button" tabIndex={0}
          onClick={() => { setOpen(false); navigate(route(n)); }} onKeyDown={e => e.key === "Enter" && (setOpen(false), navigate(route(n)))}>
          <div className="tiny muted">{n.at}</div><div className="small">{n.text}</div></div>)}
      </div></div>}
  </div>;
}
