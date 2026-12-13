/**
 * @module   pages/Review
 * @layer    ui
 * @stability stable
 *
 * The review frame (NAVIGATION_IA 6.2; COPY_DECK B0.3-B0.5): breadcrumb, sticky header (title, design chainage with
 * its source, position and window, the one primary action, Print / export) and six tabs in one row. Each tab is a
 * lazily loaded feature module that receives `{review, route, me, reload}`; see ui/src/README_V2.md.
 *
 * URLs: /reviews/<rid> redirects (replace) to the role's default tab; /reviews/<rid>/<tab>[/<item>[/p/<n>]];
 * /reviews/<rid>/decision is the Decision page behind the primary button.
 */
import { Suspense, lazy, useEffect } from "react";
import { Alert, Breadcrumb, Button, EmptyState, Link, Skeleton, SourceRefs, Tabs } from "../app/components";
import { t, useLang } from "../app/i18n";
import { TABS, navigate } from "../app/router";
import { useReview } from "../app/useReview";

const MODULES = {
  overview: lazy(() => import("../features/review/Overview")),
  observations: lazy(() => import("../features/review/Observations")),
  documents: lazy(() => import("../features/review/Documents")),
  corridor: lazy(() => import("../features/corridor/Corridor")),
  register: lazy(() => import("../features/register/Register")),
  history: lazy(() => import("../features/review/History")),
  decision: lazy(() => import("../features/review/Decision")),
};
const TAB_IDS = { overview: "TAB-01", observations: "TAB-02", documents: "TAB-03", corridor: "TAB-04", register: "TAB-05", history: "TAB-06" };

/** Default tab per level (NAVIGATION_IA 5): L1/L2 observations, L3/L4 overview. */
export const defaultTab = me => ((me && me.level && me.level >= 3) || !me ? "overview" : "observations");

export default function Review({ route, me }) {
  useLang();
  const rid = route.params.rid;
  const tab = route.params.tab;
  const { review, error, reload } = useReview(rid);

  useEffect(() => { if (!tab) navigate(`/reviews/${rid}/${defaultTab(me)}${window.location.search}`, { replace: true }); }, [rid, tab, me]);
  useEffect(() => {
    if (review) document.title = `${tab === "decision" ? "Decision" : t(TAB_IDS[tab] || "TAB-01")} - ${review.short_title}`;
  }, [review, tab]);

  if (error) {
    const msg = error.status === 404 ? "This review is not shared with your office, or it does not exist. Ask the officer who sent you the link." : error.message;
    return <main id="main" className="container"><EmptyState title="This review cannot be opened" action={<Link to="/reviews">Open Reviews</Link>}>{msg}</EmptyState></main>;
  }
  if (!review || !tab) return <main id="main" className="container" aria-busy="true"><Skeleton h={28} w="50%" /><div style={{ height: 12 }} /><Skeleton h={240} /></main>;

  const Mod = MODULES[tab];
  const pos = review.position;
  const prim = review.permissions.primary;
  const crumbs = [{ label: t("NAV-02"), to: "/reviews" }, { label: review.short_title, to: `/reviews/${rid}/${defaultTab(me)}` }];
  crumbs.push({ label: tab === "decision" ? "Decision" : t(TAB_IDS[tab]), to: route.params.item ? `/reviews/${rid}/${tab}` : undefined });
  if (route.params.item) crumbs.push({ label: route.params.item });

  return (
    <>
      <div className="review-header">
        <Breadcrumb items={crumbs} />
        <div className="cluster" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
          <div>
            <h1 style={{ marginBottom: 4 }}>{review.title}</h1>
            <div className="line2">
              {review.extent ? <>{review.extent.value} (design) - <SourceRefs refs={review.extent.refs} /> | </> : null}
              {pos.text}
              {pos.with_you && pos.window_days ? <> - <span title={`${review.stage_label}: ${pos.window_days} days (${pos.window_basis})`}>Day {pos.day} of {pos.window_days}</span> - due {pos.due}</> : null}
              {" | "}Graded for: {review.graded_for}
            </div>
          </div>
          <div className="cluster">
            {prim && tab !== "decision" ? <Button variant="primary" onClick={() => navigate(`/reviews/${rid}/decision`)}>{prim.label}</Button> : null}
          </div>
        </div>
        {!prim && !review.showcase && review.permissions.reason ? <p className="small muted" style={{ margin: "0 0 var(--s-2)" }}>{review.permissions.reason}</p> : null}
        {review.showcase ? <p className="small muted" style={{ margin: "0 0 var(--s-2)" }}>Read only: this is the pinned sample review. You can read and print it.</p> : null}
        <Tabs
          label="Review sections"
          current={tab}
          items={TABS.map(id => ({
            id,
            label: t(TAB_IDS[id]),
            count: id === "observations" ? review.counts.observations : id === "documents" ? review.counts.documents : 0,
            title: id === "observations" ? `${review.counts.observations} observations on this review (all documents, all grades)` : undefined,
            to: `/reviews/${rid}/${id}`,
          }))}
        />
      </div>
      <main id="main" className="container view-enter" key={tab} tabIndex={-1}>
        {!review.record_check.ok ? (
          <Alert kind="danger" title="Record check failed.">
            Record check failed at entry {review.record_check.broken_at}: the entry does not match its stored fingerprint. Do not forward this review until the Administrator confirms the record.
          </Alert>
        ) : null}
        <Suspense fallback={<Skeleton h={240} />}>
          {Mod ? <Mod review={review} route={route} me={me} reload={reload} /> : <EmptyState title="Page not found" action={<Link to={`/reviews/${rid}`}>Open the review</Link>}>This address does not match a section of the review.</EmptyState>}
        </Suspense>
      </main>
    </>
  );
}
