/**
 * @module   app/components/basic
 * @layer    ui
 * @stability stable
 *
 * Small Bootstrap-semantics components. Contracts:
 *
 *   <Button variant="primary|secondary|link|outline-danger" size="sm" disabled reason="..." onClick>Verb object</Button>
 *       One primary per view (R-DESIGN 4). A disabled action shows its reason beside it (PAT-05) when `reason` is set.
 *   <Link to="/reviews/x/overview" replace>text</Link>   real href, client-side navigation (push unless `replace`)
 *   <Badge>{n}</Badge>                                   count beside a nav item (hidden by the caller when 0)
 *   <GradeTag grade="Critical" />                        icon + label on tint (A2.2)
 *   <StatusTag code="to_decide|accepted|dismissed|referred|issued|proposed|provisional">label</StatusTag>
 *   <AgreementTag state="ALL_AGREE|CH_DIFFERS|..." label="Chainage differs by 70 m" />   (A2.6)
 *   <Alert kind="info|success|warning|danger|secondary" title>body</Alert>
 *   <EmptyState title="..." action={<Link/>}>reason</EmptyState>   title + reason + next step (PAT-06)
 *   <Skeleton h={16} w="40%" />                          loading placeholder (Carbon: skeletons, not spinners)
 *   <SummaryList items={[{key, label, value, refs?}]} /> key-value facts of ONE object; refs render SourceRefs
 */
import { navigate } from "../router";
import Icon from "./Icon";
import { SourceRefs } from "./SourceRef";

export function Button({ variant = "secondary", size, reason, className = "", children, ...rest }) {
  const btn = (
    <button type="button" className={`btn btn-${variant}${size ? ` btn-${size}` : ""} ${className}`} {...rest}>
      {children}
    </button>
  );
  if (!reason || !rest.disabled) return btn;
  return (
    <span className="cluster">
      {btn}
      <span className="small muted" role="note">{reason}</span>
    </span>
  );
}

export function Link({ to, replace = false, children, className, ...rest }) {
  return (
    <a
      href={to}
      className={className}
      onClick={e => {
        if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
        e.preventDefault();
        navigate(to, { replace });
      }}
      {...rest}
    >
      {children}
    </a>
  );
}

export const Badge = ({ children, label }) => <span className="badge" aria-label={label}>{children}</span>;

const GRADE_ICON = { Critical: "critical", Major: "major", Minor: "minor", Advisory: "advisory" };
export function GradeTag({ grade, children }) {
  const k = GRADE_ICON[grade] || "advisory";
  return <span className={`tag ${k}`}><Icon name={k} size={12} />{children || grade}</span>;
}

const STATUS = {
  to_decide: ["plain", "dash"],
  accepted: ["ok", "check"],
  dismissed: ["advisory", "close"],
  referred: ["review", "chevron"],
  issued: ["info", "doc"],
  proposed: ["review", "info"],
  provisional: ["review", "clock"],
  closed: ["advisory", "lock"],
};
export function StatusTag({ code, children }) {
  const [cls, icon] = STATUS[code] || ["plain", "dash"];
  return <span className={`tag ${cls}`}><Icon name={icon} size={12} />{children}</span>;
}

const AGREE = {
  ALL_AGREE: ["ok", "check"],
  CH_DIFFERS: ["warn", "differs"],
  TYPE_DIFFERS: ["warn", "differs"],
  SIZE_DIFFERS: ["warn", "differs"],
  ONE_SOURCE: ["warn", "one"],
  PARTIAL: ["warn", "one"],
  NOT_COMPARABLE: ["plain", "dash"],
  EXISTING_ONLY: ["plain", "dash"],
};
export function AgreementTag({ state, label }) {
  const [cls, icon] = AGREE[state] || ["plain", "dash"];
  return <span className={`tag ${cls}`}><Icon name={icon} size={12} />{label}</span>;
}

export function Alert({ kind = "info", title, children, role }) {
  return (
    <div className={`alert alert-${kind}`} role={role || (kind === "danger" ? "alert" : "status")}>
      <Icon name={kind === "danger" || kind === "warning" ? "warn" : "info"} size={18} />
      <div>{title ? <strong>{title} </strong> : null}{children}</div>
    </div>
  );
}

export function EmptyState({ title, children, action }) {
  return (
    <div className="empty-state">
      <h2>{title}</h2>
      {children ? <p className="ink-2">{children}</p> : null}
      {action || null}
    </div>
  );
}

export const Skeleton = ({ h = 16, w = "100%", style }) => <span className="skeleton" style={{ height: h, width: w, ...style }} aria-hidden="true" />;

export function SummaryList({ items, labelWidth }) {
  return (
    <dl className="summary-list">
      {items.map(it => (
        <div key={it.key || it.label} style={labelWidth ? { gridTemplateColumns: `${labelWidth} 1fr` } : undefined}>
          <dt>{it.label}</dt>
          <dd>
            {it.value}
            {it.refs && it.refs.length ? <> - <SourceRefs refs={it.refs} /></> : null}
          </dd>
        </div>
      ))}
    </dl>
  );
}
