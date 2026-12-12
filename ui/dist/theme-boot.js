/**
 * @module   theme-boot
 * @layer    ui
 * @stability stable
 *
 * Applies the saved theme before the first paint so a dark-mode user never sees a white flash. It is a separate file
 * (not an inline script) because the Content-Security-Policy allows scripts from this origin only.
 */
try {
  var t = localStorage.getItem("theme");
  if (t && t !== "system") document.documentElement.setAttribute("data-theme", t);
} catch (e) { /* storage blocked: the system theme applies */ }
