/**
 * @module   app/motion
 * @layer    ui
 * @stability stable
 *
 * Motion primitives. All of them collapse to the final state under `prefers-reduced-motion`.
 *
 * Exports: usePrefersReducedMotion(), <Reveal>, <Stagger>, <CountUp>, <PageTransition>, useInView().
 */
import { Children, useEffect, useRef, useState, useSyncExternalStore } from "react";

const MQ = "(prefers-reduced-motion: reduce)";
const sub = cb => { const m = window.matchMedia(MQ); m.addEventListener("change", cb); return () => m.removeEventListener("change", cb); };
/** @returns {boolean} true when the user asked for reduced motion (live-updating). */
export const usePrefersReducedMotion = () => useSyncExternalStore(sub, () => window.matchMedia(MQ).matches, () => false);

/** Returns [ref, seen]; `seen` flips true once the element enters the viewport. */
export function useInView(rootMargin = "0px 0px -8% 0px") {
  const ref = useRef(null); const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current; if (!el || seen) return undefined;
    if (!("IntersectionObserver" in window)) { setSeen(true); return undefined; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setSeen(true); io.disconnect(); } }, { rootMargin });
    io.observe(el); return () => io.disconnect();
  }, [seen, rootMargin]);
  return [ref, seen];
}

/**
 * Fade + rise on scroll into view.
 * @param {{delay?:number, as?:string, className?:string, children:any}} props `delay` in ms.
 */
export function Reveal({ delay = 0, as: Tag = "div", className = "", children, ...rest }) {
  const reduced = usePrefersReducedMotion(); const [ref, seen] = useInView();
  return <Tag ref={ref} className={`reveal ${seen || reduced ? "in" : ""} ${className}`} style={{ transitionDelay: delay + "ms" }} {...rest}>{children}</Tag>;
}

/** Staggered reveal of each child (step ms apart). Children must accept `style`/`className` (DOM elements or ui components). */
export function Stagger({ step = 60, children }) {
  return Children.toArray(children).map((c, i) => <Reveal key={c.key ?? i} delay={Math.min(i, 12) * step}>{c}</Reveal>);
}

/** Wrap a routed page: re-triggers the fade+rise whenever `routeKey` changes. */
export function PageTransition({ routeKey, children }) { return <div key={routeKey} className="page-enter">{children}</div>; }

/**
 * Count up from 0 to `value` once visible.
 * @param {{value:number, duration?:number, format?:(n:number)=>string, decimals?:number}} props
 */
export function CountUp({ value, duration = 1000, decimals = 0, format }) {
  const reduced = usePrefersReducedMotion(); const [ref, seen] = useInView();
  const [v, setV] = useState(reduced ? value : 0);
  useEffect(() => {
    if (reduced) { setV(value); return undefined; }
    if (!seen) return undefined;
    let raf, start = null;
    const step = ts => { start ??= ts; const p = Math.min(1, (ts - start) / duration); setV(value * (1 - Math.pow(1 - p, 3))); if (p < 1) raf = requestAnimationFrame(step); };
    raf = requestAnimationFrame(step); return () => cancelAnimationFrame(raf);
  }, [value, seen, reduced, duration]);
  const n = Number(v.toFixed(decimals));
  return <span ref={ref} className="tnum">{format ? format(n) : n.toLocaleString()}</span>;
}
