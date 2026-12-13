/**
 * @module   app/components/nav
 * @layer    ui
 * @stability stable
 *
 * Navigation components.
 *
 *   <Breadcrumb items={[{label, to}, ..., {label}]} />   hierarchy, not history; last item is not a link (BRC-01)
 *   <Tabs items={[{id, label, count?, to}]} current="overview" label="Review sections" />
 *        nav-tabs, one row, never wraps; counts are hidden when 0 (B0.5). Links push history.
 */
import { Link } from "./basic";

export function Breadcrumb({ items }) {
  return (
    <nav aria-label="Breadcrumb">
      <ol className="breadcrumb">
        {items.map((it, i) => (
          <li key={i}>
            {i < items.length - 1 && it.to ? <Link to={it.to}>{it.label}</Link> : <span aria-current={i === items.length - 1 ? "page" : undefined}>{it.label}</span>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

export function Tabs({ items, current, label }) {
  return (
    <nav aria-label={label}>
      <ul className="nav-tabs">
        {items.map(it => (
          <li key={it.id}>
            <Link to={it.to} aria-current={it.id === current ? "page" : undefined} title={it.title}>
              {it.label}
              {it.count ? <span className="count">{it.count}</span> : null}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
