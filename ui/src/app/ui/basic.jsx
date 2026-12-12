/**
 * @module   app/ui/basic
 * @layer    ui
 * @stability stable
 *
 * Basic primitives: Button, Card, Chip, Badge, SeverityChip, Skeleton, EmptyState, Callout, Field, Meter.
 */
import { Icon } from "./Icon";
import { useToast } from "./toast";
import { download } from "../api";

/**
 * Button (or link when `href` is given). Links into `/api/` are downloads: they are fetched with the bearer token
 * (a plain link cannot send it) and saved as a file; a failure is shown as a toast.
 * @param {{variant?:"primary"|"secondary"|"ghost"|"signal"|"danger", size?:"md"|"sm", icon?:string, iconOnly?:boolean,
 *  loading?:boolean, href?:string, label?:string}} props Icon-only buttons need `label` (aria-label + title).
 */
export function Button({ variant = "primary", size = "md", icon, iconOnly, loading, href, label, className = "", children, ...rest }) {
  const toast = useToast();
  const cls = `btn ${variant === "primary" ? "" : variant} ${size === "sm" ? "sm" : ""} ${iconOnly ? "icon" : ""} ${className}`;
  const inner = <>{(loading || icon) && <Icon name={loading ? "spinner" : icon} className={loading ? "spin" : ""} />}{!iconOnly && children}</>;
  if (href && href.startsWith("/api/")) {
    const go = async e => { e.preventDefault(); const r = await download(href); if (r.error) toast(r.error, { tone: "error" }); };
    return <a className={cls} href={href} aria-label={label} onClick={go} {...rest}>{inner}</a>;
  }
  if (href) return <a className={cls} href={href} aria-label={label} {...rest}>{inner}</a>;
  return <button type="button" className={cls} aria-label={label} title={label} disabled={loading || rest.disabled} {...rest}>{inner}</button>;
}

/** Surface container. `interactive` adds hover lift (pair with onClick + role/tabIndex or wrap a link). */
export function Card({ interactive, flat, as: Tag = "div", className = "", children, ...rest }) {
  return <Tag className={`card ${interactive ? "interactive" : ""} ${flat ? "flat" : ""} ${className}`} {...rest}>{children}</Tag>;
}

/** Small pill. `tone`: neutral|accent|ok|critical|major|minor|advisory. `onRemove` renders a remove button. */
export function Chip({ tone = "neutral", icon, onRemove, removeLabel = "Remove", className = "", children, ...rest }) {
  return <span className={`chip ${tone === "neutral" ? "" : tone} ${className}`} {...rest}>{icon && <Icon name={icon} size={14} />}{children}
    {onRemove && <button type="button" onClick={onRemove} aria-label={removeLabel}><Icon name="close" size={14} /></button>}</span>;
}

const SEV = { Critical: ["critical", "fail"], Major: ["major", "warn"], Minor: ["minor", "alert"], Advisory: ["advisory", "info"] };
/** Severity encoded by colour + icon + label (never colour alone). `sev`: Critical|Major|Minor|Advisory. */
export function SeverityChip({ sev, count, className = "" }) {
  const [tone, icon] = SEV[sev] || ["", "info"];
  return <Chip tone={tone} icon={icon} className={className}>{count != null && <span className="tnum">{count}</span>} {sev}</Chip>;
}

/** Numeric notification badge; renders nothing for 0. */
export const Badge = ({ count, label }) => count > 0 ? <span className="badge" aria-label={label || `${count}`}>{count > 99 ? "99+" : count}</span> : null;

/** Loading placeholder. `w`/`h` in px or CSS length. */
export const Skeleton = ({ w = "100%", h = 14, className = "", style }) => <span className={`skeleton ${className}`} style={{ width: w, height: h, ...style }} aria-hidden="true" />;

/** Empty / error / first-run state with optional action. */
export function EmptyState({ icon = "inbox", title, children, action }) {
  return <div className="empty"><Icon name={icon} size={36} className="empty-icon" /><h2 className="h-card">{title}</h2>{children && <p>{children}</p>}{action}</div>;
}

/** Inline message. `tone`: info|warn|error. */
export function Callout({ tone = "info", icon, children, className = "" }) {
  const ic = icon || (tone === "error" ? "warn" : tone === "warn" ? "alert" : "info");
  return <div className={`callout ${tone} ${className}`} role={tone === "error" ? "alert" : "status"}><Icon name={ic} /><div>{children}</div></div>;
}

/** Labelled form control wrapper: `<Field label="Name"><input className="input"/></Field>`; wires htmlFor automatically via `id`. */
export function Field({ label, id, children }) { return <div className="field"><label htmlFor={id}>{label}</label>{children}</div>; }

/** Progress meter 0..1 (role=progressbar). */
export function Meter({ value, label }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return <div className="meter" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label={label}><i style={{ width: Math.max(3, pct) + "%" }} /></div>;
}
