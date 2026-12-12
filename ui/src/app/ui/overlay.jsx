/**
 * @module   app/ui/overlay
 * @layer    ui
 * @stability stable
 *
 * Overlay primitives: Drawer, Modal and Tooltip. Drawer and Modal trap focus, close on Escape and restore focus
 * to the opener. Tabs live in tabs.jsx, toasts in toast.jsx.
 */
import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Icon } from "./Icon";
import { Button } from "./basic";

const openDialogs = []; // stack: only the topmost dialog reacts to Escape / Tab (a note dialog may sit on the evidence drawer)

function useDialog(open, onClose) {
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const opener = document.activeElement; const el = ref.current; openDialogs.push(el);
    const focusables = () => [...el.querySelectorAll('a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex="-1"])')];
    (focusables()[0] || el).focus();
    const key = e => {
      if (openDialogs[openDialogs.length - 1] !== el) return;
      if (e.key === "Escape") { e.stopPropagation(); onClose(); }
      if (e.key === "Tab") { const f = focusables(); if (!f.length) return; const a = f[0], z = f[f.length - 1];
        if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); } }
    };
    document.addEventListener("keydown", key); const prev = document.body.style.overflow; document.body.style.overflow = "hidden";
    return () => { openDialogs.splice(openDialogs.indexOf(el), 1); document.removeEventListener("keydown", key); document.body.style.overflow = openDialogs.length ? "hidden" : prev; opener && opener.focus && opener.focus(); };
  }, [open, onClose]);
  return ref;
}

/** Right-side sliding panel. `wide` for evidence/page viewers. */
export function Drawer({ open, onClose, title, wide, footer, children }) {
  const ref = useDialog(open, onClose); const id = useId();
  if (!open) return null;
  return createPortal(<><div className="scrim" onClick={onClose} />
    <div ref={ref} className={`drawer ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-labelledby={id} tabIndex={-1}>
      <div className="drawer-head"><h2 id={id}>{title}</h2><Button variant="ghost" iconOnly icon="close" label="Close" onClick={onClose} /></div>
      <div className="drawer-body">{children}</div>{footer && <div className="modal-foot">{footer}</div>}</div></>, document.body);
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
