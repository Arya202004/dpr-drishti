/**
 * @module   app/ui/overlay
 * @layer    ui
 * @stability stable
 *
 * Overlay primitives: Tabs, Drawer, Modal, Tooltip and the Toast system (ToastProvider + useToast).
 * Drawer and Modal trap focus, close on Escape and restore focus to the opener.
 */
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Icon } from "./Icon";
import { Button } from "./basic";

/**
 * Accessible tab list (arrow keys move). Controlled.
 * @param {{tabs:{id:string,label:string,icon?:string,count?:number}[], value:string, onChange:(id:string)=>void, label?:string}} props
 */
export function Tabs({ tabs, value, onChange, label = "Sections" }) {
  const onKey = e => {
    const i = tabs.findIndex(t => t.id === value); const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (d) { e.preventDefault(); const n = tabs[(i + d + tabs.length) % tabs.length]; onChange(n.id); document.getElementById("tab-" + n.id)?.focus(); }
  };
  return <div className="tabs" role="tablist" aria-label={label} onKeyDown={onKey}>
    {tabs.map(t => <button key={t.id} id={"tab-" + t.id} role="tab" type="button" className="tab" aria-selected={t.id === value} aria-controls={"panel-" + t.id}
      tabIndex={t.id === value ? 0 : -1} onClick={() => onChange(t.id)}>{t.icon && <Icon name={t.icon} />}{t.label}{t.count != null && <span className="chip tnum">{t.count}</span>}</button>)}
  </div>;
}
/** Panel for a tab: `<TabPanel id="evidence" value={tab}>…</TabPanel>`; renders only when active. */
export const TabPanel = ({ id, value, children }) => value === id ? <div role="tabpanel" id={"panel-" + id} aria-labelledby={"tab-" + id} tabIndex={0}>{children}</div> : null;

function useDialog(open, onClose) {
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const opener = document.activeElement; const el = ref.current;
    const focusables = () => [...el.querySelectorAll('a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex="-1"])')];
    (focusables()[0] || el).focus();
    const key = e => {
      if (e.key === "Escape") { e.stopPropagation(); onClose(); }
      if (e.key === "Tab") { const f = focusables(); if (!f.length) return; const a = f[0], z = f[f.length - 1];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); } }
    };
    document.addEventListener("keydown", key); const prev = document.body.style.overflow; document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", key); document.body.style.overflow = prev; opener && opener.focus && opener.focus(); };
  }, [open, onClose]);
  return ref;
}

/** Right-side sliding panel. `wide` for evidence/page viewers. */
export function Drawer({ open, onClose, title, wide, footer, children }) {
  const ref = useDialog(open, onClose); const id = useId();
  if (!open) return null;
  return createPortal(<><div className="scrim" onClick={onClose} />
    <aside ref={ref} className={`drawer ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-labelledby={id} tabIndex={-1}>
      <div className="drawer-head"><h2 id={id}>{title}</h2><Button variant="ghost" iconOnly icon="close" label="Close" onClick={onClose} /></div>
      <div className="drawer-body">{children}</div>{footer && <div className="modal-foot">{footer}</div>}</aside></>, document.body);
}

/** Centered dialog with optional footer actions. */
export function Modal({ open, onClose, title, footer, children }) {
  const ref = useDialog(open, onClose); const id = useId();
  if (!open) return null;
  return createPortal(<><div className="scrim" onClick={onClose} />
    <div ref={ref} className="modal" role="dialog" aria-modal="true" aria-labelledby={id} tabIndex={-1}>
      <div className="modal-head"><h2 id={id}>{title}</h2><Button variant="ghost" iconOnly icon="close" label="Close" onClick={onClose} /></div>
      <div className="modal-body">{children}</div>{footer && <div className="modal-foot">{footer}</div>}</div></>, document.body);
}

/** Hover/focus tooltip for short labels: `<Tooltip text="Copy"><button>…</button></Tooltip>`. */
export function Tooltip({ text, children }) {
  const [on, setOn] = useState(false); const id = useId();
  return <span className="tip" onMouseEnter={() => setOn(true)} onMouseLeave={() => setOn(false)} onFocus={() => setOn(true)} onBlur={() => setOn(false)} aria-describedby={on ? id : undefined}>
    {children}{on && <span role="tooltip" id={id} className="tip-bubble">{text}</span>}</span>;
}

const ToastCtx = createContext(() => {});
/** Mount once near the root; renders the live region. */
export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((text, { tone = "", ms = 6000, onClick } = {}) => {
    const id = Math.random().toString(36).slice(2); setItems(x => [...x, { id, text, tone, onClick }]);
    setTimeout(() => setItems(x => x.filter(i => i.id !== id)), ms);
  }, []);
  return <ToastCtx.Provider value={push}>{children}
    <div className="toast-region" role="status" aria-live="polite">{items.map(i => <div key={i.id} className={`toast ${i.tone}`} onClick={i.onClick} style={{ cursor: i.onClick ? "pointer" : "default" }}>{i.text}</div>)}</div></ToastCtx.Provider>;
}
/** @returns {(text:string, opts?:{tone?:"ok"|"error", ms?:number, onClick?:()=>void})=>void} */
export const useToast = () => useContext(ToastCtx);
