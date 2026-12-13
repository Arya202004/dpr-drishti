/**
 * @module   features/review/useWindowed
 * @layer    ui
 * @stability stable
 *
 * Row windowing for long lists (BUILD_PLAN_V2: "Lists > 100 rows virtualised"). Rows have a fixed height, so the
 * visible slice is computed from the scroll position alone (no measuring, no layout thrash); spacers above and below
 * keep the scrollbar and the total height exact. Lists of up to `threshold` rows render in full.
 *
 *   const w = useWindowed({count, rowHeight: 37, scroller: () => el | window, anchor: () => tableEl, threshold: 100})
 *   -> {start, end, before, after}   render rows [start, end), spacer heights before / after (px)
 *
 * `scroller` returns the scrolling element (or `window`); `anchor` returns the element whose top is where row 0
 * starts (defaults to the scroller itself).
 */
import { useEffect, useState } from "react";

const OVERSCAN = 12;

/**
 * Visible row range of a fixed-height list.
 * @param {{count: number, rowHeight: number, scroller: () => (Element|Window|null), anchor?: () => (Element|null), threshold?: number}} opts
 * @returns {{start: number, end: number, before: number, after: number}}
 */
export function useWindowed({ count, rowHeight, scroller, anchor, threshold = 100 }) {
  const all = { start: 0, end: count, before: 0, after: 0 };
  const active = count > threshold;
  const [range, setRange] = useState(() => {
    const end = Math.min(count, 2 * OVERSCAN + 30);
    return { start: 0, end, before: 0, after: (count - end) * rowHeight };
  });
  useEffect(() => {
    if (!active) return undefined;
    const sc = scroller();
    if (!sc) return undefined;
    const isWin = sc === window;
    const compute = () => {
      const view = isWin ? window.innerHeight : sc.clientHeight;
      const top = (anchor ? anchor() : null) || (isWin ? null : sc);
      const offset = isWin ? -(top ? top.getBoundingClientRect().top : 0) : sc.scrollTop - (top && top !== sc ? top.offsetTop : 0);
      const first = Math.max(0, Math.floor(offset / rowHeight) - OVERSCAN);
      const last = Math.min(count, Math.ceil((offset + view) / rowHeight) + OVERSCAN);
      setRange(r => (r.start === first && r.end === last ? r : { start: first, end: last, before: first * rowHeight, after: (count - last) * rowHeight }));
    };
    compute();
    sc.addEventListener("scroll", compute, { passive: true });
    window.addEventListener("resize", compute);
    return () => { sc.removeEventListener("scroll", compute); window.removeEventListener("resize", compute); };
  }, [active, count, rowHeight, scroller, anchor]);
  return active ? range : all;
}
