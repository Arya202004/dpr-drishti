/**
 * @module   app/SiteFooter
 * @layer    ui
 * @stability stable
 *
 * Footer shown on every screen (including sign-in): the one-line promise (assists, never approves) and links
 * to the About & trust page sections: README summary, API docs, Ethics & limits, Privacy, Benchmark, plus the
 * product version. Landmark: footer (contentinfo).
 */
import { hrefTo } from "./router";
import { VERSION } from "./version";

const LINKS = [["About", "/about"], ["Ethics & limits", "/about/ethics"], ["Privacy", "/about/privacy"], ["API docs", "/about/api"], ["Benchmark", "/about/benchmark"]];

export default function SiteFooter() {
  return <footer className="site-footer no-print">
    <p className="small muted">DPR Drishti assists the officer; it never approves. Every observation cites its evidence; “insufficient evidence” is a valid outcome.</p>
    <nav aria-label="About and trust" className="footer-links">
      {LINKS.map(([l, p]) => <a key={p} href={hrefTo(p)}>{l}</a>)}
      <span className="tiny muted">v{VERSION}</span>
    </nav>
  </footer>;
}
