/**
 * @module   app/Logo
 * @layer    ui
 * @stability stable
 *
 * Brand mark: a stylised eye whose iris is a road vanishing to a horizon, in a rounded ink-navy square
 * (teal outline, saffron signal). Same design as favicon.svg. `animate` plays a one-off load
 * animation (iris opens, centre-line runs, sun pops); disabled automatically under reduced motion (CSS).
 *
 * Exports: <Logo size animate/>, <Wordmark/>.
 */
import { useId } from "react";

/**
 * @param {{size?:number, animate?:boolean, title?:string}} props
 */
export function Logo({ size = 36, animate = false, title = "DPR Drishti" }) {
  const id = useId().replace(/:/g, "");
  return <svg aria-hidden={title ? undefined : true} className={`logo-mark ${animate ? "animate" : ""}`} width={size} height={size} viewBox="0 0 64 64" role="img" aria-label={title || undefined}>
    <defs>
      <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#1A2B5F" /><stop offset="1" stopColor="#0B1B3A" /></linearGradient>
      <clipPath id={`c${id}`}><circle cx="32" cy="32" r="12.5" /></clipPath>
    </defs>
    <rect width="64" height="64" rx="15" fill={`url(#g${id})`} />
    <path d="M6 32Q32 7 58 32Q32 57 6 32Z" fill="#0FB5AE" fillOpacity=".12" stroke="#0FB5AE" strokeWidth="2.6" strokeLinejoin="round" />
    <g className="iris">
      <circle cx="32" cy="32" r="12.5" fill="#0B1B3A" />
      <g clipPath={`url(#c${id})`}>
        <path d="M18 46L30.6 27h2.8L46 46Z" fill="#E8EEF8" />
        <path className="road-dash" d="M32 47V27" stroke="#F59E0B" strokeWidth="1.5" strokeLinecap="butt" fill="none" strokeDasharray="3 3" />
        <path d="M19 27h26" stroke="#0FB5AE" strokeWidth="1" opacity=".8" />
      </g>
      <circle cx="32" cy="32" r="12.5" fill="none" stroke="#0FB5AE" strokeWidth="1.6" />
    </g>
    <circle className="sun" cx="32" cy="24.6" r="2.1" fill="#F59E0B" />
  </svg>;
}

/** Logo + "DPR Drishti" wordmark with tagline; use as the home link in the header. */
export function Wordmark({ animate, tagline = true }) {
  return <span className="brand"><Logo animate={animate} title="" /><span className="wm">DPR <b>Drishti</b>{tagline && <small>AI-assisted DPR review</small>}</span></span>;
}
