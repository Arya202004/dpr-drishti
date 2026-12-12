/**
 * @module   features/charts/useChartReveal
 * @layer    ui
 * @stability stable
 *
 * Decides when a chart plays its entrance animation: the first time it scrolls into view. Under reduced motion
 * the chart is drawn in its final state straight away.
 */
import { useInView, usePrefersReducedMotion } from "../../app/motion";

/**
 * @returns {{ref: import("react").RefObject, className: string}} Spread `ref` on the <svg> and append
 *   `className` ("on" once visible, "static" under reduced motion).
 */
export function useChartReveal() {
  const reduced = usePrefersReducedMotion();
  const [ref, seen] = useInView("0px 0px -5% 0px");
  return { ref, className: `chart-svg ${reduced ? "static on" : seen ? "on" : ""}` };
}
