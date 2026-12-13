/**
 * @module   app/components/SourceRef
 * @layer    ui
 * @stability stable
 *
 * R-SRC: every fact from a document shows "Document - page N" and opens that page with the quoted text boxed.
 *
 *   <SourceProvider>...</SourceProvider>      once, in the app shell; renders the shared source pane (B0.6)
 *   <SourceRef ref_={ref} refs={allRefs} />   one reference; click opens the pane at that ref (others browsable)
 *   <SourceRefs refs={refs} max={1} />        several sources: first (most authoritative, REF-08) + "+N" (opens list)
 *   <NotSourced />                            REF-10: "Not sourced - not shown as fact"
 *   const { openSource, close } = useSource(); openSource(refs, index)
 *   const { setInlinePane } = useSource(); setInlinePane(handler | null)
 *                                             a screen with its own source pane (Observation detail) receives the
 *                                             openings instead of the drawer while registered:
 *                                             handler(refs, index); the URL still carries ?src=<ref_id> (replaced)
 *
 * A ref is the server's SourceRef shape (server/sourceref.py): {ref_id, doc_id, doc_label, doc_title, kind
 * (pdf|xlsx|pptx|kmz|derived), page, printed_page, locator, bbox, page_size, quote, quote_verified, evidence_line,
 * value, label, aria}. The visible text is always `ref.label`, composed on the server, so print and screen agree.
 *
 * URL: opening the pane pushes `?src=<ref_id>` (Back closes it, NAVIGATION_IA 7.4); a deep link with `?src=` inside a
 * review opens the pane after GET /api/v2/reviews/<rid>/refs/<ref_id>.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { pageUrl } from "../pageImage";
import { t } from "../i18n";
import { navigate, setQuery, useRoute } from "../router";
import Icon from "./Icon";
import { Skeleton } from "./basic";

const Ctx = createContext({ openSource: () => {}, close: () => {}, current: null, setInlinePane: () => {} });
/**
 * The shared source pane controls: `{openSource(refs, index), close(), current, setInlinePane(handler)}`.
 * @returns {object}
 */
export const useSource = () => useContext(Ctx);

/**
 * Provides the one source pane of the application and renders it beside the page when a source is open.
 * @param {{children: any}} props
 * @returns {JSX.Element}
 */
export function SourceProvider({ children }) {
  const route = useRoute();
  const [open, setOpen] = useState(null); // {refs, index}
  const inline = useRef(null); // handler of a screen that shows sources in its own pane
  const rid = route.params.rid;
  const src = route.query.src;

  const openSource = useCallback((refs, index = 0) => {
    const list = (refs || []).filter(Boolean);
    if (!list.length) return;
    if (inline.current) inline.current(list, index);
    else setOpen({ refs: list, index });
    setQuery({ src: list[index].ref_id }, { replace: Boolean(inline.current) });
  }, []);
  const setInlinePane = useCallback(handler => {
    inline.current = handler;
    if (handler) setOpen(null);
  }, []);
  const close = useCallback(() => {
    setOpen(null);
    if (new URL(window.location.href).searchParams.get("src")) setQuery({ src: null });
  }, []);

  // Back removes ?src= -> close; a pasted link with ?src= -> load that ref and open.
  useEffect(() => {
    if (!src) { if (open) setOpen(null); return; }
    if (inline.current) return; // the screen's own pane reads ?src= itself
    if (open && open.refs.some(r => r.ref_id === src)) {
      const i = open.refs.findIndex(r => r.ref_id === src);
      if (i !== open.index) setOpen({ ...open, index: i });
      return;
    }
    if (rid) api.get(`/api/v2/reviews/${rid}/refs/${encodeURIComponent(src)}`).then(r => setOpen({ refs: [r], index: 0 })).catch(() => {});
  }, [src, rid]); // eslint-disable-line react-hooks/exhaustive-deps

  const value = useMemo(() => ({ openSource, close, current: open, setInlinePane }), [openSource, close, open, setInlinePane]);
  return (
    <Ctx.Provider value={value}>
      {children}
      {open ? <SourcePane refs={open.refs} index={open.index} rid={rid} onIndex={i => { setOpen({ ...open, index: i }); setQuery({ src: open.refs[i].ref_id }, { replace: true }); }} onClose={close} /> : null}
    </Ctx.Provider>
  );
}

/**
 * "Document - page N" button that opens the source pane at that ref (R-SRC); "Not sourced" when there is no ref.
 * @param {{ref_: object, refs?: object[], index?: number, short?: boolean, compact?: boolean}} props  `refs` the list the
 *   pane steps through (default: this ref alone); `short` truncates the label for tight places; `compact` writes
 *   "DPR p. 27" (Q-02, dense lists) while the accessible name keeps the full form
 * @returns {JSX.Element}
 */
export function SourceRef({ ref_, refs, index, short = false, compact = false }) {
  const { openSource } = useSource();
  if (!ref_) return <NotSourced />;
  const list = refs || [ref_];
  const i = index ?? Math.max(0, list.indexOf(ref_));
  const shown = compact ? ref_.label.replace(/ - page (\d+)/, " p. $1") : ref_.label; // the accessible name starts with the visible text (WCAG 2.5.3)
  return (
    <button type="button" className="source-ref" aria-label={ref_.aria ? `${shown}: ${ref_.aria}` : shown} title={ref_.doc_title ? `${ref_.doc_title}${ref_.printed_page && ref_.printed_page !== ref_.page ? ` - PDF page ${ref_.page}; printed page ${ref_.printed_page}` : ""}` : undefined}
      onClick={() => openSource(list, i)} data-ref={ref_.ref_id}>
      <Icon name="doc" size={12} />
      <span style={short ? { maxWidth: 220, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", display: "inline-block", verticalAlign: "bottom" } : undefined}>{shown}</span>
    </button>
  );
}

/** Several sources: the first, then "+N" that opens the pane on the whole list (REF-08). */
export function SourceRefs({ refs, max = 1, short = false, compact = false }) {
  const { openSource } = useSource();
  if (!refs || !refs.length) return <NotSourced />;
  const shown = refs.slice(0, max);
  const rest = refs.length - shown.length;
  return (
    <span className="cluster" style={{ display: "inline-flex", gap: 6 }}>
      {shown.map((r, i) => <SourceRef key={r.ref_id || i} ref_={r} refs={refs} index={i} short={short} compact={compact} />)}
      {rest > 0 ? (
        <button type="button" className="source-ref" aria-label={`+${rest} more sources`} onClick={() => openSource(refs, max)}>+{rest}</button>
      ) : null}
    </span>
  );
}

/** "Not sourced - not shown as fact" (REF-10). */
export const NotSourced = () => <span className="source-ref not-sourced">{t("REF-10")}</span>;

// ------------------------------------------------------------------------------------------------ the pane

function SourcePane({ refs, index, rid, onIndex, onClose }) {
  const ref = refs[index];
  const closeBtn = useRef(null);
  useEffect(() => {
    const onKey = e => {
      if (e.key === "Escape") onClose();
      if (e.key === "]" && index < refs.length - 1) onIndex(index + 1);
      if (e.key === "[" && index > 0) onIndex(index - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [index, refs.length, onClose, onIndex]);
  useEffect(() => { closeBtn.current?.focus(); }, []);
  const sub = [ref.doc_title, ref.kind === "pdf" && ref.page ? `PDF page ${ref.page}${ref.printed_page ? `, printed page ${ref.printed_page}` : ""}` : ""].filter(Boolean).join(" - ");
  return (
    <aside className="drawer source-pane" role="complementary" aria-label={`Source: ${ref.label}`}>
      <div className="drawer-header">
        <div>
          <h2 style={{ fontSize: "var(--fs-16)", marginBottom: 2 }}>{ref.label}</h2>
          <div className="small muted">{sub}</div>
        </div>
        <button ref={closeBtn} type="button" className="btn-close" aria-label={t("SRC-10")} onClick={onClose}><Icon name="close" /></button>
      </div>
      <div className="drawer-body">
        <SourceView key={ref.ref_id} ref_={ref} />
        <h3 style={{ marginTop: "var(--s-4)", fontSize: "var(--fs-14)" }}>{t("SRC-04")}</h3>
        <blockquote className="quote" lang="en">{ref.quote ? `"${ref.quote}"` : "-"}</blockquote>
        {ref.evidence_line ? <p className="small ink-2">{ref.evidence_line}</p> : null}
        <div className="cluster" style={{ justifyContent: "space-between" }}>
          <span className="cluster">
            {index > 0 ? <button type="button" className="btn btn-link" onClick={() => onIndex(index - 1)}>{t("SRC-07")}</button> : null}
            {index < refs.length - 1 ? <button type="button" className="btn btn-link" onClick={() => onIndex(index + 1)}>{t("SRC-08", { i: index + 2, n: refs.length })}</button> : null}
          </span>
          {rid && ref.doc_id ? (
            <button type="button" className="btn btn-link" onClick={() => navigate(`/reviews/${rid}/documents/${ref.doc_id}${ref.page ? `/p/${ref.page}` : ""}?hl=${ref.ref_id}`)}>{t("SRC-09")}</button>
          ) : null}
        </div>
      </div>
    </aside>
  );
}

/** Body of the pane by document kind: page image with the quote boxed, cells, slide text, placemarks or inputs. */
export function SourceView({ ref_: ref, width = 900 }) {
  const [state, setState] = useState({ loading: true });
  const rid = useRoute().params.rid;
  useEffect(() => {
    let url = null;
    let live = true;
    const done = s => live && setState(s);
    if (ref.kind === "pdf" && ref.page && rid && ref.doc_id) {
      pageUrl({ rid, docId: ref.doc_id, page: ref.page, width, hl: [ref.ref_id] })
        .then(u => { url = u; done({ img: u }); })
        .catch(e => done({ error: e.message }));
    } else if (["xlsx", "pptx", "kmz"].includes(ref.kind)) {
      const loc = ref.locator || {};
      api.post("/api/page/view", { docid: ref.doc_id, ...loc })
        .then(v => done({ view: v }))
        .catch(e => done({ error: e.message }));
    } else done({});
    return () => { live = false; if (url) URL.revokeObjectURL(url); };
  }, [ref.ref_id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (state.loading) {
    return (
      <div className="source-page" aria-busy="true">
        <p className="small muted" style={{ padding: "var(--s-3)" }}>{t("LOD-03", { n: ref.page || "", doc: ref.doc_label })}</p>
        <Skeleton h={420} />
      </div>
    );
  }
  if (state.error) return <div className="alert alert-warning" role="status">{state.error} The quoted text is below.</div>;
  if (state.img) return <div className="source-page"><img src={state.img} alt={`Page ${ref.page} of ${ref.doc_title}. The quoted text is boxed.`} /></div>;
  const v = state.view;
  if (v && v.kind === "xlsx") {
    return (
      <div className="cell-scroll" style={{ overflow: "auto" }}>
        <p className="small muted">Sheet {v.sheet}{v.hidden ? " (hidden sheet)" : ""}. {t("SRC-12")}: the cited cells are outlined; hover a cell for its formula.</p>
        <table className="cell-grid">
          <thead><tr><th scope="col"><span className="visually-hidden">Row</span></th>{v.columns.map(c => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>
            {v.rows.map(row => (
              <tr key={row.r}>
                <th>{row.r}</th>
                {row.cells.map(c => (
                  <td key={c.ref} className={c.in_range ? "hit" : undefined} title={c.formula ? `${c.ref}: ${c.formula}` : c.ref}>
                    {c.value == null ? "" : typeof c.value === "number" ? c.value.toLocaleString("en-IN", { maximumFractionDigits: 4 }) : String(c.value)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }
  if (v && v.kind === "pptx") {
    return (
      <div className="source-page" style={{ padding: "var(--s-3)", background: "var(--surface)" }}>
        <p className="small muted">Slide {v.slide} of {v.slides}. Slide text as stored in the file; the quoted text is marked.</p>
        {v.blocks.map((b, i) => (
          b.rows
            ? <table key={i} className="cell-grid" style={{ marginBottom: 8 }}><tbody>{b.rows.map((r, j) => <tr key={j}>{r.map((c, k) => <td key={k}><Marked text={c} quote={ref.quote} /></td>)}</tr>)}</tbody></table>
            : <p key={i} style={{ whiteSpace: "pre-wrap", fontSize: "var(--fs-14)" }}><Marked text={b.text} quote={ref.quote} /></p>
        ))}
      </div>
    );
  }
  if (v && v.kind === "kmz") {
    return (
      <ul className="small">
        {v.placemarks.map(p => <li key={p.name}>Point {p.name}: {p.lat.toFixed(6)}, {p.lon.toFixed(6)}{p.distance_m ? ` (${p.distance_m} m away)` : ""}</li>)}
      </ul>
    );
  }
  if (ref.kind === "derived") return <p className="small ink-2">Derived value. Inputs: {ref.derived_from}.</p>;
  return null;
}

/** Highlight the quoted text (or each " | " cell of a table quote) inside slide text. */
function Marked({ text, quote }) {
  const s = String(text || "");
  const parts = String(quote || "").split(" | ").map(x => x.trim()).filter(x => x.length > 2);
  const hit = parts.find(p => s.includes(p));
  if (!hit) return s;
  const i = s.indexOf(hit);
  return <>{s.slice(0, i)}<mark className="hl">{hit}</mark>{s.slice(i + hit.length)}</>;
}
