/**
 * @module   features/submission/Progress
 * @layer    ui
 * @stability stable
 *
 * Check progress (COPY_DECK B14.2, PRG-01..PRG-10): the named stages with their state, one honest progress line (the
 * stage, the document and page being read, the estimate, or the queue position), and - kept apart - the documents that
 * were not checked with the reason. The page may be left (PRG-05); polling stops when it unmounts. When the server
 * reports the review, the screen opens it. Data: GET /api/v2/submissions/<id>/progress, polled every 2 s.
 */
import { useEffect, useState } from "react";
import { api } from "../../app/api";
import { Alert, Icon, Link, Skeleton, useToast } from "../../app/components";
import { t } from "../../app/i18n";
import { navigate } from "../../app/router";
import { progressView } from "./model";
import "./strings";

const POLL_MS = 2000;

/**
 * @param {{id: string}} props submission id
 * @returns {JSX.Element}
 */
export default function Progress({ id }) {
  const [p, setP] = useState(null);
  const [error, setError] = useState(null);
  const toast = useToast();
  useEffect(() => {
    let live = true;
    let timer = 0;
    const tick = async () => {
      try {
        const r = await api.get(`/api/v2/submissions/${id}/progress`);
        if (!live) return;
        setP(r);
        if (r.state === "done" && r.review_id) { toast(t("PRG-08")); navigate(`/reviews/${r.review_id}`, { replace: true }); return; }
        if (r.state !== "failed") timer = setTimeout(tick, POLL_MS);
      } catch (e) { if (live) setError(e); }
    };
    tick();
    return () => { live = false; clearTimeout(timer); };
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { document.title = `${t("PRG-01")} - DPR Drishti`; }, []);

  const v = p ? progressView(p) : null;
  const cur = v && v.current;
  const line = !p ? null : v.queued ? t("PRG-04", { n: p.queue_pos }) : cur ? t("PRG-03", { stage: cur.label, document: p.document || "-", p: p.page || "-", P: p.pages || "-", m: p.eta_min ?? "-" }) : "";
  return (
    <main id="main" className="container sub view-enter" tabIndex={-1}>
      <h1>{t("PRG-01")}</h1>
      {error ? <Alert kind="danger">{error.message}</Alert> : null}
      {p && v.failed ? <Alert kind="danger">{t("PRG-10", { reason: p.error || "-" })}</Alert> : null}
      {!p ? <Skeleton h={160} /> : (
        <>
          <div className="sub__bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={v.pct} aria-label={t("PRG-01")}><span style={{ width: `${v.pct}%` }} /></div>
          <p className="sub__line" aria-live="polite">{line}</p>
          <ol className="sub__stages" aria-label={t("PRG-02")}>
            {v.stages.map(s => (
              <li key={s.n} className={`sub__stage sub__stage--${s.state}`} aria-current={s.state === "current" ? "step" : undefined}>
                {s.state === "done" ? <Icon name="check" size={14} /> : s.state === "current" ? <Icon name="clock" size={14} /> : <Icon name="circle" size={14} />}
                <span>{s.n} {s.label}</span><span className="visually-hidden">{t("PRG-11", { state: t(`PRG-s-${s.state}`) })}</span>
              </li>
            ))}
          </ol>
          {v.notChecked.length ? (
            <section className="rv-section" aria-labelledby="pg-nc">
              <div className="rv-section__h"><h2 id="pg-nc">{t("PRG-06")}</h2></div>
              <ul className="sub__list">{v.notChecked.map(d => <li key={d.name}>{t("PRG-07", { doc: d.name, reason: d.reason })}</li>)}</ul>
            </section>
          ) : null}
          <p className="sub__leave">{p.leave_note ? t("PRG-05") : ""} <Link to="/reviews">{t("PRG-05l")}</Link></p>
        </>
      )}
    </main>
  );
}
