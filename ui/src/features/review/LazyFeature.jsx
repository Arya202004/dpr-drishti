/**
 * @module   features/review/LazyFeature
 * @layer    ui
 * @stability stable
 *
 * Mounts a feature component owned by another module (map, 3D, drawings, charts, structures, quality,
 * audit timeline) on demand. The module is imported lazily, so heavy libraries load only when the tab
 * opens; while it loads a skeleton shows, and if the module does not exist yet or crashes an error
 * boundary renders a calm "coming up" panel instead of breaking the page.
 *
 * The dynamic import is a template string (`../${group}/${name}.jsx`) so the bundler resolves it by glob
 * and a not-yet-written feature cannot fail the build; it simply rejects at run time and the boundary
 * takes over. Feature files must therefore be `features/<group>/<Name>.jsx` with a default export.
 *
 * Props: group ("geo"), name ("AlignmentMap"), title (shown in the fallback), plus any props for the feature.
 */
import { Component, Suspense, lazy } from "react";
import { EmptyState, Icon, Skeleton } from "../../app/ui";

const cache = new Map();

/** Get (or create) the lazy component for `features/<group>/<name>.jsx`. */
function loadFeature(group, name) {
  const key = `${group}/${name}`;
  if (!cache.has(key)) cache.set(key, lazy(() => import(`../${group}/${name}.jsx`)));
  return cache.get(key);
}

/** Catches load failures and render crashes of one feature. */
class FeatureBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() { return { failed: true }; }

  componentDidCatch(err) { console.warn("Feature unavailable:", this.props.title, err && err.message); }

  render() {
    if (!this.state.failed) return this.props.children;
    return <EmptyState icon="layers" title={`${this.props.title} is coming up`}>
      This view is still being prepared on this server. The rest of the review keeps working.</EmptyState>;
  }
}

const Loading = ({ title }) => <div className="feature-loading" aria-busy="true" aria-label={`Loading ${title}`}>
  <Skeleton h={22} w="35%" /><Skeleton h={320} style={{ marginTop: 12 }} />
  <div className="small muted" style={{ marginTop: 8 }}><Icon name="spinner" className="spin" size={14} /> Loading {title}…</div></div>;

/** @param {{group:string, name:string, title:string, [prop:string]:any}} props */
export default function LazyFeature({ group, name, title, ...props }) {
  const Feature = loadFeature(group, name);
  return <FeatureBoundary key={`${group}/${name}`} title={title}>
    <Suspense fallback={<Loading title={title} />}><Feature {...props} /></Suspense>
  </FeatureBoundary>;
}
