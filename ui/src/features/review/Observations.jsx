/**
 * @module   features/review/Observations
 * @layer    ui
 * @stability stable
 *
 * Review > Observations (COPY_DECK B4 list, B5 detail; mockups 04, 05, 13). Question: "Which observations are left
 * for me to decide, and which first?" Without `route.params.item` the full-width table shows (filters, chips, count,
 * bulk bar); with it, the three-pane detail (features/review/ObservationDetail). Both read the same filtered, sorted
 * list, so the detail's "2 of 73" and J/K follow the table the officer came from.
 *
 * Filters live in the URL (`?g=Critical&st=to_decide&cat=&doc=&vol=`; `all=1` = no filter), so Back undoes a filter
 * and a pasted link reproduces the view. With no filter in the URL the role lens default applies (e.g. To decide
 * for the level holding the review; the environment volume for the Joint Advisor).
 *
 * Bulk (OBL-22/23, CNF-05): Accept applies to Minor and Advisory only; Refer needs one remark for all; Critical and
 * Major are decided one at a time. Each item gets its own record entry (server). Undo withdraws each decision.
 *
 * Performance: the list is derived once per (bundle, filter) with useMemo; tables over 100 rows are windowed
 * (fixed 32 px rows); sorting is fixed (grade, then chainage), and a filter change glides the remaining rows
 * (app/motion reorder, skipped under reduced motion).
 * Rows: OBL-02..OBL-25, CNF-05, TST-06, EMP-10, EMP-12.
 */
import { useCallback, useMemo, useRef, useState } from "react";
import { api } from "../../app/api";
import { EmptyState, GradeMark, Link, Modal, useSource, useToast } from "../../app/components";
import { t, useLang } from "../../app/i18n";
import { reorder } from "../../app/motion";
import { navigate, setQuery } from "../../app/router";
import { chainageShort } from "../../app/format";
import { GRADES } from "../../app/grades";
import ObservationDetail from "./ObservationDetail";
import { ORIGIN_IDS, STATUS_KEYS, filterLabel, filterObservations, filterQuery, originKeys, readFilter, sortObservations } from "./model";
import { useWindowed } from "../../app/useWindowed";

const ROW_H = 32;
const STATUS_WORDS = { to_decide: "To decide", proposed: "Proposed", accepted: "Accepted", dismissed: "Dismissed", referred: "Referred", regraded: "Re-graded", issued: "Issued" };
const shortRef = label => String(label || "").replace(" - page ", " p. ").replace(" - slide ", " s. ");

/**
 * Observations tab: list, or the detail of `route.params.item`.
 * @param {{review: object, route: object, me: object, reload: () => Promise<void>}} props
 */
export default function Observations({ review, route, reload }) {
  useLang();
  const lens = review.lens || { filter: {}, mode: "read" };
  const filter = useMemo(() => readFilter(route.query, lens.filter), [route.query, lens.filter]);
  const list = useMemo(() => sortObservations(filterObservations(review.observations, filter)), [review.observations, filter]);
  const item = route.params.item;
  if (item) {
    const obs = review.observations.find(o => o.id === item);
    if (!obs) {
      return <EmptyState title={`Observation ${item} was not found`} action={<Link to={`/reviews/${review.id}/observations`}>Open the list</Link>}>This review has no observation with that number.</EmptyState>;
    }
    return <ObservationDetail review={review} list={list} filter={filter} obs={obs} route={route} reload={reload} />;
  }
  return <ObservationList review={review} list={list} filter={filter} route={route} reload={reload} lens={lens} />;
}

function ObservationList({ review, list, filter, route, reload, lens }) {
  const [sel, setSel] = useState(() => new Set());
  const [confirm, setConfirm] = useState(null);
  const body = useRef(null);
  const table = useRef(null);
  const toast = useToast();
  const { openSource } = useSource();
  const perms = review.permissions.actions;
  const selectable = (lens.mode === "decide" && perms.includes("decide")) || perms.includes("refer");
  const total = review.counts.observations;

  const apply = patch => reorder(body.current, () => setQuery(filterQuery({ ...filter, ...patch })));
  const add = (key, v) => { if (v && !(filter[key] || []).includes(v)) apply({ [key]: [...(filter[key] || []), v] }); };
  const originWord = k => t(ORIGIN_IDS[k] || "PRV-07");
  const open = (o, e) => {
    if (e && e.target.closest("button, input, a")) return;
    navigate(`/reviews/${review.id}/observations/${encodeURIComponent(o.id)}${window.location.search}`);
  };
  const win = useWindowed({ count: list.length, rowHeight: ROW_H, scroller: useCallback(() => window, []), anchor: useCallback(() => body.current, []) });

  const ids = list.map(o => o.id);
  const allSel = selectable && ids.length > 0 && ids.every(i => sel.has(i));
  const someSel = selectable && ids.some(i => sel.has(i));
  const chosen = list.filter(o => sel.has(o.id));
  const low = chosen.filter(o => o.grade.gate === "Minor" || o.grade.gate === "Advisory");
  const toggle = id => setSel(s => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });

  const undoAll = async idsDone => {
    for (const id of idsDone) {
      await api.post(`/api/v2/reviews/${review.id}/observations/${encodeURIComponent(id)}/decision`, { action: "clear" }).catch(() => {});
    }
    await reload();
  };
  const runBulk = async () => {
    const c = confirm;
    try {
      await api.post(`/api/v2/reviews/${review.id}/bulk`, { ids: c.ids, action: c.action, reason_text: c.text || "" });
      setConfirm(null);
      setSel(new Set());
      await reload();
      toast(c.action === "accept" ? t("TST-06", { n: c.ids.length }) : t("TST-06r", { n: c.ids.length }), { undo: () => undoAll(c.ids) });
    } catch (e) {
      setConfirm({ ...c, error: e.message });
    }
  };

  const chips = [["grade", filter.grade.join(", ")], ["status", filter.status.map(s => STATUS_WORDS[s] || s).join(", ")], ["category", filter.category.join(", ")],
    ["doc", filter.doc.map(d => (review.documents.find(x => x.id === d) || {}).label || d).join(", ")], ["origin", (filter.origin || []).map(originWord).join(", ")], ["volume", filter.volume ? `${filter.volume} volume` : ""]].filter(([, v]) => v);
  const originOptions = [...new Set(review.observations.flatMap(originKeys))].map(k => [k, originWord(k)]);
  const cats = Object.keys(review.counts.by_category || {}).sort();

  return (
    <div className="rv-root rv-quiet">
      <div className="ol__bar" role="group" aria-label="Filter observations">
        <FilterSelect label={t("OBL-03")} options={GRADES.map(g => [g, g])} onPick={v => add("grade", v)} />
        <FilterSelect label={t("OBL-04")} options={STATUS_KEYS.map(s => [s, STATUS_WORDS[s]])} onPick={v => add("status", v)} />
        <FilterSelect label={t("OBL-05")} options={cats.map(c => [c, c])} onPick={v => add("category", v)} />
        <FilterSelect label={t("OBL-06")} options={review.documents.map(d => [d.id, d.label])} onPick={v => add("doc", v)} />
        {originOptions.length ? <FilterSelect label={t("PRV-05")} options={originOptions} onPick={v => add("origin", v)} /> : null}
        {chips.map(([k, v]) => (
          <span key={k} className="rv-chip">{v}<button type="button" aria-label={t("OBL-08", { f: v })} onClick={() => apply(k === "volume" ? { volume: "" } : { [k]: [] })}>×</button></span>
        ))}
        {chips.length > 1 ? <button type="button" className="rv-link" style={{ fontSize: "var(--fs-13)" }} onClick={() => apply({ grade: [], status: [], category: [], doc: [], origin: [], volume: "" })}>{t("OBL-09")}</button> : null}
        <span className="ol__count" aria-live="polite"><em>{list.length}</em> of {total}<span className="rv-sep">·</span>{t("OBL-02s")}</span>
      </div>

      {selectable && sel.size ? (
        <div className="ol__bulk" role="region" aria-label="Selected observations">
          <strong>{sel.size} selected</strong>
          {perms.includes("decide") && lens.mode === "decide" ? (
            <button type="button" className="btn btn-secondary btn-sm" disabled={!low.length} onClick={() => setConfirm({ action: "accept", ids: low.map(o => o.id) })}>{t("OBL-22a")} ({low.length})</button>
          ) : null}
          {perms.includes("refer") ? <button type="button" className="btn btn-secondary btn-sm" onClick={() => setConfirm({ action: "refer", ids: chosen.map(o => o.id), text: "" })}>{t("OBL-22r", { level: lens.next_level || "" })}</button> : null}
          <button type="button" className="rv-link" onClick={() => setSel(new Set())}>{t("OBL-22c")}</button>
          {chosen.length !== low.length ? <span className="ol__bulk-note">{t("OBL-23")}</span> : null}
        </div>
      ) : null}

      <div className="ol__frame">
        <table className="ol__table" ref={table} aria-rowcount={list.length}>
          <caption className="visually-hidden">{total} observations on this review (all documents, all grades). Showing {list.length}{filter && filterLabel(filter, review.documents, originWord) ? `: ${filterLabel(filter, review.documents, originWord)}` : ""}.</caption>
          <colgroup>
            {selectable ? <col style={{ width: 40 }} /> : null}
            <col style={{ width: 60 }} /><col style={{ width: 104 }} /><col /><col style={{ width: 80 }} /><col style={{ width: 200 }} /><col style={{ width: 150 }} /><col style={{ width: 100 }} />
          </colgroup>
          <thead>
            <tr>
              {selectable ? (
                <th scope="col"><span className="visually-hidden">Select</span><input type="checkbox" aria-label="Select all rows shown" checked={allSel} ref={el => { if (el) el.indeterminate = someSel && !allSel; }}
                  onChange={() => setSel(allSel ? new Set() : new Set(ids))} /></th>
              ) : null}
              <th scope="col">{t("OBL-10")}</th><th scope="col" aria-sort="ascending">{t("OBL-03")} ▴</th><th scope="col">{t("OBL-12")}</th><th scope="col">{t("OBL-13")}</th>
              <th scope="col">{t("OBL-14")}</th><th scope="col">{t("OBL-05")}</th><th scope="col">{t("OBL-04")}</th>
            </tr>
          </thead>
          <tbody ref={body}>
            {win.before ? <tr className="ol__spacer" aria-hidden="true"><td colSpan={8} style={{ height: win.before }} /></tr> : null}
            {list.slice(win.start, win.end).map(o => (
              <tr key={o.id} data-key={o.id} tabIndex={0} aria-selected={sel.has(o.id) ? "true" : undefined} onClick={e => open(o, e)}
                onKeyDown={e => { if (e.key === "Enter" && e.target === e.currentTarget) open(o); }}>
                {selectable ? <td><input type="checkbox" aria-label={`Select ${o.id}`} checked={sel.has(o.id)} onChange={() => toggle(o.id)} /></td> : null}
                <td className="ol__id">{o.id}</td>
                <td><GradeMark grade={o.grade.display} /></td>
                <td title={o.title}>{o.title.split(": ")[0]}</td>
                <td className="rv-meta" title={o.chainage ? `${o.chainage.label} (${o.chainage.basis})` : t("EMP-23")}>{o.chainage ? chainageShort(o.chainage.design_m) : ""}</td>
                <td>
                  {o.refs.length ? (
                    <><button type="button" className="source-ref" aria-label={`${shortRef(o.refs[0].label)}: ${o.refs[0].aria || o.refs[0].label}`} title={o.refs[0].doc_title} onClick={() => openSource(o.refs, 0)}>{shortRef(o.refs[0].label)}</button>
                      {o.refs.length > 1 ? <span className="rv-meta"> +{o.refs.length - 1}</span> : null}</>
                  ) : <span className="rv-meta">-</span>}
                </td>
                <td className="ol__cat">{o.category}</td>
                <td className={o.status.code === "to_decide" && !o.status.proposal ? "ol__st" : "ol__st ol__st--decided"}>{o.status.code === "to_decide" && o.status.proposal ? "Proposed" : o.status.label}</td>
              </tr>
            ))}
            {win.after ? <tr className="ol__spacer" aria-hidden="true"><td colSpan={8} style={{ height: win.after }} /></tr> : null}
          </tbody>
        </table>
        {!list.length ? (
          <EmptyState title={filter.status.includes("to_decide") && !filter.grade.length && review.counts.to_decide === 0 ? t("EMP-12") : t("EMP-10", { filters: filterLabel(filter, review.documents, originWord) })}
            action={<button type="button" className="rv-link" onClick={() => apply({ grade: [], status: [], category: [], doc: [], origin: [], volume: "" })}>{t("OBL-09")}</button>} />
        ) : null}
      </div>
      {lens.mode !== "read" ? <p className="ol__keys">{t("OBL-24")}</p> : null}

      {confirm ? (
        <Modal title={confirm.action === "accept" ? t("CNF-05", { n: confirm.ids.length }) : t("CNF-05r", { n: confirm.ids.length, level: lens.next_level || "" })}
          onClose={() => setConfirm(null)} onConfirm={runBulk}
          confirmLabel={confirm.action === "accept" ? t("CNF-05", { n: confirm.ids.length }).replace("?", "") : t("OBL-22r", { level: lens.next_level || "" })}>
          {confirm.action === "accept" ? <p>{t("CNF-05b", { n: confirm.ids.length, ids: confirm.ids.join(", ") })}</p> : (
            <>
              <p>{confirm.ids.join(", ")}</p>
              <label className="form-label" htmlFor="bulk-remark">{t("OBD-23")}</label>
              <textarea id="bulk-remark" className="form-control" rows={3} value={confirm.text} onChange={e => setConfirm({ ...confirm, text: e.target.value })} />
            </>
          )}
          {confirm.error ? <p className="rv-err" role="alert">{confirm.error}</p> : null}
        </Modal>
      ) : null}
    </div>
  );
}

/** A filter control that adds one value per pick (the chips show and remove what is active). */
function FilterSelect({ label, options, onPick }) {
  return (
    <select className="form-select" aria-label={`Filter by ${label.toLowerCase()}`} value="" onChange={e => onPick(e.target.value)}>
      <option value="">{label}</option>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  );
}
