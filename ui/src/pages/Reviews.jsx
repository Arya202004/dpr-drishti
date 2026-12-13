/**
 * @module   pages/Reviews
 * @layer    ui
 * @stability stable
 *
 * Reviews > Inbox / Sent / Closed / All (COPY_DECK B2), the home of every working role. Data: GET
 * /api/v2/reviews?view=. The view and the active tile filter live in the URL (`?view=sent&due=7`), so Back undoes a
 * filter. Tiles exist only for inbox counts and each one filters the table below (NAVIGATION_IA 8.1).
 */
import { useEffect, useState } from "react";
import { api } from "../app/api";
import { Alert, EmptyState, Link, StatusTag, Table } from "../app/components";
import { t, useLang } from "../app/i18n";
import { navigate, setQuery, useRoute } from "../app/router";
import { plural } from "../app/format";

const VIEWS = ["inbox", "sent", "closed", "all"];

export default function Reviews({ me }) {
  useLang();
  const route = useRoute();
  const view = VIEWS.includes(route.query.view) ? route.query.view : "inbox";
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => { document.title = `${t("INB-01")} - DPR Drishti`; }, []);
  useEffect(() => {
    let live = true;
    setData(null);
    api.get(`/api/v2/reviews?view=${view}`).then(d => live && setData(d)).catch(e => live && setError(e));
    return () => { live = false; };
  }, [view, me && me.act_as]);

  const due = route.query.due ? Number(route.query.due) : null;
  const crit = route.query.critical === "1";
  let rows = data ? data.items : [];
  if (due != null) rows = rows.filter(r => r.days_left != null && r.days_left <= due);
  if (crit) rows = rows.filter(r => r.critical_to_decide > 0);
  const q = (route.query.q || "").trim().toLowerCase();
  if (q) rows = rows.filter(r => `${r.full_title} ${r.nh} ${r.stage_label} ${r.revision}`.toLowerCase().includes(q));
  const filtered = due != null || crit || Boolean(q);

  return (
    <main id="main" className="container view-enter" tabIndex={-1}>
      <div className="cluster" style={{ justifyContent: "space-between" }}>
        <h1>{t("INB-01")}</h1>
        {/* INB-PD-01 "Record receipt of a submission" (B14) is added with the upload screen; no dead button here. */}
      </div>
      <nav aria-label="Review views">
        <ul className="nav-tabs">
          {VIEWS.map(v => (
            <li key={v}>
              <Link to={`/reviews?view=${v}`} aria-current={v === view ? "page" : undefined}>
                {t(`INB-02-${v}`)}{data && data.counts[v] ? <span className="count">{data.counts[v]}</span> : null}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {error ? <Alert kind="danger">{error.message}</Alert> : null}
      {view === "inbox" && data && data.tiles.length ? (
        <div className="tiles" role="group" aria-label="Filters">
          {data.tiles.map(tile => {
            const pressed = (tile.filter.due && due === tile.filter.due) || (tile.filter.critical && crit) || (!Object.keys(tile.filter).length && !filtered);
            return (
              <button key={tile.id} type="button" className="tile" aria-pressed={pressed ? "true" : "false"}
                onClick={() => setQuery({ due: tile.filter.due || null, critical: tile.filter.critical ? "1" : null })}>
                <span>{tile.label}</span>
                <span className="value">{tile.value}</span>
                <span className="scope">{tile.scope}</span>
                <span className="asof">As of {data.as_of}</span>
              </button>
            );
          })}
        </div>
      ) : null}
      <Table
        loading={!data && !error}
        caption={view === "inbox" ? t("INB-05", { n: rows.length }) : `${t(`INB-02-${view}`)} - ${rows.length}`}
        rows={rows}
        onRowClick={r => navigate(`/reviews/${r.id}`)}
        defaultSort={{ id: "due", dir: "asc" }}
        columns={[
          { id: "title", label: t("INB-06"), sort: r => r.title, render: r => <Link to={`/reviews/${r.id}`} onClick={e => e.stopPropagation()}>{r.title}</Link> },
          { id: "received", label: t("INB-07"), sort: r => r.received_utc, render: r => r.received },
          { id: "due", label: t("INB-08"), sort: r => r.due_utc, render: r => r.overdue_days ? `Overdue by ${plural(r.overdue_days, "day")}` : `${r.due} (${plural(r.days_left ?? 0, "day")})` },
          { id: "level", label: "Level", sort: r => r.level, render: r => r.status === "closed" ? <StatusTag code="closed">Closed</StatusTag> : r.level_short },
          { id: "to_decide", label: t("INB-PD-06"), num: true, sort: r => r.to_decide, render: r => `${r.to_decide} of ${r.observations}` },
          { id: "crit", label: t("INB-PD-07"), num: true, sort: r => r.critical_to_decide, render: r => r.critical_to_decide },
          { id: "next", label: t("INB-09"), render: r => r.next_move },
        ]}
        empty={
          filtered ? <EmptyState title={t("EMP-04")} action={<Link to={`/reviews?view=${view}`}>Clear filters</Link>} />
            : view === "inbox" ? <EmptyState title={t("EMP-01")} action={data && data.counts.sent ? <Link to="/reviews?view=sent">Open Sent ({data.counts.sent})</Link> : null} />
            : view === "sent" ? <EmptyState title={t("EMP-02")} /> : <EmptyState title={t("EMP-03")} />
        }
      />
    </main>
  );
}
