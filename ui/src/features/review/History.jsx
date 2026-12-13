/**
 * @module   features/review/History
 * @layer    ui
 * @stability stable
 *
 * Review > History (COPY_DECK B9; mockup 10). Question: "Who decided what, when, and on what note?" The review record
 * as a table grouped by level (divider: level, received, issued to the consultant), one row per act: when (IST), who,
 * event, on what, why, to whom. A batch of identical decisions by one officer within a minute is shown as one row
 * listing the observations (the record keeps one entry each). The record check line says how many entries were
 * checked and that none was altered (HIS-02) or, failing that, stops the officer (HIS-03).
 *
 * Filters (HIS-04/05/18) are server-side and live in the URL so Back undoes them: `lv` level, `role` officer role,
 * `ev` event, `d` date range (1, 7 or 30 days), `dec=1` decisions only, `mine=1` since my last remark, `order`
 * oldest|newest. Long records show 100 rows at a time.
 *
 * Data in: GET /api/v2/reviews/<rid>/history (cached per review version and filter). Rows: HIS-01..HIS-21, EMP-30.
 */
import { useMemo, useState } from "react";
import { Alert, EmptyState, ObsLink, Skeleton } from "../../app/components";
import { t, useLang } from "../../app/i18n";
import { setQuery } from "../../app/router";
import { plural } from "../../app/format";
import { historyRows } from "./model";
import { useRoles } from "../../app/useRoles";
import { useHistory } from "./useReviewData";

const PAGE = 100;
const DAYS = [["1", "Today"], ["7", "Last 7 days"], ["30", "Last 30 days"]];

const when = ev => String(ev.at || "").replace(" IST", "").replace(", ", " · ");
const sinceIso = days => (days ? new Date(Date.now() - Number(days) * 86400000).toISOString().replace(/\.\d+Z$/, "Z") : "");

/**
 * History tab of a review.
 * @param {{review: object, route: object}} props
 */
export default function History({ review, route }) {
  useLang();
  const q = route.query;
  const order = q.order === "newest" ? "newest" : "oldest";
  const params = { level: q.lv || "", role: q.role || "", event: q.ev || "", since: sinceIso(q.d), decisions_only: q.dec === "1" ? "1" : "", mine: q.mine === "1" ? "1" : "", order: order === "newest" ? "newest" : "" };
  const { data, error } = useHistory(review, params);
  const { data: all } = useHistory(review, {});
  const roles = useRoles();
  const [shown, setShown] = useState(PAGE);
  const groups = useMemo(() => (data ? historyRows(data.events) : []), [data]);
  const officers = useMemo(() => {
    const m = new Map();
    (all ? all.events : []).forEach(e => { if (e.who?.role_id) m.set(e.who.role_id, `${e.who.role_title}${e.who.name ? ` (${e.who.name})` : ""}`); });
    return [...m.entries()];
  }, [all]);
  const byId = useMemo(() => new Map(review.observations.map(o => [o.id, o])), [review.observations]);
  const set = patch => { setShown(PAGE); setQuery(patch, { replace: true }); };
  const rc = data ? data.record_check : review.record_check;
  let budget = shown;

  return (
    <div className="rv-root rv-quiet">
      <div className="hi__bar" role="group" aria-label="Filter the record">
        <select className="form-select" aria-label={t("HIS-04l")} value={q.lv || ""} onChange={e => set({ lv: e.target.value || null })}>
          <option value="">{t("HIS-04l")}</option>
          {(data ? data.levels : []).map(l => <option key={l.n} value={l.n}>{l.label}</option>)}
        </select>
        <select className="form-select" aria-label={t("HIS-04o")} value={q.role || ""} onChange={e => set({ role: e.target.value || null })}>
          <option value="">{t("HIS-04o")}</option>
          {officers.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select>
        <select className="form-select" aria-label={t("HIS-04e")} value={q.ev || ""} onChange={e => set({ ev: e.target.value || null })}>
          <option value="">{t("HIS-04e")}</option>
          {(roles ? roles.event_types : []).map(ev => <option key={ev.code} value={ev.code}>{ev.label}</option>)}
        </select>
        <select className="form-select" aria-label={t("HIS-04d")} value={q.d || ""} onChange={e => set({ d: e.target.value || null })}>
          <option value="">{t("HIS-04d")}</option>
          {DAYS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <label className="hi__chk"><input type="checkbox" checked={q.dec === "1"} onChange={e => set({ dec: e.target.checked ? "1" : null })} />{t("HIS-04x")}</label>
        {rc.ok ? <span className="hi__check">{t("HIS-02")} <em>{t("HIS-02b", { n: plural(rc.entries, "entry", "entries") })}</em></span> : <span className="hi__check" style={{ visibility: "hidden" }} />}
        <span className="hi__seg" role="group" aria-label="Order">
          <button type="button" aria-pressed={order === "newest"} onClick={() => set({ order: "newest" })}>{t("HIS-05n")}</button>
          <button type="button" aria-pressed={order === "oldest"} onClick={() => set({ order: null })}>{t("HIS-05o")}</button>
        </span>
      </div>
      {!rc.ok ? <Alert kind="danger" title="Record check failed.">{t("HIS-03", { n: rc.broken_at })}</Alert> : null}
      {error ? <Alert kind="warning">{error.message}</Alert> : null}
      {!data ? <Skeleton h={320} /> : !data.events.length ? <EmptyState title={t("EMP-30")} /> : (
        <div className="hi__frame">
          <table className="rv-table hi__table">
            <caption className="visually-hidden">Review record, {data.events.length} of {data.total} entries, {order === "oldest" ? "oldest" : "newest"} first. Times are IST.</caption>
            <thead>
              <tr><th scope="col" style={{ width: 150 }}>{t("HIS-20w")}</th><th scope="col" style={{ width: 175 }}>{t("HIS-20o")}</th><th scope="col" style={{ width: 160 }}>{t("HIS-20e")}</th>
                <th scope="col">{t("HIS-20n")}</th><th scope="col">{t("HIS-20y")}</th><th scope="col" style={{ width: 140 }}>{t("HIS-20t")}</th></tr>
            </thead>
            {groups.map((g, gi) => {
              const rows = g.rows.slice(0, Math.max(0, budget));
              budget -= g.rows.length;
              if (!rows.length) return null;
              const lv = (data.levels || []).find(l => l.n === g.level);
              const issued = g.rows.reduce((n, r) => n + ((r.extra && r.extra.issued) || []).length, 0);
              return (
                <tbody key={gi}>
                  <tr className="hi__divider">
                    <td colSpan={6}><strong>{lv ? lv.label : "Review record"}</strong><span className="rv-sep">·</span>{t("HIS-06r", { date: when(g.rows[0]).split(" · ")[0] })}<span className="rv-sep">·</span>{t("HIS-07", { n: issued })}</td>
                  </tr>
                  {rows.map(r => <Row key={r.seq} r={r} review={review} byId={byId} />)}
                </tbody>
              );
            })}
          </table>
        </div>
      )}
      {data && data.events.length > shown ? <p><button type="button" className="rv-link" onClick={() => setShown(s => s + PAGE)}>{t("HIS-21", { n: Math.min(PAGE, data.events.length - shown) })}</button></p> : null}
      <p className="hi__foot">{t("HIS-19")}<span className="rv-sep">·</span>
        <button type="button" className="rv-link" aria-pressed={q.mine === "1"} onClick={() => set({ mine: q.mine === "1" ? null : "1" })}>{q.mine === "1" ? "Show the whole record" : t("HIS-18")}</button></p>
    </div>
  );
}

/** One record row (HIS-08): when, who, event, on what, why, to whom. */
function Row({ r, review, byId }) {
  const who = r.who || {};
  const grades = r.ids ? [...new Set(r.ids.map(id => byId.get(id)?.grade.display).filter(Boolean))] : [];
  const why = r.why || {};
  const reason = why.reason_code ? `${why.reason_label || why.reason_code}${why.reason_text ? ": " : ""}` : "";
  const text = why.reason_text || (r.what === "comment" ? r.after?.text : "");
  const basis = r.basis && r.basis.circular && !reason && !text ? `${r.basis.circular}${r.basis.clause ? ` ${r.basis.clause.replace("page ", "p. ")}` : ""}${r.clock?.window_days ? `: ${r.clock.window_days} days` : ""}` : "";
  let on;
  if (r.ids) {
    on = r.ids.length > 1
      ? <>{r.ids.length} {grades.length === 1 ? grades[0] : "observations"}: <span className="rv-ids">{r.ids.map(id => <ObsLink key={id} rid={review.id} id={id} />)}</span></>
      : <><ObsLink rid={review.id} id={r.ids[0]} /> {grades[0] || ""}</>;
  } else if (r.what === "receipt_recorded") {
    on = `${review.stage_label} ${review.revision}, ${r.after?.documents ?? review.counts.documents} documents`;
  } else if (r.on?.object_type === "certificate") {
    on = r.extra?.certificate?.label || r.on.object_id;
  } else {
    on = <>Review{r.extra?.note_no ? `, Note ${r.extra.note_no}` : ""}</>;
  }
  return (
    <tr>
      <td className="hi__when">{when(r)}</td>
      <td className="hi__who"><em>{who.name || "-"}</em> <span>{who.role_title}</span></td>
      <td className="hi__ev">{r.label}</td>
      <td>{on}</td>
      <td className="hi__why">{reason}{text ? <q>{text}</q> : null}{basis}{r.interpreted || r.basis?.status === "INFERRED" ? <span className="hi__tag">{t("HIS-16")}</span> : null}{r.extra?.demonstration ? <span className="hi__tag">{t("HIS-17")}</span> : null}</td>
      <td>{r.to_whom ? <><em>{r.to_whom.role_title}</em>{r.to_whom.office ? <span className="rv-meta">, {r.to_whom.office}</span> : null}</> : null}</td>
    </tr>
  );
}
