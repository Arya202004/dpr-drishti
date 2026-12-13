/**
 * @module   features/desk/Desk
 * @layer    ui
 * @stability stable
 *
 * The role desk, home of every working role (COPY_DECK B2; mockups 02 and 12): title and the role's one primary
 * action, Inbox / Sent / Closed / All with counts, Stage and NH filters, filter tiles (each counts rows of the table
 * below and filters it, NAVIGATION_IA 8.1), the table with the columns of this role, and the role's insights.
 * Nothing is computed here: every number is in the payload of GET /api/v2/me/desk, shaped for the acting role.
 *
 * URL state: `?view=sent&tile=critical&stage=DPR&nh=NH-753B&q=text`; a filter pushes, so Back undoes it. J / K move
 * the highlighted row and Enter opens it (app/keymap). The table windows itself above 100 rows (fixed 56 px rows).
 * The Appraisal desk adds the brief of its review under the table (AppraisalHome).
 */
import { useState } from "react";
import { api } from "../../app/api";
import { Alert, EmptyState, Link, Modal, Table, useToast } from "../../app/components";
import { has, t, useLang } from "../../app/i18n";
import { navigate, setQuery, useRoute } from "../../app/router";
import { plural } from "../../app/format";
import AppraisalHome from "./AppraisalHome";
import Insights from "./Insights";
import { VIEWS, cellParts, filterRows, readDesk, sentBy } from "./model";
import { useDesk } from "./useDesk";
import "./strings";

/** The label of a tile or column: the registered words of its row id, else the server's label. */
const word = (id, fallback) => (id && has(id) ? t(id) : fallback);

/** Days-left text of a Due cell ("27 days"). */
const days = n => t(n === 1 ? "DSK-15o" : "DSK-15", { n });

/** Words of one cell value: "29 of 41", a text, or a dash. */
function Cell({ value }) {
  const c = cellParts(value);
  if (c.kind === "ratio") return <span className="tabular">{t("DSK-18", { n: c.n, m: c.of })}</span>;
  return c.kind === "none" ? <span className="muted">-</span> : <>{c.text}</>;
}

/** Sortable value of a cell. */
const sortValue = v => { const c = cellParts(v); return c.kind === "ratio" ? Number(c.n) : c.kind === "none" ? null : Number.isNaN(Number(c.text)) ? c.text : Number(c.text); };

/**
 * The desk screen.
 * @returns {JSX.Element}
 */
export default function Desk() {
  useLang();
  const route = useRoute();
  const toast = useToast();
  const state = readDesk(route.query);
  const { desk, error } = useDesk(state, route.path);
  const [pull, setPull] = useState(null);
  const view = state.view;
  document.title = `${t("INB-01")} - DPR Drishti`;

  const items = desk ? filterRows(desk.table.items, state.q) : [];
  const filtered = Boolean(state.tile || state.stage || state.nh || state.q);
  const lookup = (it, key) => (it.cells && key in it.cells ? it.cells[key] : it[key]);
  const columns = desk ? [
    { id: "title", label: t("INB-06"), sort: r => r.title, render: r => <ReviewCell item={r} view={view} onPull={setPull} /> },
    ...desk.columns.map(c => ({
      id: c.key, label: word(c.id, c.label), num: ["to_decide", "critical_to_decide"].includes(c.key), sort: r => sortValue(lookup(r, c.key)),
      render: r => (c.key === "due" ? <DueCell item={r} /> : c.key === "next_move" && lookup(r, c.key) === "You" ? <strong>{lookup(r, c.key)}</strong> : <Cell value={lookup(r, c.key)} />),
    })),
    ...(view === "sent" ? [{ id: "opened", label: t("INB-12"), render: r => r.opened || t("DSK-22") }] : []),
  ] : [];
  const dueCol = columns.some(c => c.id === "due");

  const doPull = async () => {
    const r = pull;
    try {
      await api.post(`/api/v2/reviews/${r.id}/pull-back`);
      toast(t("TST-20", { review: r.title }));
    } catch (e) { toast(e.message); }
    setPull(null);
    setQuery({ view: "inbox" }, { replace: true });
  };

  return (
    <main id="main" className="container desk view-enter" tabIndex={-1}>
      <div className="desk__head">
        <h1>{desk && desk.desk.id === "chairman" ? t("INB-CHR-01") : t("INB-01")}</h1>
        {desk && desk.desk.primary_action ? <Link to={desk.desk.primary_action.path} className="btn btn-primary">{word(desk.desk.primary_action.copy_id, desk.desk.primary_action.label)}</Link> : null}
      </div>
      <nav aria-label={t("DSK-11")}>
        <ul className="nav-tabs">
          {VIEWS.map(v => (
            <li key={v}>
              <Link to={`/reviews?view=${v}`} aria-current={v === view ? "page" : undefined}>
                {t(`INB-02-${v}`)}{desk ? <span className="count">{desk.counts[v] || ""}</span> : <span className="count">&nbsp;</span>}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {error && !desk ? <Alert kind="danger">{error.message}</Alert> : null}
      <div className="desk__filters">
        {desk && desk.filters.stages.length ? <Filter label={t("INB-03")} value={state.stage} all={`${t("INB-03")}: ${t("DSK-10")}`} options={desk.filters.stages} onChange={v => setQuery({ stage: v })} /> : null}
        {desk && desk.filters.nhs.length ? <Filter label={t("INB-04")} value={state.nh} all={`${t("INB-04")}: ${t("DSK-10")}`} options={desk.filters.nhs} onChange={v => setQuery({ nh: v })} /> : null}
        {desk ? <span className="desk__asof">{t("DSK-08", { at: desk.as_of })}</span> : null}
      </div>
      {view === "inbox" && desk && desk.tiles.length ? (
        <div className="tiles" role="group" aria-label={t("DSK-09")}>
          {desk.tiles.map(tile => {
            const pressed = state.tile === tile.id || (!state.tile && tile.id === "with_you");
            return (
              <button key={tile.id} type="button" className="tile" aria-pressed={pressed ? "true" : "false"} onClick={() => setQuery({ tile: tile.id === "with_you" ? null : tile.id })}>
                <span>{word(tile.copy_id, tile.label)}</span>
                <span className="value">{tile.value}</span>
                <span className="scope">{tile.scope}</span>
              </button>
            );
          })}
        </div>
      ) : null}
      <Table
        loading={!desk && !error}
        caption={desk ? (view === "inbox" ? t("DSK-20", { n: items.length }) : t("DSK-16", { view: t(`INB-02-${view}`), n: items.length })) : t("DSK-12")}
        rows={items}
        columns={columns}
        rowHeight={56}
        stepRows
        onRowClick={r => navigate(`/reviews/${r.id}`)}
        defaultSort={dueCol ? { id: "due", dir: "asc" } : undefined}
        empty={desk ? <Empty desk={desk} filtered={filtered} view={view} /> : null}
      />
      {desk ? <Insights insights={desk.insights} /> : null}
      {desk && desk.desk.id === "appraisal" && view === "inbox" && items.length ? <AppraisalHome reviewId={items[0].id} /> : null}
      {pull ? (
        <Modal title={t("CNF-20t", { review: pull.title })} onClose={() => setPull(null)} onConfirm={doPull} confirmLabel={t("INB-11")}>
          {t("CNF-20b", { role: pull.next_move })}
        </Modal>
      ) : null}
    </main>
  );
}

/** First cell: the review as a link, with the facts that identify it on a second line. */
function ReviewCell({ item, view, onPull }) {
  const bits = [item.extent, item.documents != null ? plural(item.documents, "document") : null, item.received ? `${t("INB-07").toLowerCase()} ${item.received}` : null, sentBy(item.sent_by)].filter(Boolean);
  return (
    <div className="desk__review">
      <Link to={`/reviews/${item.id}`} onClick={e => e.stopPropagation()}>{item.title}</Link>
      <span className="desk__sub">{bits.join(" · ")}</span>
      {view === "sent" && !item.opened ? <button type="button" className="btn btn-link desk__pull" onClick={e => { e.stopPropagation(); onPull(item); }}>{t("INB-11")}</button> : null}
    </div>
  );
}

/** Due cell: the date and days left, or the lateness in words (INB-10), never colour alone. */
function DueCell({ item }) {
  if (item.overdue_days) return <strong>{t("INB-10", { n: item.overdue_days })}</strong>;
  if (!item.due) return <span className="muted">-</span>;
  return <span><em>{item.due}</em> <span className="muted">{item.days_left != null ? days(item.days_left) : ""}</span></span>;
}

/** A select filter of the table ("Stage: All"). */
function Filter({ label, value, all, options, onChange }) {
  return (
    <select className="form-select desk__select" aria-label={label} value={value || ""} onChange={e => onChange(e.target.value || null)}>
      <option value="">{all}</option>
      {options.map(o => <option key={o} value={o}>{`${label}: ${o}`}</option>)}
    </select>
  );
}

/** Empty states EMP-01..EMP-04 and INB-CHR-02, chosen by the server (`desk.empty`). */
function Empty({ desk, filtered, view }) {
  const e = desk.empty;
  if (filtered) return <EmptyState title={t("EMP-04")} action={<Link to={`/reviews?view=${view}`}>{t("DSK-13")}</Link>} />;
  if (!e) return null;
  const sent = desk.counts.sent;
  return (
    <EmptyState title={has(e.id) ? t(e.id) : e.title_id} action={e.id === "EMP-01" && sent ? <Link to="/reviews?view=sent">{t("DSK-14", { n: sent })}</Link> : e.id === "INB-CHR-02" ? <Link to="/reviews?view=all">{t("INB-02-all")}</Link> : null} />
  );
}
