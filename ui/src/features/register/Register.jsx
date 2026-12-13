/**
 * @module   features/register/Register
 * @layer    ui
 * @stability stable
 *
 * Register tab (COPY_DECK B8, mockup 09): "Do the documents agree on structures, counts and signs?"
 * Section switch (segmented): Counts - Structures - Sign groups; URL ?section=counts|structures|signs.
 *
 *   Structures  one row per structure matched across documents, sorted by design chainage; source columns
 *               Sch B / DPR / BOQ / PnP show a tick and the page when the document gives the design chainage, the
 *               other chainage in --review when it differs, "Not found" when expected and silent, "-" when the
 *               document does not list this class (GLO-78). A row expands (?sel=<id>) to each source's value, quote
 *               and SourceRef, with links to the Corridor views at that chainage and the linked observations.
 *               Filters: state (with counts), class; 50 rows a page (BUILD_PLAN_V2: lists over 100 rows paginate).
 *   Counts      per class, every printed total with its page, the register rows per document, and the state.
 *   Sign groups counts by sign type in Schedule C and the BOQ, the rule checks and the drawing-detected tokens.
 *
 * Contract: `{review, route, me, reload}` (ui/src/README_V2.md). Data: the corridor payload (shared cache with the
 * Corridor tab, features/corridor/useCorridor.js). The role lens from the server pre-filters (differences first,
 * or only structures tied to open Critical / Major observations); "Show everything" clears it (?all=1). Words come
 * from features/corridor/strings.js (REG-* rows of COPY_DECK B8).
 */
import { useMemo } from "react";
import { Ch, EmptyState, Link, ObsLink, Segmented, Skeleton, SourceRef, useSource } from "../../app/components";
import { chainage, chainageRange } from "../../app/format";
import { gradeOf } from "../../app/grades";
import { t, useLang } from "../../app/i18n";
import { setQuery } from "../../app/router";
import { sourceRows } from "../corridor/StructureCard";
import { LensLine, RefLink, StateWords } from "../corridor/parts";
import { DIFF_STATES, index, sourceCell } from "../corridor/model";
import { classTitle, classWords, stateShort } from "../corridor/strings";
import { corridorHref, useCorridor } from "../corridor/useCorridor";

const PAGE = 50;
const SOURCE_COLS = ["Sch B", "DPR", "BOQ", "PnP"];
const STATE_ORDER = ["ALL_AGREE", "CH_DIFFERS", "TYPE_DIFFERS", "SIZE_DIFFERS", "ONE_SOURCE", "PARTIAL", "NOT_COMPARABLE", "EXISTING_ONLY"];
const RULE_IDS = { MATCHES_RULE: "REG-33m", FEWER_THAN_RULE_IMPLIES: "REG-33f", MORE_THAN_RULE_IMPLIES: "REG-33x", NO_VERIFIED_RULE: "REG-33n" };
const VIEW_IDS = [["line", "COR-05l"], ["map", "COR-05m"], ["3d", "COR-05p"], ["sheet", "COR-05s"]];

/** Short locator of a ref for a dense cell: "p. 38", "B37", "slide 15"; the full label is the accessible name. */
function short(ref) {
  if (!ref) return "";
  if (ref.kind === "xlsx") return String(ref.locator?.range || "").split(":")[0];
  if (ref.kind === "pptx") return `slide ${ref.locator?.slide || ref.page}`;
  return `p. ${ref.page}`;
}

/** A SourceRef button with a short locator as its text (dense cells); opens the shared source pane. */
function ShortRef({ refObj, children }) {
  const { openSource } = useSource();
  if (!refObj) return null;
  return (
    <button type="button" className="source-ref" aria-label={`${children || short(refObj)}: ${refObj.aria || refObj.label}`} title={refObj.label} onClick={e => { e.stopPropagation(); openSource([refObj], 0); }}>
      {children || short(refObj)}
    </button>
  );
}

/**
 * Register tab of a review.
 * @param {{review: object, route: object}} props
 * @returns {JSX.Element}
 */
export default function Register({ review, route }) {
  useLang();
  const rid = review.id;
  const { data, error, loading } = useCorridor(rid);
  const q = route.query || {};
  const section = ["counts", "structures", "signs"].includes(q.section) ? q.section : "structures";
  const ix = useMemo(() => (data ? index(data, review.observations) : null), [data, review.observations]);

  if (error) return <EmptyState title={t("REG-40")}>{error.message}</EmptyState>;
  if (loading || !data) return <div aria-busy="true"><Skeleton h={36} w="60%" /><div style={{ height: 12 }} /><Skeleton h={420} /></div>;

  const lens = data.lens;
  const lensOn = lens && lens.id !== "all" && q.all !== "1";
  return (
    <div className="reg">
      <LensLine lens={lens} on={lensOn} onToggle={() => setQuery({ all: lensOn ? "1" : null, state: null })} />
      {section === "structures" ? <Structures data={data} ix={ix} rid={rid} q={q} lens={lensOn ? lens : null} section={section} />
        : section === "counts" ? <><SectionSwitch section={section} /><Counts data={data} /></>
          : <><SectionSwitch section={section} /><Signs data={data} /></>}
    </div>
  );
}

/** Counts - Structures - Sign groups (segmented, ?section=). */
function SectionSwitch({ section }) {
  return (
    <Segmented label={t("REG-20s")} value={section} onChange={v => setQuery({ section: v === "structures" ? null : v, sel: null, pg: null })}
      items={[{ id: "counts", label: t("REG-20c") }, { id: "structures", label: t("REG-20") }, { id: "signs", label: t("REG-20g") }]} />
  );
}

// --------------------------------------------------------------------------------------------------- structures

/** B8.2 structures table with state and class filters, 50 rows a page. */
function Structures({ data, ix, rid, q, lens, section }) {
  const base = lens?.structures ? data.structures.filter(s => lens.structures.includes(s.id)) : data.structures;
  const state = q.state || (lens?.diff_only ? "differ" : "all");
  const cls = q.cls || "all";
  const asc = q.sort !== "desc";
  const counts = {};
  base.forEach(s => { counts[s.st] = (counts[s.st] || 0) + 1; });
  const nDiff = base.filter(s => DIFF_STATES.includes(s.st)).length;
  const rows = base
    .filter(s => state === "all" || (state === "differ" ? DIFF_STATES.includes(s.st) : s.st === state))
    .filter(s => cls === "all" || s.cls === cls)
    .sort((p, r) => ((p.m ?? p.ex ?? 0) - (r.m ?? r.ex ?? 0)) * (asc ? 1 : -1));
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  const selIdx = q.sel ? rows.findIndex(s => s.id === q.sel) : -1;
  const pg = Math.min(pages, Math.max(1, Number(q.pg) || (selIdx >= 0 ? Math.floor(selIdx / PAGE) + 1 : 1)));
  const shown = rows.slice((pg - 1) * PAGE, pg * PAGE);
  const classes = [...new Set(base.map(s => s.cls))];
  const items = [
    { id: "all", label: t("REG-22l"), count: base.length },
    { id: "differ", label: t("REG-22d"), count: nDiff, title: t("REG-22t") },
    ...STATE_ORDER.filter(st => counts[st]).map(st => ({ id: st, label: stateShort(st), count: counts[st] })),
  ];
  const first = shown[0], last = shown[shown.length - 1];
  return (
    <>
      <div className="reg-bar">
        <SectionSwitch section={section} />
        <Segmented label={t("REG-22s")} value={state} onChange={(v, o) => setQuery({ state: v === "all" ? (lens?.diff_only ? "all" : null) : v, pg: null, sel: null }, o)} items={items} />
        <label className="cor-check">
          <span className="visually-hidden">{t("REG-22c")}</span>
          <select className="form-control" value={cls} onChange={e => setQuery({ cls: e.target.value === "all" ? null : e.target.value, pg: null }, { replace: true })}>
            <option value="all">{t("REG-22a")}</option>
            {classes.map(c => <option key={c} value={c}>{classWords(c)}</option>)}
          </select>
        </label>
      </div>
      <div className="reg-wrap">
        <table className="reg-table">
          <caption className="visually-hidden">{t("REG-21", { n: base.length, m: rows.length })}</caption>
          <thead>
            <tr>
              <th scope="col"><span className="visually-hidden">{t("REG-23x")}</span></th>
              <th scope="col" aria-sort={asc ? "ascending" : "descending"}>
                <button type="button" className="btn btn-link reg-sort" onClick={() => setQuery({ sort: asc ? "desc" : null }, { replace: true })}>{t("REG-23d")} {asc ? "▲" : "▼"}</button>
              </th>
              <th scope="col">{t("REG-23e")}</th><th scope="col">{t("REG-23t")}</th><th scope="col">{t("REG-23p")}</th>
              {SOURCE_COLS.map(d => <th scope="col" key={d}>{d}</th>)}
              <th scope="col">{t("REG-23s")}</th><th scope="col"><abbr title={t("REG-23f")}>{t("REG-23o")}</abbr></th>
            </tr>
          </thead>
          <tbody>
            {shown.map(s => <Row key={s.id} s={s} data={data} ix={ix} rid={rid} open={s.id === q.sel} />)}
          </tbody>
        </table>
        {!rows.length ? <div className="cor-empty">{t("REG-24")}</div> : null}
      </div>
      <div className="reg-foot">
        <span>
          {first ? <>{t("REG-25", { range: chainageRange(first.m ?? first.ex, last.m ?? last.ex), n: rows.length })}</> : null} &middot; {t("REG-25t")}
          {" "}&middot; <details className="reg-rules"><summary>{t("REG-26h")}</summary>{t("REG-26")} {t("REG-27")}</details>
        </span>
        {pages > 1 ? (
          <nav className="reg-pager" aria-label={t("REG-29")}>
            <button type="button" className="btn btn-link" disabled={pg <= 1} onClick={() => setQuery({ pg: pg - 1 })}>{t("REG-29p")}</button>
            <span>{t("REG-29x", { pg, n: pages })}</span>
            <button type="button" className="btn btn-link" disabled={pg >= pages} onClick={() => setQuery({ pg: pg + 1 })}>{t("REG-29n")}</button>
          </nav>
        ) : null}
      </div>
    </>
  );
}

/** One structure row; expands in place to its sources (?sel=). */
function Row({ s, data, ix, rid, open }) {
  const toggle = () => setQuery({ sel: open ? null : s.id });
  const obs = s.obs.map(id => ix.obs.get(id)).filter(Boolean);
  return (
    <>
      <tr className={`reg-row${open ? " is-open" : ""}`} onClick={toggle} data-structure={s.id}>
        <td className="reg-tw"><button type="button" aria-expanded={open} aria-label={t(open ? "REG-41h" : "REG-41", { label: s.label, ch: s.m != null ? chainage(s.m) : "" })} onClick={e => { e.stopPropagation(); toggle(); }}>{open ? "▾" : "▸"}</button></td>
        <td><Ch m={s.m} strong={open} /></td>
        <td className="reg-cell--quiet"><Ch m={s.ex} existing /></td>
        <td title={classTitle(s.cls) || undefined}>{s.label}</td>
        <td className="reg-cell--quiet">{s.prop}</td>
        {SOURCE_COLS.map(d => <td key={d}><SourceCell s={s} doc={d} refs={data.refs} /></td>)}
        <td><StateWords state={s.st} label={s.al} /></td>
        <td onClick={e => e.stopPropagation()}>{obs.map(o => <ObsLink key={o.id} rid={rid} id={o.id} title={o.title} />)}</td>
      </tr>
      {open ? (
        <tr className="reg-exp">
          <td />
          <td colSpan={10}><Expanded s={s} data={data} rid={rid} obs={obs} /></td>
        </tr>
      ) : null}
    </>
  );
}

/** What one document says about a structure (tick and page, the other chainage, "Not found" or "-"). */
function SourceCell({ s, doc, refs }) {
  const c = sourceCell(s, doc);
  if (c.kind === "not_expected") return <span className="reg-cell--quiet" title={t("REG-10t", { doc })}>&ndash;</span>;
  if (c.kind === "silent") return <span className="reg-cell--quiet" title={t("REG-11t", { doc })}>{t("REG-11")}</span>;
  const ref = refs[c.src.ref];
  if (c.kind === "differs") return <span className="reg-cell--diff"><Ch m={c.src.m} className="ch--diff" /> <ShortRef refObj={ref} /></span>;
  return <span className="reg-cell--same"><span aria-hidden="true">&#10003; </span><ShortRef refObj={ref} /></span>;
}

/** The expanded row: each source's value, quote and SourceRef, links to the Corridor views and the observations. */
function Expanded({ s, data, rid, obs }) {
  const rows = sourceRows(s);
  const views = VIEW_IDS.filter(([v]) => s.m != null && (v !== "map" || s.geo));
  return (
    <div className="reg-exp__box">
      <table className="reg-exp__src">
        <caption className="visually-hidden">{t("REG-42", { label: s.label })}</caption>
        <tbody>
          {rows.map(r => (
            <tr key={r.ref}>
              <td><RefLink refs={data.refs} id={r.ref} /></td>
              <td><Ch m={r.m} existing={r.facet === "existing"} className={r.differs ? "ch--diff" : ""} /></td>
              <td className={r.differs ? "cor-src__note" : "reg-cell--quiet"}>{r.differs ? r.note : r.facet === "existing" ? t("STC-10") : t("REG-43")}</td>
              <td className="reg-exp__q">{data.refs[r.ref]?.quote ? `"${data.refs[r.ref].quote}"` : ""}</td>
            </tr>
          ))}
          {s.silent.map(d => <tr key={d}><td>{d}</td><td colSpan={3} className="reg-cell--quiet">{t("REG-44")}</td></tr>)}
        </tbody>
      </table>
      <div className="reg-exp__side">
        {views.length ? (
          <>
            <div className="cor-kicker">{t("REG-45")}</div>
            <div className="cluster">{views.map(([v, k]) => <Link key={v} to={corridorHref(rid, { view: v, sel: s.id, ch: s.m })}>{t(k)}</Link>)}</div>
          </>
        ) : <div className="cor-meta">{t("STC-07", { reason: s.unplaced })}</div>}
        <div className="cor-kicker reg-exp__obs-h">{t("REG-23f")}</div>
        <div>{obs.length ? obs.map(o => <ObsLink key={o.id} rid={rid} id={o.id} grade={gradeOf(o)} title={o.title} />) : <span className="cor-meta">{t("REG-46")}</span>}</div>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------------------------------- counts

/** "Count differs: 92, 94 and 95" from a list of printed counts (sorted, distinct). */
const differs = nums => t("REG-39", { list: nums.length > 1 ? `${nums.slice(0, -1).join(", ")} ${t("REG-47")} ${nums[nums.length - 1]}` : nums.join("") });

/** Agreement of the printed counts of one class. */
function countState(values) {
  const nums = [...new Set(values.filter(v => typeof v === "number"))].sort((a, b) => a - b);
  if (nums.length > 1) return { state: "CH_DIFFERS", label: differs(nums) };
  return nums.length ? { state: "ALL_AGREE", label: t("REG-39a") } : { state: "NOT_COMPARABLE", label: t("REG-39c") };
}

/** B8.1 counts as each document prints them. */
function Counts({ data }) {
  const printed = data.counts.printed || {};
  const found = data.counts.rows_found || {};
  const rows = [];
  Object.keys(printed).forEach(cls => {
    const ex = printed[cls].filter(x => /existing/i.test(x.source));
    const pr = printed[cls].filter(x => !/existing/i.test(x.source));
    if (pr.length) rows.push({ cls, stage: t("REG-03y"), cells: pr, found: found[cls] });
    if (ex.length) rows.push({ cls, stage: t("REG-03x"), cells: ex, found: null });
  });
  const docs = new Set(rows.flatMap(r => r.cells.map(c => c.source.split(" ")[0])));
  return (
    <section aria-labelledby="reg-c-h">
      <h2 id="reg-c-h" className="cor-h2">{t("REG-01")}</h2>
      <p className="cor-meta">{t("REG-02", { n: rows.length, d: docs.size })}</p>
      <div className="reg-wrap">
        <table className="reg-table reg-counts">
          <thead><tr><th scope="col">{t("REG-03c")}</th><th scope="col">{t("REG-03e")}</th><th scope="col">{t("REG-03p")}</th><th scope="col">{t("REG-03r")}</th><th scope="col">{t("REG-03s")}</th></tr></thead>
          <tbody>
            {rows.map(r => {
              const st = countState(r.cells.map(c => c.n));
              return (
                <tr key={`${r.cls}${r.stage}`}>
                  <td title={classTitle(r.cls) || undefined}>{classWords(r.cls)}</td>
                  <td>{r.stage}</td>
                  <td><div className="reg-chips">{r.cells.map(c => <span key={c.source}>{c.source.replace(/\s*\(existing\)/, "")}: <b>{c.n}</b> {c.ref ? <ShortRef refObj={data.refs[c.ref]} /> : null}</span>)}</div></td>
                  <td className="reg-cell--quiet">{r.found ? Object.entries(r.found).filter(([, n]) => n).map(([d, n]) => `${d} ${n}`).join(" · ") : "-"}</td>
                  <td><StateWords state={st.state} label={st.label} /></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="cor-meta">{t("REG-12")}</p>
    </section>
  );
}

// --------------------------------------------------------------------------------------------------- signs

/** A printed sign count with its SourceRef, or "Not listed". */
function NRef({ c, refs }) {
  if (!c) return <span className="reg-cell--quiet">{t("REG-38")}</span>;
  return <span><b className="tabular">{c.n}</b> {c.ref ? <ShortRef refObj={refs[c.ref]} /> : null}</span>;
}

/** B8.3 sign groups, rule checks and drawing-detected tokens. */
function Signs({ data }) {
  const sg = data.signs;
  const stateOf = r => (r.state === "SAME" ? { state: "ALL_AGREE", label: t("REG-39s") }
    : r.state === "DIFFERS" ? { state: "CH_DIFFERS", label: differs([r.schC?.n, r.boq?.n].sort((a, b) => a - b)) }
      : { state: "ONE_SOURCE", label: t("REG-39o") });
  return (
    <>
      <section aria-labelledby="reg-s-h">
        <h2 id="reg-s-h" className="cor-h2">{t("REG-30")}</h2>
        <p className="cor-meta">{t("REG-30b")}</p>
        <div className="reg-wrap">
          <table className="reg-table">
            <thead><tr><th scope="col">{t("REG-31g")}</th><th scope="col">Sch C</th><th scope="col">BOQ</th><th scope="col">{t("REG-03s")}</th></tr></thead>
            <tbody>
              {sg.categories.map(r => {
                const st = r.schC && r.boq && r.schC.n !== r.boq.n ? { state: "CH_DIFFERS", label: differs([r.schC.n, r.boq.n].sort((a, b) => a - b)) } : { state: "ALL_AGREE", label: t("REG-39s") };
                return <tr key={r.type}><td><b>{r.type}</b></td><td><NRef c={r.schC} refs={data.refs} /></td><td><NRef c={r.boq} refs={data.refs} /></td><td><StateWords {...st} /></td></tr>;
              })}
              {sg.rows.map(r => {
                const st = stateOf(r);
                return <tr key={r.type}><td style={{ whiteSpace: "normal" }}>{r.type}</td><td><NRef c={r.schC} refs={data.refs} /></td><td><NRef c={r.boq} refs={data.refs} /></td><td><StateWords {...st} /></td></tr>;
              })}
            </tbody>
          </table>
        </div>
      </section>
      {sg.rules.length ? (
        <section aria-labelledby="reg-r-h">
          <h2 id="reg-r-h" className="cor-h2">{t("REG-36")}</h2>
          <div className="reg-wrap">
            <table className="reg-table">
              <thead><tr><th scope="col">{t("REG-31r")}</th><th scope="col">{t("REG-31v")}</th><th scope="col">{t("REG-31i")}</th><th scope="col">{t("REG-31c")}</th><th scope="col">{t("REG-31s")}</th></tr></thead>
              <tbody>
                {sg.rules.map(r => (
                  <tr key={r.rule}>
                    <td style={{ whiteSpace: "normal" }}>{r.rule}</td><td className="tabular">{r.given}</td><td style={{ whiteSpace: "normal" }}>{r.applicable}</td>
                    <td>{RULE_IDS[r.state] ? t(RULE_IDS[r.state]) : r.state}</td>
                    <td>{r.refs.map(id => data.refs[id] ? <SourceRef key={id} ref_={data.refs[id]} /> : null)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
      {Object.keys(sg.detected || {}).length ? (
        <section aria-labelledby="reg-d-h">
          <h2 id="reg-d-h" className="cor-h2">{t("REG-37")}</h2>
          <p className="cor-meta">{t("REG-35")}</p>
          <div className="reg-wrap">
            <table className="reg-table">
              <thead><tr><th scope="col">{t("REG-37t")}</th><th scope="col">{t("REG-37n")}</th></tr></thead>
              <tbody>{Object.entries(sg.detected).map(([k, n]) => <tr key={k}><td>{k}</td><td className="tabular">{n}</td></tr>)}</tbody>
            </table>
          </div>
        </section>
      ) : null}
    </>
  );
}

