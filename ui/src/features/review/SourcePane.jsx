/**
 * @module   features/review/SourcePane
 * @layer    ui
 * @stability stable
 *
 * The source pane of the Observation detail (COPY_DECK B0.6; mockup 05 right column, 13 source crop). The page
 * reads as paper on a darker surround; the quoted text of every source of the observation that lies on the shown
 * page is boxed and numbered in source order (current box solid, others dashed); the pane scrolls to the current
 * box. Spreadsheet, slide and KMZ sources use the shared viewer (app/components SourceView).
 *
 *   <SourcePane review refs index onIndex onClose onShown />   right-hand pane (desktop)
 *   <SourceCrop review ref_ onShown />                         a crop of the page around the quote (mobile, 13; not mounted on desktop)
 *
 * Data in: SourceRefs of one observation; page images from app/pageImage (cached per doc/page, ETag on the server).
 * Side effects: `onShown(ref)` once the page or view of a ref is on screen (the OBD-24 "source opened" gate);
 * clipboard write for "Copy with reference" (SRC-04). Keys: [ previous source, ] next source, Esc closes.
 * Rows: SRC-01..SRC-16, ERR-06.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { Icon, Link, Skeleton, SourceView, useToast } from "../../app/components";
import { t } from "../../app/i18n";
import { pageUrl, paneWidth } from "../../app/pageImage";
import { useNarrow } from "../../app/useMedia";
import { DUR, EASE, reducedMotion } from "../../app/motion";

const ZOOMS = [1, 1.5, 2, 3];

/** Load the plain page image of a PDF ref (no boxes drawn on the server; boxes are overlaid here) at the shared source-image width. */
function usePage(review, ref, width = paneWidth()) {
  const [state, setState] = useState({ url: null, error: null });
  const pdf = ref && ref.kind === "pdf" && ref.page && ref.doc_id;
  useEffect(() => {
    if (!pdf) return undefined;
    let live = true;
    let own = null;
    setState({ url: null, error: null });
    pageUrl({ rid: review.id, docId: ref.doc_id, page: ref.page, width }).then(
      url => { own = url; if (live) setState({ url, error: null }); else URL.revokeObjectURL(url); },
      e => live && setState({ url: null, error: e.message }),
    );
    return () => { live = false; if (own) URL.revokeObjectURL(own); };
  }, [review.id, pdf ? `${ref.doc_id}|${ref.page}` : "", width]); // eslint-disable-line react-hooks/exhaustive-deps
  return pdf ? state : { url: null, error: null };
}

const pct = (v, total) => `${(100 * v) / total}%`;

/**
 * Source pane beside the observation detail.
 * @param {{review: object, refs: object[], index: number, onIndex: (i:number)=>void, onClose: ()=>void, onShown: (ref:object)=>void}} props
 */
export function SourcePane({ review, refs, index, onIndex, onClose, onShown }) {
  const ref = refs[index];
  const toast = useToast();
  const [zoom, setZoom] = useState(0);
  const paper = useRef(null);
  const { url, error } = usePage(review, ref);
  const same = useMemo(() => refs.map((r, i) => ({ r, n: i + 1 }))
    .filter(({ r }) => r.kind === "pdf" && r.doc_id === ref.doc_id && r.page === ref.page && r.bbox && r.page_size), [refs, ref]);

  useEffect(() => {
    const onKey = e => {
      if (e.target.closest && e.target.closest("input, textarea, select")) return;
      if (e.key === "]" && index < refs.length - 1) onIndex(index + 1);
      if (e.key === "[" && index > 0) onIndex(index - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [index, refs.length, onIndex]);

  useEffect(() => { if (ref && ref.kind !== "pdf") onShown(ref); }, [ref]); // eslint-disable-line react-hooks/exhaustive-deps

  /** Scroll the paper so the current box sits near the top third (spatial continuity, no jump when reduced). */
  const toBox = () => {
    onShown(ref);
    const el = paper.current;
    if (!el || !ref.bbox || !ref.page_size) return;
    const img = el.querySelector("img");
    if (!img) return;
    const y = (ref.bbox[1] / ref.page_size[1]) * img.clientHeight - el.clientHeight / 3;
    const x = (ref.bbox[0] / ref.page_size[0]) * img.clientWidth - 24;
    el.scrollTo({ top: Math.max(0, y), left: Math.max(0, zoom ? x : 0), behavior: reducedMotion() ? "auto" : "smooth" });
  };
  useEffect(() => { if (url) toBox(); }, [url, index, zoom]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!ref) return null;
  const copy = () => {
    const text = `"${ref.quote || ref.value || ""}" (${ref.label}${ref.doc_title ? `, ${ref.doc_title}` : ""})`;
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => toast(t("TST-13")), () => {});
  };
  const sub = [ref.doc_title, ref.kind === "pdf" && ref.page ? `PDF page ${ref.page}${ref.printed_page && ref.printed_page !== ref.page ? `, printed page ${ref.printed_page}` : ""}` : ""].filter(Boolean).join(" · ");
  const ratio = ref.page_size ? `${ref.page_size[0]} / ${ref.page_size[1]}` : "1 / 1.414";
  const full = ref.doc_id ? `/reviews/${review.id}/documents/${ref.doc_id}${ref.page ? `/p/${ref.page}` : ""}?hl=${ref.ref_id}` : null;

  return (
    <aside className="sp" aria-label={`Source: ${ref.label}`}>
      <div className="sp__h">
        <h2 className="sp__doc">{ref.label}</h2>
        <span className="sp__sub" title={sub}>{sub}</span>
        <button type="button" className="btn-close" aria-label={t("SRC-10")} onClick={onClose}><Icon name="close" /></button>
      </div>
      <div className="sp__tools">
        <span className="sp__nav">
          <button type="button" className="sp__arrow" disabled={index === 0} onClick={() => onIndex(index - 1)} aria-label={t("SRC-07")}>‹</button>
          <span aria-live="polite">{t("SRC-01s", { i: index + 1, n: refs.length })}</span>
          <button type="button" className="sp__arrow" disabled={index >= refs.length - 1} onClick={() => onIndex(index + 1)} aria-label={t("SRC-08", { i: index + 2, n: refs.length })}>›</button>
        </span>
        {ref.kind === "pdf" ? (
          <span className="sp__zoom">
            <button type="button" aria-label={t("SRC-15")} disabled={zoom === 0} onClick={() => setZoom(z => Math.max(0, z - 1))}>−</button>
            <button type="button" aria-label={t("SRC-16")} disabled={zoom === ZOOMS.length - 1} onClick={() => setZoom(z => Math.min(ZOOMS.length - 1, z + 1))}>+</button>
          </span>
        ) : <span className="sp__zoom" />}
        {full ? <Link to={full}>{t("SRC-09s")}</Link> : null}
      </div>
      {ref.kind === "pdf" ? (
        <div className="sp__paper" ref={paper} tabIndex={0} role="region" aria-label={`Page ${ref.page} of ${ref.doc_title}`}>
          {error ? (
            <div className="alert alert-warning" role="status" style={{ margin: 12 }}>{t("ERR-06", { n: ref.page, doc: ref.doc_label, reason: error })}</div>
          ) : (
            <div className="sp__page" style={{ "--zoom": ZOOMS[zoom], aspectRatio: ratio }}>
              {url ? <img src={url} alt={`Page ${ref.page} of ${ref.doc_title}. The quoted text is boxed.`} onLoad={toBox} /> : <Skeleton h="100%" />}
              {url ? same.map(({ r, n }) => (
                <span key={r.ref_id} className={`sp__box${r.ref_id === ref.ref_id ? "" : " sp__box--other"}`} aria-hidden="true"
                  style={{ left: pct(r.bbox[0] - 3, r.page_size[0]), top: pct(r.bbox[1] - 3, r.page_size[1]), width: pct(r.bbox[2] - r.bbox[0] + 6, r.page_size[0]), height: pct(r.bbox[3] - r.bbox[1] + 6, r.page_size[1]), animationDuration: `${DUR.base}ms`, animationTimingFunction: EASE }}>
                  {same.length > 1 ? <span className="sp__tag">{n}</span> : null}
                </span>
              )) : null}
            </div>
          )}
        </div>
      ) : (
        <div className="sp__paper sp__other"><SourceView key={ref.ref_id} ref_={ref} /></div>
      )}
      {ref.quote ? <blockquote className="sp__quote" lang="en">"{ref.quote}"</blockquote> : null}
      <div className="sp__foot">
        <span className={ref.quote_verified === false ? "sp__warn" : "sp__ok"}>{ref.quote_verified === false ? t("SRC-06n") : t("SRC-06v")}</span>
        <button type="button" className="rv-link" onClick={copy}>{t("SRC-14")}</button>
      </div>
    </aside>
  );
}

/**
 * Crop of the page around the quote (mobile detail, mockup 13): a fixed-height window on the page image.
 * @param {{review: object, ref_: object, onShown?: (ref: object) => void}} props  `onShown` when the crop is on screen
 */
export function SourceCrop({ review, ref_: ref, onShown }) {
  const narrow = useNarrow();
  const pdf = narrow && ref && ref.kind === "pdf" && ref.bbox && ref.page_size;
  const { url } = usePage(review, pdf ? ref : null);
  if (!pdf) return null;
  const frac = ref.bbox[1] / ref.page_size[1];
  return (
    <div className="sp__crop">
      <div className="sp__crop-h"><span>{ref.label}</span><Link to={`/reviews/${review.id}/documents/${ref.doc_id}/p/${ref.page}?hl=${ref.ref_id}`}>{t("SRC-09s")}</Link></div>
      <div className="sp__crop-win">
        {url ? <img src={url} alt={`Part of page ${ref.page} of ${ref.doc_title} around the quoted text.`} style={{ transform: `translateY(calc(-${(frac * 100).toFixed(2)}% + 50px))` }}
          onLoad={e => { if (onShown && e.currentTarget.offsetParent) onShown(ref); }} /> : <Skeleton h={160} />}
      </div>
      <p className="sp__foot" style={{ padding: "8px 0 0" }}><span className={ref.quote_verified === false ? "sp__warn" : "sp__ok"}>{ref.quote_verified === false ? t("SRC-06n") : t("SRC-06v")}</span></p>
    </div>
  );
}
