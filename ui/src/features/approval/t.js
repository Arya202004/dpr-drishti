/**
 * @module   features/approval/t
 * @layer    ui
 * @stability beta
 *
 * Identity marker for user-facing English strings. Translation is done by the shell's DOM observer
 * (app/i18n, keyed by exact English text in app/hi.json), which can also restore English; calling the raw
 * translator here would freeze Hindi into the render. Keeping the call sites lets strings be grepped for hi.json.
 */
export const t = s => s;
