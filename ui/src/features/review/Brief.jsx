/**
 * @module   features/review/Brief
 * @layer    ui
 * @stability stable
 *
 * The appraisal brief (COPY_DECK B3.6, OVR-70..OVR-74): cost lines with sources, the open Critical and Major
 * observations (at most ten, then "All n"), who decided what by level, and the certificates on file.
 * Data in: the review bundle and the role catalogue (certificate kinds). Used by Overview (Level 4) and the
 * Appraisal desk home (features/desk).
 */
import { useMemo } from "react";
import { GradeMark, Link, ObsLink, SourceRefs } from "../../app/components";
import { t } from "../../app/i18n";
import { useRoles } from "../../app/useRoles";
import { observationsUrl as listUrl } from "./model";

/**
 * Critical and Major observations that stand (not dismissed).
 * @param {object[]} observations the review's observations
 * @returns {object[]}
 */
export const openCriticalMajor = observations => observations.filter(o => ["Critical", "Major"].includes(o.grade.gate) && o.status.code !== "dismissed");

/**
 * B3.6 appraisal brief: open Critical and Major observations, who decided what, certificates on file. Shown on the
 * Overview at Level 4 and as the lead block of the Appraisal desk home (mockup 12).
 * @param {{review: object, lead?: JSX.Element}} props  the review bundle; `lead` replaces the plain heading (the desk puts its headline and actions there and the brief reads in two columns)
 * @returns {JSX.Element}
 */
export default function Brief({ review, lead = null }) {
  const roles = useRoles();
  const open = useMemo(() => openCriticalMajor(review.observations), [review.observations]);
  const levels = useMemo(() => {
    const out = {};
    review.observations.forEach(o => Object.entries(o.decisions || {}).forEach(([lv, d]) => {
      const row = out[lv] || (out[lv] = { accept: 0, dismiss: 0, refer: 0, who: new Set() });
      row[d.what] = (row[d.what] || 0) + 1;
      if (d.by) row.who.add(`${d.by.name}, ${d.by.role_title}`);
    }));
    return Object.entries(out).sort();
  }, [review.observations]);
  const certs = review.position.certificates || {};
  const cost = (review.facts || []).filter(f => ["civil_cost", "total_project_cost"].includes(f.key));
  return (
    <section className={`rv-section brief${lead ? " brief--wide" : ""}`} aria-labelledby="ov-brief">
      {lead || <div className="rv-section__h"><h2 id="ov-brief">{t("OVR-70")}</h2></div>}
      {cost.length ? <p className="ov__sub">{cost.map((f, i) => <span key={f.key}>{i ? "; " : ""}{f.label} {f.value} <SourceRefs refs={f.refs} /></span>)}</p> : null}
      <div className="brief__cols">
      <div>
      <h3 className="rv-lbl" style={{ margin: "var(--s-3) 0 var(--s-1)" }}>{t("OVR-72")} ({open.length})</h3>
      <table className="rv-table flush">
        <thead><tr><th>{t("OBL-10")}</th><th>{t("OBL-03")}</th><th>{t("OBL-12")}</th><th>{t("OBL-04")}</th></tr></thead>
        <tbody>
          {open.slice(0, 10).map(o => (
            <tr key={o.id}><td><ObsLink rid={review.id} id={o.id} /></td><td><GradeMark grade={o.grade.display} /></td><td title={o.title}>{o.title.split(":")[0]}</td><td>{o.status.label}</td></tr>
          ))}
        </tbody>
      </table>
      {open.length > 10 ? <p className="ov__note"><Link to={listUrl(review, { grade: ["Critical", "Major"] })}>All {open.length}</Link></p> : null}
      </div>
      <div>
      <h3 className="rv-lbl" style={{ margin: "var(--s-3) 0 var(--s-1)" }}>{t("OVR-73")}</h3>
      {levels.length ? (
        <table className="rv-table flush">
          <thead><tr><th>{t("HIS-04l")}</th><th>{t("HIS-04o")}</th><th className="num">{t("OVR-22a")}</th><th className="num">{t("OVR-22d")}</th><th className="num">{t("OVR-22f")}</th></tr></thead>
          <tbody>{levels.map(([lv, r]) => <tr key={lv}><td>Level {lv}</td><td>{[...r.who].join("; ")}</td><td className="num">{r.accept}</td><td className="num">{r.dismiss}</td><td className="num">{r.refer}</td></tr>)}</tbody>
        </table>
      ) : <p className="ov__note">{t("OBD-26n")}</p>}
      <h3 className="rv-lbl" style={{ margin: "var(--s-4) 0 var(--s-1)" }}>{t("OVR-74")}</h3>
      <table className="rv-table flush">
        <tbody>
          {(roles ? roles.certificates : []).map(c => (
            <tr key={c.kind}><td>{c.label} <span className="rv-meta">({c.basis})</span></td>
              <td>{certs[c.kind] ? <span className="rv-state rv-state--done">{certs[c.kind].date || certs[c.kind].by?.name}</span> : <span className="rv-state rv-state--todo">{t("OVR-74n")}</span>}</td></tr>
          ))}
        </tbody>
      </table>
      </div>
      </div>
    </section>
  );
}
