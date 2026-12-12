/**
 * @module   app/ui/tabs
 * @layer    ui
 * @stability stable
 *
 * Accessible tab list with a horizontally scrollable strip: edge fades and scroll buttons show when more tabs
 * are off-screen, the selected tab is scrolled into view, arrow keys / Home / End move between tabs.
 * `aria-controls` is emitted only when the caller says a matching panel exists (`controls`), so it never
 * points at a missing id. Panel ids derive from the tab id.
 *
 * Exports: Tabs, TabPanel.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Icon } from "./Icon";

/**
 * Controlled tab list.
 * @param {{tabs:{id:string,label:string,icon?:string,count?:number}[], value:string, onChange:(id:string)=>void,
 *   label?:string, controls?:boolean, sticky?:boolean}} props `controls`: a `panel-<id>` element exists for the active tab.
 */
export function Tabs({ tabs, value, onChange, label = "Sections", controls = false }) {
  const strip = useRef(null);
  const [edge, setEdge] = useState({ l: false, r: false });
  const measure = useCallback(() => {
    const el = strip.current; if (!el) return;
    setEdge({ l: el.scrollLeft > 4, r: el.scrollLeft + el.clientWidth < el.scrollWidth - 4 });
  }, []);
  useEffect(() => {
    const el = strip.current; if (!el) return undefined;
    measure(); el.addEventListener("scroll", measure, { passive: true }); window.addEventListener("resize", measure);
    return () => { el.removeEventListener("scroll", measure); window.removeEventListener("resize", measure); };
  }, [measure, tabs.length]);
  useEffect(() => {
    const el = strip.current?.querySelector('[aria-selected="true"]');
    if (el && el.scrollIntoView) el.scrollIntoView({ inline: "center", block: "nearest", behavior: "auto" });
    measure();
  }, [value, measure]);
  const onKey = e => {
    const i = tabs.findIndex(t => t.id === value);
    const n = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : null;
    if (n == null) return;
    e.preventDefault();
    const next = tabs[(n + tabs.length) % tabs.length]; onChange(next.id); document.getElementById("tab-" + next.id)?.focus();
  };
  const nudge = d => strip.current?.scrollBy({ left: d * Math.max(160, strip.current.clientWidth * 0.6), behavior: "smooth" });
  return <div className={`tabs-wrap ${edge.l ? "fade-l" : ""} ${edge.r ? "fade-r" : ""}`}>
    {edge.l && <button type="button" className="tabs-nudge l" tabIndex={-1} aria-hidden="true" onClick={() => nudge(-1)}><Icon name="back" size={18} /></button>}
    <div className="tabs" role="tablist" aria-label={label} onKeyDown={onKey} ref={strip}>
      {tabs.map(t => <button key={t.id} id={"tab-" + t.id} role="tab" type="button" className="tab" aria-selected={t.id === value}
        aria-controls={controls && t.id === value ? "panel-" + t.id : undefined} tabIndex={t.id === value ? 0 : -1} onClick={() => onChange(t.id)}>
        {t.icon && <Icon name={t.icon} />}{t.label}{t.count != null && <span className="chip tnum">{t.count}</span>}</button>)}
    </div>
    {edge.r && <button type="button" className="tabs-nudge r" tabIndex={-1} aria-hidden="true" onClick={() => nudge(1)}><Icon name="next" size={18} /></button>}
  </div>;
}

/** Panel for a tab: `<TabPanel id="evidence" value={tab}>…</TabPanel>`; renders only when active. */
export const TabPanel = ({ id, value, children }) => value === id
  ? <div role="tabpanel" id={"panel-" + id} aria-labelledby={"tab-" + id} tabIndex={0}>{children}</div> : null;
