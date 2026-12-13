/**
 * @module   pages/Review
 * @layer    ui
 * @stability stable
 *
 * The review frame (NAVIGATION_IA 6.2; COPY_DECK B0.4-B0.5; mockups 03-06, 10, 11): one header band - one line with
 * the short title (full title in its tooltip), the design chainage and its source, the review window (only while the
 * review is with the caller), a quiet "Read only" tag when the caller cannot act (reason in its tooltip), Print and
 * the one primary action - and six tabs in one row. Each tab is a lazily loaded feature module that receives
 * `{review, route, me, reload}`; see ui/src/README_V2.md. The band is a labelled region (axe "region").
 *
 * Print / export (B17) is a menu of the server's print views and downloads (features/export). The primary action opens the Decision page. While the role's checklist has a blocking row the button stays
 * disabled with a lock and the first reason beside it in a tooltip ("Not available: 3 Critical observations have no
 * decision"), the same reason the Overview and the Decision page give. The Decision page has its own header (no tabs,
 * "Open review" link).
 *
 * Layout: the header height is published as the CSS variable --rv-top so full-height work areas (Observation detail,
 * document viewer, Decision page) fill the window below it without layout shift.
 *
 * URLs: /reviews/<rid> redirects (replace) to the tab the role lens names (`review.lens.tab`, server/lens.py); /reviews/<rid>/<tab>[/<item>[/p/<n>]];
 * /reviews/<rid>/decision is the Decision page behind the primary button.
 */
import { Suspense, lazy, useEffect, useLayoutEffect, useRef } from "react";
import { Alert, EmptyState, Icon, Link, Skeleton, SourceRefs, Tabs } from "../app/components";
import { t, useLang } from "../app/i18n";
import { TABS, navigate } from "../app/router";
import { useReview } from "../app/useReview";
import ExportMenu from "../features/export/ExportMenu";
import { useDecisionPage } from "../features/review/useReviewData";
import "../features/review/strings";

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

/** The tab a review opens on for the caller: the role lens decides (NAVIGATION_IA 5), Overview until it is known. */
const defaultTab = review => (review && review.lens && review.lens.tab) || "overview";

/** Views that use the whole width and height below the header (three-pane work areas). */
const isBleed = (tab, item) => tab === "decision" || ((tab === "observations" || tab === "documents") && Boolean(item));

/**
 * Review frame: header band, tabs and the routed tab module.
 * @param {{route: object, me: object}} props
 */
export default function Review({ route, me }) {
  useLang();
  const rid = route.params.rid;
  const tab = route.params.tab;
  // the Overview reads a reduced bundle (about 60 KB); every other screen reads the observations, so it needs the full one
  const { review, error, ready, reload } = useReview(rid, !tab || tab === "overview" ? "overview" : "full");
  const head = useRef(null);

  useEffect(() => { if (!tab && review) navigate(`/reviews/${rid}/${defaultTab(review)}${window.location.search}`, { replace: true }); }, [rid, tab, review]);
  useEffect(() => {
    if (review) document.title = `${tab === "decision" ? t("DEC-00") : tab === "observations" && route.params.item ? t("TAB-02i", { id: route.params.item }) : t(TAB_IDS[tab] || "TAB-01")} - ${review.short_title}`;
  }, [review, tab, route.params.item]);
  useLayoutEffect(() => {
    const el = head.current;
    if (!el) return undefined;
    const set = () => document.documentElement.style.setProperty("--rv-top", `${Math.round(el.getBoundingClientRect().bottom + window.scrollY)}px`);
    set();
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => ro.disconnect();
  }, [review, tab]);

  if (error) {
    const msg = error.status === 404 ? "This review is not shared with your office, or it does not exist. Ask the officer who sent you the link." : error.message;
    return <main id="main" className="container"><EmptyState title="This review cannot be opened" action={<Link to="/reviews">Open Reviews</Link>}>{msg}</EmptyState></main>;
  }
  if (!review || !tab) return <main id="main" className="container" aria-busy="true"><Skeleton h={28} w="50%" /><div style={{ height: 12 }} /><Skeleton h={240} /></main>;

  const Mod = MODULES[tab];
  const pos = review.position;
  const prim = review.permissions.primary;
  const onDecision = tab === "decision";
  const bleed = isBleed(tab, route.params.item);
  const readOnly = review.showcase ? t("RHD-RO-s") : !prim && review.permissions.reason ? review.permissions.reason : "";

  return (
    <>
      <section className="review-header rh rv-quiet" ref={head} aria-label={t("RHD-00")}>
        <div className="rh__top">
          <h1 className="rh__title" title={review.title}>{review.short_title || review.title}</h1>
          <span className="rh__meta">
            {onDecision ? <span>{pos.level_label}</span> : review.extent ? <span>{review.extent.value} <SourceRefs refs={review.extent.refs} /></span> : null}
            {pos.with_you && pos.window_days && !review.showcase ? (
              <>
                <span className="rh__sep" aria-hidden="true">·</span>
                <span title={`${review.stage_label}: ${pos.window_days} days (${pos.window_basis})`}>Day <em>{pos.day}</em> of {pos.window_days} <span className="rh__basis">({pos.window_basis})</span></span>
                <span className="rh__sep" aria-hidden="true">·</span>
                <span>due <em>{pos.due}</em></span>
              </>
            ) : review.showcase ? null : <><span className="rh__sep" aria-hidden="true">·</span><span>{pos.text}</span></>}
            {readOnly && !onDecision ? <><span className="rh__sep" aria-hidden="true">·</span><span className="rh__ro" tabIndex={0} title={readOnly} aria-label={`${t("RHD-RO")}: ${readOnly}`}>{t("RHD-RO")}</span></> : null}
          </span>
          <div className="rh__actions no-print">
            {onDecision ? <Link to={`/reviews/${rid}/${defaultTab(review)}`}>{t("DEC-15")}</Link> : (
              <>
                <ExportMenu rid={rid} query={route.query} tab={tab} />
                {prim ? <PrimaryAction review={review} prim={prim} /> : null}
              </>
            )}
          </div>
        </div>
        {onDecision ? null : (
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
        )}
      </section>
      <main id="main" className={`${bleed ? "rv-bleed" : "container"} view-enter`} key={tab} tabIndex={-1}>
        {!review.record_check.ok ? (
          <Alert kind="danger" title="Record check failed.">
            Record check failed at entry {review.record_check.broken_at}: the entry does not match its stored fingerprint. Do not forward this review until the Administrator confirms the record.
          </Alert>
        ) : null}
        <Suspense fallback={<Skeleton h={240} />}>
          {!ready ? <Skeleton h={240} /> : Mod ? <Mod review={review} route={route} me={me} reload={reload} /> : <EmptyState title="Page not found" action={<Link to={`/reviews/${rid}`}>Open the review</Link>}>This address does not match a section of the review.</EmptyState>}
        </Suspense>
      </main>
    </>
  );
}

/**
 * The header's one primary action. Disabled (focusable, with the reason as its description) while the Decision page
 * checklist has a blocking row; the reason is the server's sentence for the first blocking row.
 */
function PrimaryAction({ review, prim }) {
  const { data } = useDecisionPage(review);
  const blocker = data && !data.can_act ? data.checklist.find(r => r.blocking && !r.done) : null;
  const go = () => navigate(`/reviews/${review.id}/decision`);
  if (!blocker) return <button type="button" className="btn btn-primary" onClick={go}>{prim.label}</button>;
  return (
    <span className="rh__gate">
      <button type="button" className="btn btn-primary" aria-disabled="true" aria-describedby="rh-gate-reason">
        <Icon name="lock" size={14} />{prim.label}
      </button>
      <span id="rh-gate-reason" role="tooltip" className="rh__tip">Not available: {blocker.reason || blocker.label}</span>
    </span>
  );
}
