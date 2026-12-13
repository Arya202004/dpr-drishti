/**
 * @module   features/info/Standards
 * @layer    ui
 * @stability stable
 *
 * Standards (COPY_DECK B11; URL /standards): which circulars and codes the checks use, with edition and status.
 * Reading order: the counts (rules read, documents listed, in use, held, not available), version-change gates that
 * apply to the project, a status filter and search, the table of documents, and - in a side pane when a row is
 * selected - the rules read from that document (clause, page, parameter). No primary action (STD: none for officers).
 * Data: GET /api/v2/standards[?status=&q=], GET /api/v2/standards/<id>.
 */
import { useState } from "react";
import { Alert, Drawer, EmptyState, Segmented, StatusTag, Table } from "../../app/components";
import { t, useLang } from "../../app/i18n";
import { useJson } from "../../app/useJson";
import "./strings";

const STATUSES = ["all", "in_use", "held", "not_available"];
const TONE = { in_use: "ok", held: "warn", not_available: "plain" };

/**
 * @returns {JSX.Element}
 */
export default function Standards() {
  useLang();
  document.title = `${t("STD-01")} - DPR Drishti`;
  const [status, setStatus] = useState("all");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(null);
  const qs = new URLSearchParams({ ...(status !== "all" ? { status } : {}), ...(q.trim() ? { q: q.trim() } : {}) });
  const [data, error] = useJson(`/api/v2/standards${qs.toString() ? `?${qs}` : ""}`);
  const [detail] = useJson(open ? `/api/v2/standards/${encodeURIComponent(open.id)}` : null);
  const s = data && data.summary;
  const counts = s ? [["rules", s.rules], ["docs", s.documents], ["use", s.in_use], ["held", s.held], ["na", s.not_available]] : [];

  return (
    <main id="main" className="container info view-enter" tabIndex={-1}>
      <h1>{t("STD-01")}</h1>
      {error ? <Alert kind="danger">{error.message}</Alert> : null}
      <dl className="info__counts">
        {counts.map(([k, v]) => <div key={k}><dt>{t(`STD-c-${k}`)}</dt><dd className="tabular">{v}</dd></div>)}
      </dl>
      {data ? data.version_gates.map(g => (
        <Alert key={g.id} kind={g.status === "in_force" ? "warning" : "info"} title={t("STD-08")}>
          {g.title} - {t("STD-08a", { date: g.applies_from })}; {t("STD-08h", { edition: g.held_edition })} ({g.basis})
        </Alert>
      )) : null}
      <div className="info__bar">
        <Segmented label={t("STD-04")} size="sm" value={status} onChange={setStatus} items={STATUSES.map(id => ({ id, label: t(`STD-04-${id}`) }))} />
        <input className="form-control info__q" type="search" aria-label={t("STD-q")} placeholder={t("STD-q")} value={q} onChange={e => setQ(e.target.value)} />
      </div>
      <Table
        dense
        loading={!data && !error}
        caption={data ? t("STD-05", { n: data.summary.documents, m: data.items.length }) : t("STD-01")}
        rows={data ? data.items : []}
        onRowClick={r => setOpen(r)}
        selectedKey={open && open.id}
        columns={[
          { id: "title", label: t("STD-06t"), sort: r => r.title },
          { id: "issuer", label: t("STD-06i"), sort: r => r.issuer },
          { id: "edition", label: t("STD-06e") },
          { id: "status", label: t("STD-06s"), sort: r => r.status, render: r => <StatusTag code={TONE[r.status] || "plain"}>{t(`STD-04-${r.status}`)}</StatusTag> },
          { id: "rules_used", label: t("STD-06r"), num: true, sort: r => r.rules_used },
        ]}
        empty={<EmptyState title={t("EMP-31", { status: t(`STD-04-${status}`) })} />}
      />
      <p className="muted info__note">{t("STD-12")}</p>
      {open ? (
        <Drawer title={t("STD-07", { title: open.title })} subtitle={`${open.issuer} - ${open.edition}`} onClose={() => setOpen(null)}>
          {!detail ? <span className="skeleton" style={{ height: 120 }} /> : detail.rules && detail.rules.length ? (
            <table className="table compact">
              <thead><tr><th scope="col">{t("STD-07c")}</th><th scope="col" className="num">{t("STD-07p")}</th><th scope="col">{t("STD-07r")}</th></tr></thead>
              <tbody>{detail.rules.map(r => <tr key={r.rule_id}><td>{r.clause}</td><td className="num">{r.page}</td><td>{r.text}</td></tr>)}</tbody>
            </table>
          ) : <p className="muted">{t("STD-07h")}</p>}
        </Drawer>
      ) : null}
    </main>
  );
}
