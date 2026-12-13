/**
 * @module   features/evaluator/useGuide
 * @layer    ui
 * @stability stable
 *
 * The guided route of evaluator mode: loads GET /api/v2/evaluator/route, keeps {on, i} in localStorage, and performs a
 * step (switch to the step's role - its own copy of the sample sits at that role's level - then open its screen). Switching the guide off leaves
 * the evaluator wherever they are; it never blocks anything (R-EVAL).
 *
 *   const g = useGuide(me)  ->  {route, guide, total, toggle(), move(delta)}
 */
import { useCallback, useEffect, useState } from "react";
import { api } from "../../app/api";
import { navigate } from "../../app/router";
import { actAs } from "../../app/session";
import { GUIDE_KEY, moveGuide, readGuide, startGuide, stepTarget, writeGuide } from "./model";

/**
 * @param {{sample_id: string, act_as: string}} me GET /api/v2/me of the evaluator
 * @returns {{route: (object|null), guide: {on: boolean, i: number}, total: number, toggle: Function, move: Function}}
 */
export function useGuide(me) {
  const [route, setRoute] = useState(null);
  const [guide, setGuide] = useState(() => readGuide(localStorage.getItem(GUIDE_KEY)));
  useEffect(() => {
    let live = true;
    api.get("/api/v2/evaluator/route").then(r => live && setRoute(r)).catch(() => {});
    return () => { live = false; };
  }, [me.sample_id]);

  const total = route ? route.total : 0;
  const save = useCallback(g => { localStorage.setItem(GUIDE_KEY, writeGuide(g)); setGuide(g); }, []);
  const open = useCallback(async g => {
    const step = route && route.steps[g.i - 1];
    if (!step) return;
    let sid = me.sample_id;
    if (step.role_id !== me.act_as) sid = (await actAs(step.role_id)) || sid;  // the role's own copy, at its level
    navigate(stepTarget(step, sid).path);
  }, [route, me.sample_id, me.act_as]);

  const toggle = useCallback(() => {
    if (guide.on) { save({ ...guide, on: false }); return; }
    const g = startGuide(route);
    save(g);
    open(g);
  }, [guide, route, save, open]);
  const move = useCallback(delta => {
    const g = moveGuide(guide, delta, total);
    save(g);
    open(g);
  }, [guide, total, save, open]);
  return { route, guide, total, toggle, move };
}
