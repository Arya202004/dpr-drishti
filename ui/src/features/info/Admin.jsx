/**
 * @module   features/info/Admin
 * @layer    ui
 * @stability stable
 *
 * Administration (COPY_DECK B13; URL /admin; Administrator only): Users and roles (the role list by level and the
 * permission matrix, read only), Trail export (the access log or every review's record, as JSON lines or CSV; the
 * export itself is logged), and System status (language model, jobs, reviews kept, record check across all reviews).
 * Data: GET /api/v2/admin/roles, /status, /trail/export.
 */
import { useState } from "react";
import { Alert, Button, Segmented, Table, Tabs, useToast } from "../../app/components";
import { api } from "../../app/api";
import { t, useLang } from "../../app/i18n";
import { dateTime } from "../../app/format";
import { useRoute } from "../../app/router";
import { useJson } from "../../app/useJson";
import "./strings";

const SECTIONS = ["users", "trail", "status"];
const SECTION_IDS = { users: "ADM-02u", trail: "ADM-02t", status: "ADM-02s" };

/**
 * @param {{me: object}} props `me` = GET /api/v2/me
 * @returns {JSX.Element}
 */
export default function Admin({ me }) {
  useLang();
  const route = useRoute();
  const section = SECTIONS.includes(route.query.section) ? route.query.section : "users";
  document.title = `${t("ADM-01")} - DPR Drishti`;
  if (!me.role.actions.includes("administer")) return <main id="main" className="container"><Alert kind="warning">{t("ADM-10")}</Alert></main>;
  return (
    <main id="main" className="container info view-enter" tabIndex={-1}>
      <h1>{t("ADM-01")}</h1>
      <Tabs label={t("ADM-02")} current={section} items={SECTIONS.map(id => ({ id, label: t(SECTION_IDS[id]), to: `/admin?section=${id}` }))} />
      {section === "users" ? <Users /> : section === "trail" ? <Trail /> : <Status />}
    </main>
  );
}

/** Role list and permission matrix. */
function Users() {
  const [d, error] = useJson("/api/v2/admin/roles");
  if (error) return <Alert kind="danger">{error.message}</Alert>;
  const roles = d ? d.roles.filter(r => r.kind !== "evaluator") : [];
  return (
    <>
      <Table dense loading={!d} caption={`${t("ADM-02u")} - ${roles.length}`} rows={roles}
        columns={[
          { id: "title", label: t("ADM-03r"), sort: r => r.title },
          { id: "level", label: t("ADM-03l"), sort: r => r.level || 9, render: r => r.level_short || "-" },
          { id: "office", label: t("ADM-03o") },
          { id: "kind", label: t("ADM-03k") },
        ]} />
      {d ? (
        <Table dense caption={`${t("ADM-06")} - ${d.matrix.length}`} rowKey={r => r.action} rows={d.matrix}
          columns={[{ id: "action", label: t("ADM-06a") }, ...roles.map(r => ({ id: r.id, label: r.title, render: row => (row.roles[r.id] ? t("ADM-06y") : "-") }))]} />
      ) : null}
    </>
  );
}

/** Trail export: scope and format, then a download with the server's file name. */
function Trail() {
  const [scope, setScope] = useState("access");
  const [fmt, setFmt] = useState("jsonl");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const go = async () => {
    setBusy(true);
    try {
      const { blob, name } = await api.getFile(`/api/v2/admin/trail/export?fmt=${fmt}&scope=${scope}`);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = name || `trail.${fmt}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      toast(t("ADM-11", { file: a.download }));
    } catch (e) { toast(e.message); }
    setBusy(false);
  };
  return (
    <section className="rv-section stack" aria-labelledby="adm-trail">
      <h2 id="adm-trail">{t("ADM-09")}</h2>
      <Segmented label={t("ADM-09s")} value={scope} onChange={setScope} items={[{ id: "access", label: t("ADM-09a") }, { id: "reviews", label: t("ADM-09r") }]} />
      <Segmented label={t("ADM-09f")} size="sm" value={fmt} onChange={setFmt} items={[{ id: "jsonl", label: "JSON lines" }, { id: "csv", label: "CSV" }]} />
      <div><Button variant="primary" disabled={busy} onClick={go}>{t("ADM-09d")}</Button></div>
    </section>
  );
}

/** System status and the record check across all reviews. */
function Status() {
  const [d, error] = useJson("/api/v2/admin/status");
  if (error) return <Alert kind="danger">{error.message}</Alert>;
  if (!d) return <span className="skeleton" style={{ height: 160 }} />;
  const on = v => (v ? t("ADM-on") : t("ADM-off"));
  const rc = d.record_check || { reviews: 0, altered: [] };
  return (
    <>
      <section className="rv-section" aria-labelledby="adm-sys">
        <div className="rv-section__h"><h2 id="adm-sys">{t("ADM-02s")}</h2></div>
        <dl className="summary-list">
          {[
            [t("ADM-07a"), on(d.ai && d.ai.enabled)],
            [t("ADM-07b"), d.ai ? `${d.ai.used_today} / ${d.ai.cap}` : "-"],
            [t("ADM-07c"), d.jobs ? `${d.jobs.running} / ${d.jobs.max}` : "-"],
            [t("ADM-07d"), d.jobs ? d.jobs.queued : "-"],
            [t("ADM-07e"), d.last_check ? dateTime(d.last_check) : "-"],
            [t("ADM-07f"), d.reviews_kept],
          ].map(([k, v]) => <div key={k}><dt>{k}</dt><dd className="tabular">{v}</dd></div>)}
        </dl>
      </section>
      <section className="rv-section" aria-labelledby="adm-rc">
        <div className="rv-section__h"><h2 id="adm-rc">{t("ADM-08")}</h2></div>
        <p>{t("ADM-08a", { n: rc.reviews, at: rc.checked_at ? dateTime(rc.checked_at) : "-", k: rc.altered.length })}</p>
        {rc.altered.length ? <ul>{rc.altered.map(a => <li key={a.review_id}><a href={`/reviews/${a.review_id}/history`}>{a.review_id}</a> ({a.broken_at})</li>)}</ul> : null}
      </section>
    </>
  );
}

