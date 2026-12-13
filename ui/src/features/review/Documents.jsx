/**
 * @module   features/review/Documents
 * @layer    ui
 * @stability stable
 *
 * Review > Documents (COPY_DECK B6; mockup 06) and the document viewers (B6.1 page, B6.2 cells, slide and KMZ
 * points) at /reviews/<rid>/documents/<doc_id>[/p/<n>]?hl=<ref_id>. Question: "What was submitted, and what could
 * the checks read?"
 *
 * Table: document (short name, then file name), role in the submission, pages / sheets / points, revision (read from
 * the file name and marked so, DOC-T06), and how many observations cite it (opens the list filtered by document).
 * The Project Director records revised documents here once the review is back from the consultant (DOC-T11).
 *
 * Viewer: the page as paper on the source surround, every cited place on the page boxed (the `hl` ref solid, others
 * dashed, numbered), Previous / Next page, Go to page, zoom; the side list names the observations on this page and
 * says how many references have an exact position (DOC-V04/V05). Non-PDF documents list their cited places; each
 * opens in the shared cell / slide / point viewer. Pages come from app/pageImage (cached; ETag on the server) and the
 * neighbouring pages are prefetched.
 * Rows: DOC-T02..DOC-T11, DOC-V01..DOC-V07.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../app/api";
import { EmptyState, GradeMark, Link, ObsLink, Skeleton, SourceView, useToast } from "../../app/components";
import { t, useLang } from "../../app/i18n";
import { pageUrl, paneWidth, prefetchPage } from "../../app/pageImage";
import { navigate, setQuery } from "../../app/router";
import { filterQuery, refsByPage, revisionFromName } from "./model";

const ZOOMS = [1, 1.5, 2];
/** Role in the submission from the stored category ("Report - DPR main report" -> "DPR main report"). */
const roleOf = category => {
  const s = String(category || "").replace(/^[^-]+-\s*/, "") || String(category || "");
  return s.charAt(0).toUpperCase() + s.slice(1);
};

/**
 * Documents tab: the table, or the viewer of `route.params.item`.
 * @param {{review: object, route: object, me: object, reload: () => Promise<void>}} props
 */
export default function Documents({ review, route, reload }) {
  useLang();
  const index = useMemo(() => refsByPage(review.observations), [review.observations]);
  const doc = route.params.item ? review.documents.find(d => d.id === route.params.item) : null;
  if (route.params.item && !doc) {
    return <EmptyState title="Document not found" action={<Link to={`/reviews/${review.id}/documents`}>{t("DOC-V07")}</Link>}>This review has no document with that id.</EmptyState>;
  }
  return doc ? <Viewer review={review} doc={doc} route={route} index={index} /> : <DocumentTable review={review} reload={reload} />;
}

function DocumentTable({ review, reload }) {
  const [revising, setRevising] = useState(false);
  const canRevise = review.permissions.actions.includes("record_receipt") && review.position.status === "returned_to_consultant";
  const cited = id => `/reviews/${review.id}/observations?${new URLSearchParams(Object.entries(filterQuery({ grade: [], status: [], category: [], doc: [id], volume: "" })).filter(([, v]) => v != null))}`;
  return (
    <div className="rv-root rv-quiet">
      <div className="dc__bar">
        <span>{t("DOC-T02", { n: review.documents.length })}</span><span className="rv-sep">·</span><span>{t("DOC-T02r", { date: review.position.received })}</span>
        {canRevise ? <button type="button" className="btn" onClick={() => setRevising(true)}>{t("DOC-T11")}</button> : null}
      </div>
      {revising ? <ReviseForm review={review} reload={reload} onClose={() => setRevising(false)} /> : null}
      <div className="ol__frame">
        <table className="rv-table dc__table">
          <caption className="visually-hidden">{review.documents.length} documents in this submission, received {review.position.received}. Select a document to open it.</caption>
          <thead>
            <tr><th scope="col">{t("DOC-T03")}</th><th scope="col">{t("DOC-T04")}</th><th scope="col" className="num">{t("DOC-T05")}</th><th scope="col">{t("DOC-T06")}</th>
              <th scope="col" className="num" title={t("DOC-T08h", { n: review.counts.observations })}>{t("DOC-T08")}</th>
              <th scope="col" className="num" title={t("DOC-T09h")}>{t("DOC-T09")}</th></tr>
          </thead>
          <tbody>
            {review.documents.map(d => {
              const rev = revisionFromName(d.name);
              return (
                <tr key={d.id} onClick={e => { if (!e.target.closest("a")) navigate(`/reviews/${review.id}/documents/${d.id}`); }}>
                  <td><Link className="dc__name" to={`/reviews/${review.id}/documents/${d.id}`}>{d.label}</Link><span className="dc__file">{d.name}</span></td>
                  <td>{roleOf(d.category)}</td>
                  <td className="num">{d.pages}</td>
                  <td>{rev ? <>{rev} <span className="rv-meta">{t("DOC-T06f")}</span></> : <span className="rv-meta">-</span>}</td>
                  <td className="num">{d.observations ? <Link className="dc__cited" to={cited(d.id)}>{d.observations}</Link> : <span className="rv-meta">0</span>}</td>
                  <td className="num">{d.structures_read ? <Link to={`/reviews/${review.id}/register`}>{d.structures_read}</Link> : <span className="rv-meta">0</span>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** DOC-T11: the Project Director records the consultant's revised documents (the review returns to Level 1). */
function ReviseForm({ review, reload, onClose }) {
  const [rev, setRev] = useState("");
  const [err, setErr] = useState("");
  const toast = useToast();
  const save = async e => {
    e.preventDefault();
    try {
      await api.post(`/api/v2/reviews/${review.id}/compliance`, { revision: rev });
      onClose();
      await reload();
      toast(t("TST-14"));
    } catch (ex) { setErr(ex.message); }
  };
  return (
    <form className="rv-form" onSubmit={save} aria-labelledby="rev-h">
      <h3 id="rev-h">{t("DOC-T11")}</h3>
      <label className="form-label" htmlFor="rev-n">Revision as printed (for example R2)</label>
      <input id="rev-n" className="form-control" style={{ maxWidth: 240 }} value={rev} onChange={e => setRev(e.target.value)} />
      {err ? <p className="rv-err" role="alert">{err}</p> : null}
      <div className="rv-form__actions" style={{ marginTop: "var(--s-3)" }}>
        <button type="submit" className="btn btn-primary">{t("DOC-T11")}</button>
        <button type="button" className="btn btn-link" onClick={onClose}>{t("OBD-38")}</button>
      </div>
    </form>
  );
}

function Viewer({ review, doc, route, index }) {
  const pages = Number(doc.pages) || 0;
  const isPdf = doc.kind === "pdf";
  const hl = route.query.hl;
  const docRefs = useMemo(() => [...index.entries()].filter(([k]) => k.startsWith(`${doc.id}|`)).flatMap(([, v]) => v), [index, doc.id]);
  const hlRef = docRefs.find(x => x.ref.ref_id === hl)?.ref;
  const page = Math.min(Math.max(1, Number(route.params.page) || hlRef?.page || (isPdf ? 1 : 0)), pages || 1);
  const go = (n, replace = false) => navigate(`/reviews/${review.id}/documents/${doc.id}/p/${n}${hl ? `?hl=${hl}` : ""}`, { replace });
  const [zoom, setZoom] = useState(0);

  return (
    <div className="dv rv-root rv-quiet">
      <section className="dv__main" aria-labelledby="dv-h">
        <div className="dv__tools">
          <Link to={`/reviews/${review.id}/documents`}>‹ {t("DOC-V07")}</Link>
          <h2 id="dv-h">{isPdf ? t("DOC-V01", { doc: doc.label, n: page, total: pages }) : `${doc.label} - ${doc.name}`}</h2>
          {isPdf ? <PdfTools page={page} pages={pages} go={go} zoom={zoom} setZoom={setZoom} /> : null}
        </div>
        {isPdf ? <PdfPage review={review} doc={doc} page={page} hl={hl} zoom={zoom} refs={(index.get(`${doc.id}|${page}`) || []).map(x => x.ref)} />
          : <OtherDoc review={review} docRefs={docRefs} hl={hl} />}
      </section>
      <aside className="dv__side" aria-label="Cited places">
        {isPdf ? <PageSide review={review} items={index.get(`${doc.id}|${page}`) || []} /> : <DocSide review={review} items={docRefs} hl={hl} />}
      </aside>
    </div>
  );
}

function PdfTools({ page, pages, go, zoom, setZoom }) {
  const [val, setVal] = useState(String(page));
  useEffect(() => setVal(String(page)), [page]);
  return (
    <>
      <button type="button" className="btn" disabled={page <= 1} onClick={() => go(page - 1, true)}>{t("DOC-V03p")}</button>
      <button type="button" className="btn" disabled={page >= pages} onClick={() => go(page + 1, true)}>{t("DOC-V03n")}</button>
      <form onSubmit={e => { e.preventDefault(); const n = Number(val); if (n >= 1 && n <= pages) go(n); }} style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
        <label htmlFor="dv-go">{t("DOC-V02")}</label>
        <input id="dv-go" className="form-control" inputMode="numeric" value={val} onChange={e => setVal(e.target.value.replace(/\D/g, ""))} />
      </form>
      <span className="sp__zoom">
        <button type="button" aria-label={t("SRC-15")} disabled={!zoom} onClick={() => setZoom(z => z - 1)}>−</button>
        <button type="button" aria-label={t("SRC-16")} disabled={zoom === ZOOMS.length - 1} onClick={() => setZoom(z => z + 1)}>+</button>
      </span>
    </>
  );
}

function PdfPage({ review, doc, page, hl, refs, zoom }) {
  const [state, setState] = useState({ url: null, error: null });
  const box = useRef(null);
  useEffect(() => {
    let live = true;
    let own = null;
    setState({ url: null, error: null });
    pageUrl({ rid: review.id, docId: doc.id, page, width: paneWidth() }).then(
      u => { own = u; if (live) setState({ url: u, error: null }); else URL.revokeObjectURL(u); },
      e => live && setState({ url: null, error: e.message }),
    );
    [page - 1, page + 1].filter(n => n >= 1 && n <= Number(doc.pages)).forEach(n => prefetchPage({ rid: review.id, docId: doc.id, page: n, width: paneWidth() }));
    return () => { live = false; if (own) URL.revokeObjectURL(own); };
  }, [review.id, doc.id, doc.pages, page]);
  const boxed = refs.filter(r => r.bbox && r.page_size);
  const cur = boxed.find(r => r.ref_id === hl);
  const scroll = () => {
    const el = box.current;
    const img = el && el.querySelector("img");
    if (cur && img) el.scrollTop = (cur.bbox[1] / cur.page_size[1]) * img.clientHeight - el.clientHeight / 3;
  };
  const ratio = (boxed[0] || refs[0])?.page_size;
  const pct = (v, n) => `${(100 * v) / n}%`;
  return (
    <>
      <div className="dv__paper" ref={box} tabIndex={0} role="region" aria-label={`Page ${page} of ${doc.name}`}>
        {state.error ? <div className="alert alert-warning" role="status" style={{ margin: 12 }}>{t("ERR-06", { n: page, doc: doc.label, reason: state.error })}</div> : (
          <div className="sp__page" style={{ "--zoom": ZOOMS[zoom], aspectRatio: ratio ? `${ratio[0]} / ${ratio[1]}` : undefined }}>
            {state.url ? <img src={state.url} alt={`Page ${page} of ${doc.name}. Cited text is boxed.`} onLoad={scroll} /> : <Skeleton h={ratio ? "100%" : 900} />}
            {state.url ? boxed.map((r, i) => (
              <span key={r.ref_id} className={`sp__box${!hl || r.ref_id === hl ? "" : " sp__box--other"}`} aria-hidden="true"
                style={{ left: pct(r.bbox[0] - 3, r.page_size[0]), top: pct(r.bbox[1] - 3, r.page_size[1]), width: pct(r.bbox[2] - r.bbox[0] + 6, r.page_size[0]), height: pct(r.bbox[3] - r.bbox[1] + 6, r.page_size[1]) }}>
                {boxed.length > 1 ? <span className="sp__tag">{i + 1}</span> : null}
              </span>
            )) : null}
          </div>
        )}
      </div>
    </>
  );
}

function PageSide({ review, items }) {
  const byObs = [...new Map(items.map(x => [x.obs.id, x.obs])).values()];
  const exact = items.filter(x => x.ref.bbox).length;
  return (
    <>
      <h2>{t("DOC-V04", { n: byObs.length })}</h2>
      <ul>{byObs.map(o => <li key={o.id}><ObsLink rid={review.id} id={o.id} /><GradeMark grade={o.grade.display} /> <span title={o.title}>{o.title.split(": ")[0]}</span></li>)}</ul>
      {items.length ? <p className="rv-meta">{t("DOC-V05", { n: exact, m: items.length - exact })}</p> : null}
    </>
  );
}

const placeOf = ref => (ref.locator?.sheet ? `${ref.locator.sheet}${ref.locator.range ? ` ${ref.locator.range}` : ""}` : ref.locator?.slide ? `slide ${ref.locator.slide}` : ref.label);

function DocSide({ review, items, hl }) {
  return (
    <>
      <h2>{t("DOC-V06", { n: items.length })}</h2>
      <ul>
        {items.map(({ obs, ref }) => (
          <li key={ref.ref_id} aria-current={ref.ref_id === hl ? "true" : undefined}>
            <ObsLink rid={review.id} id={obs.id} />
            <button type="button" className="rv-link" onClick={() => setQuery({ hl: ref.ref_id }, { replace: true })}>{placeOf(ref)}</button>
          </li>
        ))}
      </ul>
    </>
  );
}

function OtherDoc({ docRefs, hl }) {
  const ref = (docRefs.find(x => x.ref.ref_id === hl) || docRefs[0])?.ref;
  if (!ref) return <div className="dv__paper"><EmptyState title="No cited place in this document">No observation cites this document, so there is nothing to show. The file stays with the submission.</EmptyState></div>;
  return (
    <div className="dv__paper sp__other">
      <h3 style={{ fontSize: "var(--fs-14)" }}>{ref.label}</h3>
      <SourceView key={ref.ref_id} ref_={ref} />
      {ref.quote ? <blockquote className="sp__quote" lang="en" style={{ margin: "12px 0 0" }}>"{ref.quote}"</blockquote> : null}
    </div>
  );
}
