/**
 * @module   features/corridor/StructureCard
 * @layer    ui
 * @stability stable
 *
 * The structure card (COPY_DECK B0.7, VIZ_SPEC 10): identical on hover in the Line Diagram, in the side panel, in the
 * map popup and the 3D view, and in the Register's expanded row. Answers "What is this structure, and do the documents
 * agree about it?" Every chainage is followed by its SourceRef (R-SRC); a document that is expected and silent says
 * "not found", one that does not list this class says "not expected" (GLO-78).
 *
 * Props:
 *   s        structure row of the corridor payload
 *   data     corridor payload (refs, structures)        ix  index() of the payload (byId, obs)
 *   rid      review id                                    compact  hover variant (at most six lines, no links)
 *   kicker   small heading ("Selected structure")        showOn   list of views to link (ENT-08)
 *   onShow(view, s)   link handler for "Show on"         onSelect(s)  select a nearby structure (ENT-07)
 *   mapNote  show the position note (ENT-09)            children  extra content (3D close-up)
 */
import { chainage, metres } from "../../app/format";
import { Ch, ObsLink, RefLink, StateWords } from "./parts";

const BASIS_DOC = { schB: "Sch B", boq: "BOQ", pnp: "PnP", dpr: "DPR" };
const VIEW_WORDS = { line: "Line Diagram", map: "Map", "3d": "3D view", sheet: "Sheet" };

/** Rows of the sources list: one per document, with the chainage it gives and how it compares. */
export function sourceRows(s) {
  const base = BASIS_DOC[s.basis] || "the design chainage";
  return s.src.map(x => {
    const delta = s.m != null && x.m != null && x.facet === "proposed" ? x.m - s.m : null;
    const differs = delta != null && Math.abs(delta) > 2;
    return { ...x, differs, note: differs ? `${metres(Math.abs(delta))} from ${base}` : x.facet === "existing" ? "existing chainage" : "" };
  });
}

export default function StructureCard({ s, data, ix, rid, compact = false, kicker, showOn = [], onShow, onSelect, mapNote = false, children }) {
  if (!s) return null;
  const rows = sourceRows(s);
  const obs = s.obs.map(id => ix.obs.get(id)).filter(Boolean);
  const near = s.near.map(id => id && ix.byId.get(id)).filter(Boolean);
  const meta = [s.prop, s.flags.includes("SPAN_DIFFERS") ? "size differs between documents" : null].filter(Boolean);
  const err = s.geo && s.geo[2];
  return (
    <div className={`cor-card${compact ? " cor-card--compact" : ""}`} data-structure={s.id}>
      {kicker ? <div className="cor-kicker">{kicker}</div> : null}
      <h3 className="cor-card__title">
        {s.label} {s.m != null ? <><span className="cor-km">Km</span> <Ch m={s.m} strong /></> : s.ex != null ? <Ch m={s.ex} existing strong /> : null}
      </h3>
      <div className="cor-card__state"><StateWords state={s.st} label={s.al} /></div>
      {meta.length ? <div className="cor-card__meta">{meta.join(" · ")}</div> : null}
      {s.unplaced ? <div className="cor-card__meta">Not placed: {s.unplaced}.</div> : null}
      <table className="cor-src">
        <caption className="visually-hidden">Chainage given by each document</caption>
        <tbody>
          {(compact ? rows.slice(0, 4) : rows).map(r => (
            <tr key={r.ref}>
              <th scope="row">{r.doc}</th>
              <td><Ch m={r.m} existing={r.facet === "existing"} className={r.differs ? "cor-ch--diff" : ""} /></td>
              <td className="cor-src__note">{r.note}</td>
              {compact ? null : <td className="cor-src__ref"><RefLink refs={data.refs} id={r.ref} short /></td>}
            </tr>
          ))}
          {s.silent.map(d => (
            <tr key={`silent-${d}`}><th scope="row">{d}</th><td colSpan={compact ? 2 : 3} className="cor-src__note">not found</td></tr>
          ))}
        </tbody>
      </table>
      {compact ? (
        obs.length ? <div className="cor-card__meta">Observations on this structure: {obs.map(o => o.id).join(", ")}</div> : null
      ) : (
        <>
          {children}
          <div className="cor-card__line">
            <span className="cor-card__lbl">Observations on this structure: {obs.length}</span>
            {obs.map(o => <ObsLink key={o.id} rid={rid} o={o} />)}
          </div>
          {near.length ? (
            <div className="cor-card__line">
              <span className="cor-card__lbl">Nearby:</span>
              {near.map(n => (
                <button key={n.id} type="button" className="btn btn-link" onClick={() => onSelect && onSelect(n)}>
                  {n.label} {chainage(n.m)} ({metres(Math.abs(n.m - s.m))})
                </button>
              ))}
            </div>
          ) : null}
          {mapNote && err > 15 ? <div className="cor-card__meta">Position derived from chainage, accurate to about {metres(Math.round(err))}.</div> : null}
          {showOn.length ? (
            <div className="cor-card__line">
              <span className="cor-card__lbl">Show on:</span>
              {showOn.map(v => <button key={v} type="button" className="btn btn-link" onClick={() => onShow && onShow(v, s)}>{VIEW_WORDS[v]}</button>)}
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
