/**
 * @module   features/evaluator/EvaluatorBar
 * @layer    ui
 * @stability stable
 *
 * The Evaluator bar (R-EVAL, mockup 14): one quiet line above the navbar, in evaluator sessions only. A compact stepper
 * of the review chain - Received, the four levels, Sanction (external) - where the file's level is filled, the level
 * being viewed carries the "View as" role choice, and every level step switches the role while the screen stays where
 * it is. The bar is tinted with the accent so it reads as the evaluator's frame, never as part of an officer's screen.
 * On the right the guided route ("Guided route - step n of N", N from the route data; pressing it starts or stops the
 * route, arrows step) and Exit. No sentences. Data: desk payload `evaluator.flow`, role catalogue,
 * GET /api/v2/evaluator/route.
 */
import { Icon } from "../../app/components";
import { t, useLang } from "../../app/i18n";
import { navigate } from "../../app/router";
import { actAs, signOut } from "../../app/session";
import { useRoles } from "../../app/useRoles";
import { levelName, roleForLevel, stepperItems } from "./model";
import { useGuide } from "./useGuide";
import "./strings";

/**
 * @param {{me: object, flow: (object[]|null)}} props `me` = GET /api/v2/me, `flow` = `desk.evaluator.flow`
 * @returns {JSX.Element}
 */
export default function EvaluatorBar({ me, flow }) {
  useLang();
  const cat = useRoles();
  const g = useGuide(me);
  const items = stepperItems(flow, me.role.level);
  const titleOf = id => (cat && cat.roles.find(r => r.id === id) ? cat.roles.find(r => r.id === id).title : "");
  const select = cat ? (
    <select className="form-select evb__select" aria-label={t("EVB-02")} value={me.act_as || ""} onChange={e => actAs(e.target.value)}>
      {cat.levels.map(l => (
        <optgroup key={l.n} label={l.label}>
          {cat.roles.filter(r => r.level === l.n && r.kind !== "evaluator").map(r => <option key={r.id} value={r.id}>{r.title}</option>)}
        </optgroup>
      ))}
      <optgroup label={t("EVB-09")}>{cat.roles.filter(r => r.kind === "reserved").map(r => <option key={r.id} value={r.id}>{r.title}</option>)}</optgroup>
    </select>
  ) : null;

  return (
    <div className="evb" role="region" aria-label={t("EVB-05")}>
      <span className="evb__tag">{t("EVB-05")}</span>
      <ol className="evb__steps" aria-label={t("EVB-06")}>
        <li className="evb__step evb__step--done"><Icon name="check" size={12} /><span className="evb__l">{t("EVB-07")}</span></li>
        {items.map(l => {
          const role = roleForLevel(cat && cat.roles, l.level);
          return (
            <li key={l.level} className={`evb__step evb__step--${l.state}${l.viewing ? " evb__step--view" : ""}`} aria-current={l.state === "current" ? "step" : undefined}>
              {l.state === "done" ? <Icon name="check" size={12} /> : <span className="evb__n" aria-hidden="true">{l.level}</span>}
              {l.viewing ? (
                <span className="evb__l">{levelName(l.label)}</span>
              ) : (
                <button type="button" className="evb__go" disabled={!role} aria-label={t("EVB-25", { level: l.label, role: titleOf(role) })} title={t("EVB-25", { level: l.label, role: titleOf(role) })} onClick={() => actAs(role)}>
                  <span className="evb__l">{levelName(l.label)}</span>
                </button>
              )}
              {l.state === "current" ? <span className="visually-hidden">{t("EVB-26")}</span> : null}
              {l.viewing ? <span className="evb__view"><Icon name="eye" size={12} />{select}</span> : null}
            </li>
          );
        })}
        <li className="evb__step evb__step--ext"><span className="evb__l">{t("EVB-08")}</span></li>
      </ol>
      <span className="evb__guide">
        <button type="button" className="evb__route" aria-pressed={g.guide.on} disabled={!g.route} title={t("EVB-28")} onClick={g.toggle}>
          {g.route ? t("EVB-20", { n: g.guide.on ? g.guide.i : g.route.current_step || 1, total: g.total }) : t("EVB-20b")}
        </button>
        {g.guide.on ? (
          <>
            {g.route && g.route.steps[g.guide.i - 1] ? <span className="evb__cap" aria-live="polite">{g.route.steps[g.guide.i - 1].label}</span> : null}
            <button type="button" className="evb__arrow" aria-label={t("EVB-22")} disabled={g.guide.i <= 1} onClick={() => g.move(-1)}><Icon name="prev" size={12} /></button>
            <button type="button" className="evb__arrow" aria-label={t("EVB-23")} disabled={g.guide.i >= g.total} onClick={() => g.move(1)}><Icon name="next" size={12} /></button>
          </>
        ) : null}
        <button type="button" className="btn btn-link evb__exit" onClick={() => signOut().then(() => navigate("/", { replace: true }))}>{t("EVB-24")}</button>
      </span>
    </div>
  );
}
