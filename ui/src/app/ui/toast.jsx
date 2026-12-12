/**
 * @module   app/ui/toast
 * @layer    ui
 * @stability stable
 *
 * Toast system. Toasts stack at the top right under the header (never over the bottom action bars or the
 * drawer / dialog footers), auto-dismiss after 5 s (errors 8 s), pause while hovered or focused, can be
 * dismissed with a close button and are announced through an aria-live region (errors use role="alert").
 * Identical messages are merged instead of stacked.
 *
 * Exports: ToastProvider (mount once), useToast() -> push(text, {tone, ms, onClick, actionLabel}).
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { Icon } from "./Icon";

const ToastCtx = createContext(() => {});
const MAX = 4;

/** One toast with its own pausable timer. */
function Toast({ item, onClose }) {
  const [paused, setPaused] = useState(false);
  const left = useRef(item.ms);
  useEffect(() => {
    if (paused) return undefined;
    const started = Date.now();
    const t = setTimeout(onClose, left.current);
    return () => { clearTimeout(t); left.current = Math.max(1200, left.current - (Date.now() - started)); };
  }, [paused, onClose]);
  const act = item.onClick;
  return <div className={`toast ${item.tone}`} role={item.tone === "error" ? "alert" : "status"}
    onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)} onFocus={() => setPaused(true)} onBlur={() => setPaused(false)}>
    <Icon name={item.tone === "error" ? "warn" : item.tone === "ok" ? "check" : "info"} size={18} />
    <span className="toast-text">{item.text}</span>
    {act && <button type="button" className="toast-act" onClick={() => { act(); onClose(); }}>{item.actionLabel || "Open"}</button>}
    <button type="button" className="toast-x" aria-label="Dismiss notification" onClick={onClose}><Icon name="close" size={16} /></button>
  </div>;
}

/** Mount once near the root; renders the live region. */
export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const drop = useCallback(id => setItems(x => x.filter(i => i.id !== id)), []);
  const push = useCallback((text, { tone = "", ms, onClick, actionLabel } = {}) => {
    const id = Math.random().toString(36).slice(2);
    const life = ms || (tone === "error" ? 8000 : 5000);
    setItems(x => [...x.filter(i => i.text !== text), { id, text, tone, ms: life, onClick, actionLabel }].slice(-MAX));
  }, []);
  return <ToastCtx.Provider value={push}>{children}
    <div className="toast-region" aria-live="polite" aria-atomic="false">
      {items.map(i => <Toast key={i.id} item={i} onClose={() => drop(i.id)} />)}
    </div></ToastCtx.Provider>;
}

/** @returns {(text:string, opts?:{tone?:"ok"|"error", ms?:number, onClick?:()=>void, actionLabel?:string})=>void} */
export const useToast = () => useContext(ToastCtx);
