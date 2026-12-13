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
 * or only structures tied to open Critical / Major observations); "Show everything" clears it (?all=1).
 */
import { useMemo } from "react";
import { EmptyState, Link, Skeleton, SourceRef, useSource } from "../../app/components";
import { chainage, chainageRange, plural } from "../../app/format";
import { setQuery } from "../../app/router";
import { sourceRows } from "../corridor/StructureCard";
import { Ch, ObsLink, RefLink, Segmented, StateWords } from "../corridor/parts";
import { CLASS_TITLE, DIFF_STATES, STATE_SHORT, index, sourceCell } from "../corridor/model";
import { corridorHref, useCorridor } from "../corridor/useCorridor";
import "../corridor/styles";

const PAGE = 50;
const SOURCE_COLS = ["Sch B", "DPR", "BOQ", "PnP"];
const STATE_ORDER = ["ALL_AGREE", "CH_DIFFERS", "TYPE_DIFFERS", "SIZE_DIFFERS", "ONE_SOURCE", "PARTIAL", "NOT_COMPARABLE", "EXISTING_ONLY"];
const CLASS_WORDS = {
  MAJOR_BRIDGE: "Major bridges", MINOR_BRIDGE: "Minor bridges", CULVERT_BOX: "Box culverts", CULVERT_PIPE: "Pipe culverts",
  CANAL_SYPHON: "Canal syphons", FLYOVER: "Flyovers", VUP: "VUP", LVUP: "LVUP", SVUP: "SVUP", PUP: "PUP", FOB: "FOB",
};
const RULE_WORDS = {
  MATCHES_RULE: "Matches the rule", FEWER_THAN_RULE_IMPLIES: "Fewer than the rule implies",
  MORE_THAN_RULE_IMPLIES: "More than the rule implies", NO_VERIFIED_RULE: "No verified rule",
};

/** Short locator of a ref for a dense cell: "p. 38", "B37", "slide 15"; the full label is the accessible name. */
function short(ref) {
  if (!ref) return "";
  if (ref.kind === "xlsx") return String(ref.locator?.range || "").split(":")[0];
  if (ref.kind === "pptx") return `slide ${ref.locator?.slide || ref.page}`;
  return `p. ${ref.page}`;
}

function ShortRef({ refObj, children }) {
  const { openSource } = useSource();
  if (!refObj) return null;
  return (
    <button type="button" className="source-ref" aria-label={`${children || short(refObj)}: ${refObj.aria || refObj.label}`} title={refObj.label} onClick={e => { e.stopPropagation(); openSource([refObj], 0); }}>
      {children || short(refObj)}
    </button>
  );
}

export default function Register({ review, route }) {
  const rid = review.id;
  const { data, error, loading } = useCorridor(rid);
  const q = route.query || {};
  const section = ["counts", "structures", "signs"].includes(q.section) ? q.section : "structures";
  const ix = useMemo(() => (data ? index(data, review.observations) : null), [data, review.observations]);

  if (error) return <EmptyState title="The register could not be loaded">{error.message}</EmptyState>;
  if (loading || !data) return <div aria-busy="true"><Skeleton h={36} w="60%" /><div style={{ height: 12 }} /><Skeleton h={420} /></div>;

  const lens = data.lens;
  const lensOn = lens && lens.id !== "all" && q.all !== "1";
  return (
    <div className="reg">
      {lens && lens.id !== "all" ? (
        <div className="cor-lens" role="status">
          {lensOn ? <><strong>{lens.label}.</strong> {lens.note}</> : <>Showing everything.</>}
          <button type="button" className="btn btn-link" onClick={() => setQuery({ all: lensOn ? "1" : null, state: null })}>{lensOn ? "Show everything" : `Back to ${lens.label.toLowerCase()}`}</button>
        </div>
      ) : null}
      {section === "structures" ? <Structures data={data} ix={ix} rid={rid} q={q} lens={lensOn ? lens : null} section={section} />
        : section === "counts" ? <><SectionSwitch section={section} /><Counts data={data} /></>
          : <><SectionSwitch section={section} /><Signs data={data} /></>}
    </div>
  );
}

function SectionSwitch({ section }) {
  return (
    <Segmented label="Register section" value={section} onChange={v => setQuery({ section: v === "structures" ? null : v, sel: null, pg: null })}
      items={[{ id: "counts", label: "Counts" }, { id: "structures", label: "Structures" }, { id: "signs", label: "Sign groups" }]} />
  );
}

// --------------------------------------------------------------------------------------------------- structures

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
    { id: "all", label: "All", count: base.length },
    { id: "differ", label: "Differ", count: nDiff, title: "Chainage, type or size differs, or listed in one source only" },
    ...STATE_ORDER.filter(st => counts[st]).map(st => ({ id: st, label: STATE_SHORT[st], count: counts[st] })),
  ];
  const first = shown[0], last = shown[shown.length - 1];
  return (
    <>
      <div className="reg-bar">
        <SectionSwitch section={section} />
        <Segmented label="State" value={state} onChange={(v, o) => setQuery({ state: v === "all" ? (lens?.diff_only ? "all" : null) : v, pg: null, sel: null }, o)} items={items} />
        <label className="cor-check">
          <span className="visually-hidden">Class</span>
          <select className="form-control" value={cls} onChange={e => setQuery({ cls: e.target.value === "all" ? null : e.target.value, pg: null }, { replace: true })} aria-label="Class">
            <option value="all">Class: All</option>
            {classes.map(c => <option key={c} value={c}>{CLASS_WORDS[c] || c}</option>)}
          </select>
        </label>
      </div>
      <div className="reg-wrap">
        <table className="reg-table">
          <caption className="visually-hidden">{`${plural(base.length, "structure")}, sorted by design chainage. Showing ${rows.length}.`}</caption>
          <thead>
            <tr>
              <th scope="col"><span className="visually-hidden">Expand</span></th>
              <th scope="col" aria-sort={asc ? "ascending" : "descending"}>
                <button type="button" className="btn btn-link" style={{ color: "inherit", textDecoration: "none", fontWeight: 600 }} onClick={() => setQuery({ sort: asc ? "desc" : null }, { replace: true })}>Design km {asc ? "▲" : "▼"}</button>
              </th>
              <th scope="col">Existing</th><th scope="col">Type</th><th scope="col">Proposal</th>
              {SOURCE_COLS.map(d => <th scope="col" key={d}>{d}</th>)}
              <th scope="col">State</th><th scope="col">Obs.</th>
            </tr>
          </thead>
          <tbody>
            {shown.map(s => <Row key={s.id} s={s} data={data} ix={ix} rid={rid} open={s.id === q.sel} />)}
          </tbody>
        </table>
        {!rows.length ? <div className="cor-empty">No structure matches these filters.</div> : null}
      </div>
      <div className="reg-foot">
        <span>
          {first ? <>Rows {chainageRange(first.m ?? first.ex, last.m ?? last.ex)} of {rows.length}</> : null} &middot; &#10003; = same chainage as the design chainage
          {" "}&middot; <details className="reg-rules"><summary>Matching rules</summary>
            Structures of the same class are matched one to one within a window (50 m for bridges, grade separators and FOBs; 25 m or less
            for culverts). Neighbouring culverts closer than that remain separate structures. Existing chainage is converted to design
            chainage from drawing boxes that carry both; where no conversion is possible, the row shows existing chainage only.
          </details>
        </span>
        {pages > 1 ? (
          <nav className="reg-pager" aria-label="Pages">
            <button type="button" className="btn btn-link" disabled={pg <= 1} onClick={() => setQuery({ pg: pg - 1 })}>Previous</button>
            <span>Page {pg} of {pages}</span>
            <button type="button" className="btn btn-link" disabled={pg >= pages} onClick={() => setQuery({ pg: pg + 1 })}>Next</button>
          </nav>
        ) : null}
      </div>
    </>
  );
}

function Row({ s, data, ix, rid, open }) {
  const toggle = () => setQuery({ sel: open ? null : s.id });
  const obs = s.obs.map(id => ix.obs.get(id)).filter(Boolean);
  return (
    <>
      <tr className={`reg-row${open ? " is-open" : ""}`} onClick={toggle} data-structure={s.id}>
        <td className="reg-tw"><button type="button" aria-expanded={open} aria-label={`${open ? "Hide" : "Show"} sources of ${s.label} ${s.m != null ? chainage(s.m) : ""}`} onClick={e => { e.stopPropagation(); toggle(); }}>{open ? "▾" : "▸"}</button></td>
        <td><Ch m={s.m} strong={open} /></td>
        <td className="reg-cell--quiet"><Ch m={s.ex} existing /></td>
        <td title={CLASS_TITLE[s.cls]}>{s.label}</td>
        <td className="reg-cell--quiet">{s.prop}</td>
        {SOURCE_COLS.map(d => <td key={d}><SourceCell s={s} doc={d} refs={data.refs} /></td>)}
        <td><StateWords state={s.st} label={s.al} /></td>
        <td onClick={e => e.stopPropagation()}>{obs.map(o => <ObsLink key={o.id} rid={rid} o={o} glyph={false} />)}</td>
      </tr>
      {open ? (
        <tr className="reg-exp">
          <td />
          <td colSpan={10}><Expanded s={s} data={data} ix={ix} rid={rid} obs={obs} /></td>
        </tr>
      ) : null}
    </>
  );
}

function SourceCell({ s, doc, refs }) {
  const c = sourceCell(s, doc);
  if (c.kind === "not_expected") return <span className="reg-cell--quiet" title={`Not expected in ${doc}`}>&ndash;</span>;
  if (c.kind === "silent") return <span className="reg-cell--quiet" title={`Expected in ${doc}; not found`}>Not found</span>;
  const ref = refs[c.src.ref];
  if (c.kind === "differs") return <span className="reg-cell--diff"><span className="cor-ch cor-ch--diff">{chainage(c.src.m).replace("Km ", "")}</span> <ShortRef refObj={ref} /></span>;
  return <span className="reg-cell--same"><span aria-hidden="true">&#10003; </span><ShortRef refObj={ref} /></span>;
}

function Expanded({ s, data, ix, rid, obs }) {
  const rows = sourceRows(s);
  const views = [["line", "Line Diagram"], ["map", "Map"], ["3d", "3D view"], ["sheet", "Sheet"]].filter(([v]) => s.m != null && (v !== "map" || s.geo));
  return (
    <div className="reg-exp__box">
      <table className="reg-exp__src">
        <caption className="visually-hidden">{`Sources of ${s.label}`}</caption>
        <tbody>
          {rows.map(r => (
            <tr key={r.ref}>
              <td><RefLink refs={data.refs} id={r.ref} /></td>
              <td><Ch m={r.m} existing={r.facet === "existing"} className={r.differs ? "cor-ch--diff" : ""} /></td>
              <td className={r.differs ? "cor-src__note" : "reg-cell--quiet"}>{r.differs ? r.note : r.facet === "existing" ? "existing chainage" : "same"}</td>
              <td className="reg-exp__q">{data.refs[r.ref]?.quote ? `"${data.refs[r.ref].quote}"` : ""}</td>
            </tr>
          ))}
          {s.silent.map(d => <tr key={d}><td>{d}</td><td colSpan={3} className="reg-cell--quiet">Expected in this document; not found.</td></tr>)}
        </tbody>
      </table>
      <div className="reg-exp__side">
        {views.length ? (
          <>
            <div className="cor-kicker">Show on</div>
            <div className="cluster">{views.map(([v, l]) => <Link key={v} to={corridorHref(rid, { view: v, sel: s.id, ch: s.m })}>{l}</Link>)}</div>
          </>
        ) : <div className="cor-meta">Not placed: {s.unplaced}.</div>}
        <div className="cor-kicker" style={{ marginTop: 8 }}>Observations</div>
        <div>{obs.length ? obs.map(o => <ObsLink key={o.id} rid={rid} o={o} />) : <span className="cor-meta">None linked to this structure.</span>}</div>
      </div>
    </div>
  );
}

// --------------------------------------------------------------------------------------------------- counts

function countState(values) {
  const nums = [...new Set(values.filter(v => typeof v === "number"))].sort((a, b) => a - b);
  if (nums.length > 1) return { state: "CH_DIFFERS", label: `Count differs: ${nums.slice(0, -1).join(", ")} and ${nums[nums.length - 1]}` };
  return nums.length ? { state: "ALL_AGREE", label: "All sources agree" } : { state: "NOT_COMPARABLE", label: "Cannot compare" };
}

function Counts({ data }) {
  const printed = data.counts.printed || {};
  const found = data.counts.rows_found || {};
  const rows = [];
  Object.keys(printed).forEach(cls => {
    const ex = printed[cls].filter(x => /existing/i.test(x.source));
    const pr = printed[cls].filter(x => !/existing/i.test(x.source));
    if (pr.length) rows.push({ cls, stage: "Proposed", cells: pr, found: found[cls] });
    if (ex.length) rows.push({ cls, stage: "Existing", cells: ex, found: null });
  });
  const docs = new Set(rows.flatMap(r => r.cells.map(c => c.source.split(" ")[0])));
  return (
    <section aria-labelledby="reg-c-h">
      <h2 id="reg-c-h" className="cor-h2">Counts as each document states them</h2>
      <p className="cor-meta">{rows.length} classes of structure, existing and proposed, in {docs.size} documents. Each figure is the count printed in that document; each opens its page.</p>
      <div className="reg-wrap">
        <table className="reg-table reg-counts">
          <thead><tr><th scope="col">Class</th><th scope="col">Existing or proposed</th><th scope="col">Printed in the documents</th><th scope="col">Rows matched in the register (derived)</th><th scope="col">State</th></tr></thead>
          <tbody>
            {rows.map(r => {
              const st = countState(r.cells.map(c => c.n));
              return (
                <tr key={`${r.cls}${r.stage}`}>
                  <td title={CLASS_TITLE[r.cls]}>{CLASS_WORDS[r.cls] || r.cls}</td>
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
      <p className="cor-meta">PUP: pedestrian or cattle underpass. VUP: vehicular underpass. LVUP: light vehicular underpass. FOB: foot over bridge.</p>
    </section>
  );
}

// --------------------------------------------------------------------------------------------------- signs

function NRef({ c, refs }) {
  if (!c) return <span className="reg-cell--quiet">Not listed</span>;
  return <span><b className="tabular">{c.n}</b> {c.ref ? <ShortRef refObj={refs[c.ref]} /> : null}</span>;
}

function Signs({ data }) {
  const sg = data.signs;
  const stateOf = r => (r.state === "SAME" ? { state: "ALL_AGREE", label: "Same count" }
    : r.state === "DIFFERS" ? { state: "CH_DIFFERS", label: `Count differs: ${[r.schC?.n, r.boq?.n].sort((a, b) => a - b).join(" and ")}` }
      : { state: "ONE_SOURCE", label: "Listed in one source only" });
  return (
    <>
      <section aria-labelledby="reg-s-h">
        <h2 id="reg-s-h" className="cor-h2">Sign groups</h2>
        <p className="cor-meta">Counts by sign type in each document. Signs have no chainage in Schedule C or the BOQ.</p>
        <div className="reg-wrap">
          <table className="reg-table">
            <thead><tr><th scope="col">Sign group</th><th scope="col">Sch C</th><th scope="col">BOQ</th><th scope="col">State</th></tr></thead>
            <tbody>
              {sg.categories.map(r => {
                const st = r.schC && r.boq && r.schC.n !== r.boq.n ? { state: "CH_DIFFERS", label: `Count differs: ${[r.schC.n, r.boq.n].sort((a, b) => a - b).join(" and ")}` } : { state: "ALL_AGREE", label: "Same count" };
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
          <h2 id="reg-r-h" className="cor-h2">Rule checks</h2>
          <div className="reg-wrap">
            <table className="reg-table">
              <thead><tr><th scope="col">Rule</th><th scope="col">Given</th><th scope="col">What the rule implies</th><th scope="col">Rule check</th><th scope="col">Source</th></tr></thead>
              <tbody>
                {sg.rules.map(r => (
                  <tr key={r.rule}>
                    <td style={{ whiteSpace: "normal" }}>{r.rule}</td><td className="tabular">{r.given}</td><td style={{ whiteSpace: "normal" }}>{r.applicable}</td>
                    <td>{RULE_WORDS[r.state] || r.state}</td>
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
          <h2 id="reg-d-h" className="cor-h2">Detected on the road furniture drawing</h2>
          <p className="cor-meta">Counts detected from drawing text; accuracy not yet measured. Check on the sheet.</p>
          <div className="reg-wrap">
            <table className="reg-table">
              <thead><tr><th scope="col">Token on the drawing</th><th scope="col">Count</th></tr></thead>
              <tbody>{Object.entries(sg.detected).map(([k, n]) => <tr key={k}><td>{k}</td><td className="tabular">{n}</td></tr>)}</tbody>
            </table>
          </div>
        </section>
      ) : null}
    </>
  );
}

