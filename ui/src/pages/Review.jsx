/**
 * @module   pages/Review
 * @layer    ui
 * @stability stable
 *
 * The review frame (NAVIGATION_IA 6.2; COPY_DECK B0.4-B0.5; mockups 03-06, 10, 11): one header band (title, meta line
 * with the design chainage and its source, the review window, Print and the one primary action) and six tabs in one
 * row. Each tab is a lazily loaded feature module that receives `{review, route, me, reload}`; see ui/src/README_V2.md.
 *
 * The primary action opens the Decision page. While the role's checklist has a blocking row the button stays
 * disabled with a lock and the first reason beside it in a tooltip ("Not available: 3 Critical observations have no
 * decision"), the same reason the Overview and the Decision page give. The Decision page has its own header (no tabs,
 * "Open review" link).
 *
 * Layout: the header height is published as the CSS variable --rv-top so full-height work areas (Observation detail,
 * document viewer, Decision page) fill the window below it without layout shift.
 *
 * URLs: /reviews/<rid> redirects (replace) to the role's default tab; /reviews/<rid>/<tab>[/<item>[/p/<n>]];
 * /reviews/<rid>/decision is the Decision page behind the primary button.
 */
import { Suspense, lazy, useEffect, useLayoutEffect, useRef } from "react";
import { api } from "../app/api";
import { Alert, EmptyState, Icon, Link, Skeleton, SourceRefs, Tabs } from "../app/components";
import { t, useLang } from "../app/i18n";
import { TABS, navigate } from "../app/router";
import { useReview } from "../app/useReview";
import { useDecisionPage } from "../features/review/useReviewData";
import "../features/review/strings";
import "../features/review/review.css";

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
  const { review, error, reload } = useReview(rid);
  const head = useRef(null);

  useEffect(() => { if (!tab) navigate(`/reviews/${rid}/${defaultTab(me)}${window.location.search}`, { replace: true }); }, [rid, tab, me]);
  useEffect(() => {
    if (review) document.title = `${tab === "decision" ? t("DEC-00") : t(TAB_IDS[tab] || "TAB-01")} - ${review.short_title}`;
  }, [review, tab]);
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

  return (
    <>
      <div className="review-header rh rv-quiet" ref={head}>
        <div className="rh__top">
          <h1 className="rh__title">{review.title}</h1>
          <span className="rh__meta">
            {onDecision ? <span>{pos.level_label}</span> : review.extent ? <span>{review.extent.value} <SourceRefs refs={review.extent.refs} /></span> : null}
            {pos.with_you && pos.window_days ? (
              <>
                <span className="rh__sep" aria-hidden="true">·</span>
                <span title={`${review.stage_label}: ${pos.window_days} days (${pos.window_basis})`}>Day <em>{pos.day}</em> of {pos.window_days}</span>
                <span className="rh__sep" aria-hidden="true">·</span>
                <span>due <em>{pos.due}</em></span>
              </>
            ) : <><span className="rh__sep" aria-hidden="true">·</span><span>{pos.text}</span></>}
          </span>
          <div className="rh__actions no-print">
            {onDecision ? <Link to={`/reviews/${rid}/${defaultTab(me)}`}>{t("DEC-15")}</Link> : (
              <>
                <button type="button" className="btn btn-link rh__print" onClick={() => printView(rid)}>{t("DEC-12")}</button>
                {prim ? <PrimaryAction review={review} prim={prim} /> : null}
              </>
            )}
          </div>
        </div>
        {!prim && !review.showcase && review.permissions.reason && !onDecision ? <p className="rh__note">{review.permissions.reason}</p> : null}
        {review.showcase ? <p className="rh__note">Read only: this is the pinned sample review. You can read and print it.</p> : null}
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
      </div>
      <main id="main" className={`${bleed ? "rv-bleed" : "container"} view-enter`} key={tab} tabIndex={-1}>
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

/** Print the current view and record the export (PRT-06); the record entry is best effort. */
function printView(rid) {
  api.post(`/api/v2/reviews/${rid}/exports`, { artefact: document.title, format: "print" }).catch(() => {});
  window.print();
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
