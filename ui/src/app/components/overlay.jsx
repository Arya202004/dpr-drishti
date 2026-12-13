/**
 * @module   app/components/overlay
 * @layer    ui
 * @stability stable
 *
 * Floating layers (the only places a shadow is used).
 *
 *   <Modal title="Forward to Regional Office?" onClose confirmLabel="Forward to Regional Office" onConfirm busy>
 *     body </Modal>
 *       Confirmation dialog for acts that leave the officer's hands (COPY_DECK C1); primary first, then Cancel.
 *       `cancelLabel` renames the dismiss button (the shortcut legend uses "Close"). Focus moves into the dialog and returns to the trigger; Esc cancels.
 *   <Drawer title onClose label>body</Drawer>       side pane sliding in from the right (240 ms); Esc closes
 *   <ToastProvider> ... </ToastProvider>; const toast = useToast(); toast("F-04 accepted.", {undo: fn})
 *       One at a time (a new one replaces the last), bottom-right, gone after 6 s (8 s with Undo; NTF-02, PAT-08). aria-live polite.
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import Icon from "./Icon";

export function Modal({ title, children, onClose, onConfirm, confirmLabel, confirmVariant = "primary", cancelLabel = "Cancel", busy = false }) {
  const box = useRef(null);
  useEffect(() => {
    const prev = document.activeElement;
    box.current?.querySelector("button, [href], input, select, textarea")?.focus();
    const onKey = e => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => { window.removeEventListener("keydown", onKey); prev && prev.focus && prev.focus(); };
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title" ref={box}>
        <div className="modal-header"><h2 id="modal-title" style={{ margin: 0, fontSize: "var(--fs-20)" }}>{title}</h2></div>
        <div className="modal-body">{children}</div>
        <div className="modal-footer">
          {onConfirm ? <button type="button" className={`btn btn-${confirmVariant}`} disabled={busy} onClick={onConfirm}>{confirmLabel}</button> : null}
          <button type="button" className="btn btn-link" onClick={onClose}>{cancelLabel}</button>
        </div>
      </div>
    </div>
  );
}

export function Drawer({ title, subtitle, label, onClose, children }) {
  useEffect(() => {
    const onKey = e => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <aside className="drawer" aria-label={label || title}>
      <div className="drawer-header">
        <div><h2 style={{ fontSize: "var(--fs-16)", marginBottom: 2 }}>{title}</h2>{subtitle ? <div className="small muted">{subtitle}</div> : null}</div>
        <button type="button" className="btn-close" aria-label="Close (Esc)" onClick={onClose}><Icon name="close" /></button>
      </div>
      <div className="drawer-body">{children}</div>
    </aside>
  );
}

const ToastCtx = createContext(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const timer = useRef(null);
  const push = useCallback((text, { undo } = {}) => {
    const id = Math.random().toString(36).slice(2);
    setItems([{ id, text, undo }]);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setItems(xs => xs.filter(x => x.id !== id)), undo ? 8000 : 6000);
  }, []);
  useEffect(() => () => clearTimeout(timer.current), []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toast-region" aria-live="polite" role="status">
        {items.map(x => (
          <div className="toast" key={x.id}>
            <span>{x.text}</span>
            {x.undo ? <button type="button" className="btn btn-link" onClick={() => { x.undo(); setItems(xs => xs.filter(y => y.id !== x.id)); }}>Undo</button> : null}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}
