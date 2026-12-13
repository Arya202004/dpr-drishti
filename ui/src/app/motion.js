/**
 * @module   app/motion
 * @layer    ui
 * @stability stable
 *
 * Motion primitives. Purposeful only (OWNER_DECISIONS_V2 animation rule): state change, spatial continuity between
 * linked views, feedback. 120-240 ms with the standard easing from tokens.css; no counting animations, no decorative loops;
 * everything is skipped when the user prefers reduced motion.
 *
 *   DUR.fast/base/slow, EASE           - the token values for Web Animations calls
 *   reducedMotion()                    - true when motion must be skipped
 *   useReducedMotion()                 - React hook of the same
 *   flyTo(fromEl, toEl)                - shared-selection continuity: a ghost of the selected row flies to its
 *                                        counterpart in the next view (Register row -> Corridor glyph, list -> detail)
 *   tween(from, to, step)              - eased value for drawn views (strip scroll, 3D camera move)
 *   reorder(container, mutate)         - FLIP list reorder (sorting a table): rows slide to their new place
 *   pulse(el)                          - one short highlight on an element that just changed (saved decision)
 *
 * CSS keyframes used by components: fade-in, rise-in (toast, modal), slide-in (drawer / source pane), shimmer
 * (skeleton) - see styles/components.css. The ".view-enter" class fades a newly shown view in.
 */
import { useSyncExternalStore } from "react";

/** Motion durations in ms (OWNER_DECISIONS animation rule: 120-240 ms). */
export const DUR = { fast: 120, base: 180, slow: 240 };
/** The one easing curve (standard easing). */
export const EASE = "cubic-bezier(.2, 0, .38, .9)";

const mq = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
/** True when the user asked for reduced motion (read at call time). */
export const reducedMotion = () => Boolean(mq && mq.matches);
/** The reduced-motion preference as React state (re-renders when it changes). */
export const useReducedMotion = () =>
  useSyncExternalStore(cb => (mq ? (mq.addEventListener("change", cb), () => mq.removeEventListener("change", cb)) : () => {}), reducedMotion, () => false);

/** Animate a ghost from `fromEl` to `toEl` (both visible) - spatial continuity for a shared selection. */
export function flyTo(fromEl, toEl, { duration = DUR.slow } = {}) {
  if (!fromEl || !toEl || reducedMotion() || !fromEl.animate) return Promise.resolve();
  const a = fromEl.getBoundingClientRect();
  const b = toEl.getBoundingClientRect();
  const ghost = document.createElement("div");
  Object.assign(ghost.style, {
    position: "fixed", left: `${a.left}px`, top: `${a.top}px`, width: `${a.width}px`, height: `${a.height}px`,
    border: "2px solid var(--accent)", background: "var(--accent-tint)", borderRadius: "var(--radius)",
    pointerEvents: "none", zIndex: 80, opacity: ".9",
  });
  document.body.appendChild(ghost);
  const anim = ghost.animate(
    [
      { transform: "translate(0,0) scale(1,1)" },
      { transform: `translate(${b.left - a.left}px, ${b.top - a.top}px) scale(${b.width / a.width || 1}, ${b.height / a.height || 1})`, opacity: 0.2 },
    ],
    { duration, easing: EASE, fill: "forwards" },
  );
  return anim.finished.then(() => ghost.remove(), () => ghost.remove());
}

/** FLIP reorder: call `mutate()` (which re-renders or re-orders children), then children glide to their new place. */
export function reorder(container, mutate) {
  if (!container || reducedMotion()) return mutate();
  const kids = Array.from(container.children);
  const first = new Map(kids.map(k => [k.dataset.key || k, k.getBoundingClientRect().top]));
  const out = mutate();
  requestAnimationFrame(() => {
    Array.from(container.children).forEach(k => {
      const was = first.get(k.dataset.key || k);
      if (was == null || !k.animate) return;
      const dy = was - k.getBoundingClientRect().top;
      if (dy) k.animate([{ transform: `translateY(${dy}px)` }, { transform: "none" }], { duration: DUR.base, easing: EASE });
    });
  });
  return out;
}

/**
 * Move a value from `from` to `to` with the standard easing (spatial continuity in drawn views: a strip scrolling to
 * a selection, a 3D camera moving along the road). `step(v)` runs once per frame and once with `to` at the end; under
 * reduced motion only the final step runs. Returns a function that stops the motion where it is.
 */
export function tween(from, to, step, { duration = DUR.slow } = {}) {
  if (reducedMotion() || from === to || typeof requestAnimationFrame === "undefined") { step(to); return () => {}; }
  const t0 = performance.now();
  let raf = 0;
  const ease = t => 1 - (1 - t) ** 3;
  const frame = now => {
    const t = Math.min(1, (now - t0) / duration);
    step(from + (to - from) * ease(t));
    if (t < 1) raf = requestAnimationFrame(frame);
  };
  raf = requestAnimationFrame(frame);
  return () => cancelAnimationFrame(raf);
}

/** One short background pulse on an element that just changed (feedback, not decoration). */
export function pulse(el) {
  if (!el || reducedMotion() || !el.animate) return;
  el.animate([{ backgroundColor: "var(--accent-tint)" }, { backgroundColor: "transparent" }], { duration: DUR.slow, easing: EASE });
}
