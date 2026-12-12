/**
 * @module   features/drawings/Thumb
 * @layer    ui
 * @stability stable
 *
 * One sheet-strip thumbnail. The image is requested only when the button scrolls into view, so a 400-page DPR does
 * not render 400 thumbnails up front. Shows the number of observations pinned to the page.
 * Props: {docid, page, count, current, onSelect}.
 */
import { useEffect, useRef, useState } from "react";
import { pageImage } from "./pageImage";

export default function Thumb({ docid, page, count, current, onSelect }) {
  const ref = useRef(null);
  const [src, setSrc] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    let live = true;
    const load = () => pageImage(docid, page, 180).then(u => live && setSrc(u), () => live && setFailed(true));
    if (!("IntersectionObserver" in window)) { load(); return () => { live = false; }; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { io.disconnect(); load(); } }, { rootMargin: "120px" });
    io.observe(el);
    return () => { live = false; io.disconnect(); };
  }, [docid, page]);
  return (
    <button ref={ref} type="button" className="dv-thumb" aria-current={current} onClick={onSelect}
      aria-label={`Page ${page}${count ? `, ${count} observation${count > 1 ? "s" : ""}` : ""}`}>
      {src ? <img src={src} alt="" /> : <div className="ph" aria-hidden="true">{failed ? "n/a" : ""}</div>}
      <span>p. {page}</span>
      {count > 0 && <span className="cnt" aria-hidden="true">{count}</span>}
    </button>
  );
}
