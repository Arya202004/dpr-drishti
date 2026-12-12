/**
 * @module   app/Switchers
 * @layer    ui
 * @stability stable
 *
 * Language (English / हिन्दी) segmented control and light/dark theme toggle, shared by the header and login.
 */
import { useLang } from "./i18n";
import { isDark, setTheme, useTheme } from "./theme";
import { Button } from "./ui";

/** Language segmented control (aria-pressed buttons). */
export function LangToggle() {
  const [lang, setLang] = useLang();
  return <div className="seg" role="group" aria-label="Language / भाषा">
    <button type="button" aria-pressed={lang === "en"} aria-label="English" onClick={() => setLang("en")}><span className="lg-full">English</span><span className="lg-short" aria-hidden="true">EN</span></button>
    <button type="button" aria-pressed={lang === "hi"} aria-label="हिन्दी" lang="hi" onClick={() => setLang("hi")}><span className="lg-full">हिन्दी</span><span className="lg-short" aria-hidden="true">हि</span></button></div>;
}

/** Toggles explicit light/dark (starting from the effective theme). */
export function ThemeToggle() {
  useTheme();
  const dark = isDark();
  return <Button variant="ghost" iconOnly size="sm" icon={dark ? "sun" : "moon"} label={dark ? "Switch to light theme" : "Switch to dark theme"} onClick={() => setTheme(dark ? "light" : "dark")} />;
}

/** Both controls side by side. */
export default function Switchers() { return <div className="row" style={{ gap: 8 }}><LangToggle /><ThemeToggle /></div>; }
