/**
 * @module   app/keymap
 * @layer    ui
 * @stability stable
 *
 * The keyboard map (NAVIGATION_IA 10) as data plus the pure chord resolver. No DOM and no i18n here, so the logic is
 * unit-tested in node (ui/tests/keymap.test.mjs); app/useKeys.js binds it to the window.
 *
 * Single-character keys can be turned off (GIGW / WCAG 2.1.4); chords that need Ctrl or Alt stay on. Every shortcut
 * has a COPY_DECK-style id (`KEY-<n>`) whose label and scope live in app/strings words (features/info/strings.js).
 *
 *   SHORTCUTS                         [{id, scope, keys: ["g","r"], single, action}]
 *   resolveKey(state, ev, opts)       -> {action, state}   advance the "g then ..." chord
 *   shortcutsFor(scope)               global plus the scope's own shortcuts
 *   isTypingTarget(el)                true for inputs, selects, textareas and contenteditable
 */

/** Scope names, most general first. A scope's shortcuts apply on that screen plus the global ones. */
export const SCOPES = ["global", "reviews", "review", "observations", "corridor", "decision"];

/**
 * Every shortcut. `single` marks keys that are one plain character (switched off by the user setting).
 * `action` is what app/useKeys performs for the global and desk scopes; review-scoped keys are bound by the review
 * screens and listed here so the legend is one source.
 */
export const SHORTCUTS = [
  { id: "KEY-01", scope: "global", keys: ["?"], single: true, action: "legend" },
  { id: "KEY-02", scope: "global", keys: ["ctrl", "k"], single: false, action: "search" },
  { id: "KEY-03", scope: "global", keys: ["/"], single: true, action: "search" },
  { id: "KEY-04", scope: "global", keys: ["g", "r"], single: true, action: "go:/reviews" },
  { id: "KEY-05", scope: "global", keys: ["g", "s"], single: true, action: "go:/standards" },
  { id: "KEY-06", scope: "global", keys: ["g", "h"], single: true, action: "go:/help" },
  { id: "KEY-07", scope: "global", keys: ["alt", "shift", "l"], single: false, action: "language" },
  { id: "KEY-08", scope: "reviews", keys: ["j"], single: true, action: "next-row" },
  { id: "KEY-09", scope: "reviews", keys: ["k"], single: true, action: "prev-row" },
  { id: "KEY-10", scope: "reviews", keys: ["Enter"], single: false, action: "open-row" },
  { id: "KEY-11", scope: "review", keys: ["1-6"], single: true, action: "tab" },
  { id: "KEY-12", scope: "review", keys: ["Esc"], single: false, action: "close" },
  { id: "KEY-13", scope: "observations", keys: ["j"], single: true, action: "next-row" },
  { id: "KEY-14", scope: "observations", keys: ["k"], single: true, action: "prev-row" },
  { id: "KEY-15", scope: "observations", keys: ["Enter"], single: false, action: "open-row" },
  { id: "KEY-16", scope: "observations", keys: ["a"], single: true, action: "accept" },
  { id: "KEY-17", scope: "observations", keys: ["d"], single: true, action: "dismiss" },
  { id: "KEY-18", scope: "observations", keys: ["s"], single: true, action: "source" },
  { id: "KEY-19", scope: "observations", keys: ["[", "]"], single: true, action: "source-step" },
  { id: "KEY-20", scope: "corridor", keys: ["/"], single: true, action: "chainage" },
  { id: "KEY-21", scope: "corridor", keys: ["m", "p", "h"], single: true, action: "view" },
  { id: "KEY-22", scope: "corridor", keys: ["n", "b"], single: true, action: "difference" },
  { id: "KEY-23", scope: "decision", keys: ["ctrl", "Enter"], single: false, action: "submit" },
];

/** The shortcuts shown for a screen: the global ones, then the screen's own. */
export function shortcutsFor(scope) {
  return SHORTCUTS.filter(s => s.scope === "global" || s.scope === scope);
}

/** Which scope a route belongs to (`name` and `tab` from app/router). */
export function scopeOf(route) {
  if (route.name === "reviews") return "reviews";
  if (route.name !== "review") return "global";
  if (route.params.tab === "decision") return "decision";
  if (route.params.tab === "observations") return "observations";
  if (route.params.tab === "corridor") return "corridor";
  return "review";
}

/** True when the event target takes typed text, so single-key shortcuts must not fire. */
export function isTypingTarget(el) {
  if (!el || !el.tagName) return false;
  const tag = el.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || Boolean(el.isContentEditable);
}

/** How long (ms) a "g" waits for its second key. */
export const CHORD_MS = 1200;

/**
 * Advance the key state by one key press.
 * @param {{pending: ("g"|null), at: number}} state previous state
 * @param {{key: string, ctrlKey?: boolean, altKey?: boolean, shiftKey?: boolean, metaKey?: boolean}} ev key event fields
 * @param {{single: boolean, scope: string, now?: number}} opts `single` false turns single-character keys off
 * @returns {{action: (string|null), state: {pending: ("g"|null), at: number}}} the action to run, if any
 */
export function resolveKey(state, ev, { single, scope, now = 0 }) {
  const idle = { pending: null, at: 0 };
  const key = ev.key.length === 1 ? ev.key.toLowerCase() : ev.key;
  if (ev.ctrlKey && key === "k") return { action: "search", state: idle };
  if (ev.altKey && ev.shiftKey && key === "l") return { action: "language", state: idle };
  if (ev.ctrlKey || ev.altKey || ev.metaKey) return { action: null, state: idle };
  if (key === "Shift") return { action: null, state: state };
  if (!single) return { action: null, state: idle };
  if (state.pending === "g" && now - state.at <= CHORD_MS) {
    const hit = SHORTCUTS.find(s => s.keys.length === 2 && s.keys[0] === "g" && s.keys[1] === key);
    return { action: hit ? hit.action : null, state: idle };
  }
  if (key === "g") return { action: null, state: { pending: "g", at: now } };
  if (key === "?") return { action: "legend", state: idle };
  if (key === "/" && scope !== "corridor") return { action: "search", state: idle };
  if (scope === "reviews" && (key === "j" || key === "k")) return { action: key === "j" ? "next-row" : "prev-row", state: idle };
  if ((scope === "review" || scope === "observations" || scope === "corridor") && /^[1-6]$/.test(key)) return { action: `tab:${key}`, state: idle };
  return { action: null, state: idle };
}
