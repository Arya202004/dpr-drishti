/**
 * @module   features/review/ObservationDetail
 * @layer    ui
 * @stability stable
 *
 * Observation detail with the source pane (COPY_DECK B5; mockup 05; mobile mockup 13). Three zones: the filtered
 * list (secondary, tinted, one line per row), the detail (primary, white, 24 px title) and the source pane
 * (reference, paper on a darker surround). Reading order: 1 title, 2 Accept (primary), 3 what the documents say
 * (values with their sources), 4 source page with the quote boxed, 5 disclosures (Why this grade, Requirement,
 * Action asked, the observation in full, Decisions).
 *
 * Role lens (review.lens): `mode` decide -> Accept / Dismiss / Refer to {next level} / Change grade / Remark;
 * propose -> Propose accept / dismiss / grade (B5.3); remark -> Remark only (B5.4); read -> a read-only line. Refer
 * and Countersign appear only when the server's permissions list them. Critical and Major observations cannot be
 * accepted or dismissed until one of their sources has been shown (OBD-24).
 *
 * Keys (OBL-24): J next, K previous (history replaced), A accept, D dismiss, R refer, G change grade, S source pane,
 * [ and ] step sources, Esc closes a form. Stepping is instant: the observation is in the bundle; its history is
 * fetched once per review version and the next observation's history and first page are prefetched.
 *
 * Data out: POST decision / grade / remarks / proposal / countersign, then `reload()`; toasts TST-01..TST-09 with
 * Undo (withdraws the decision at this level).
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../app/api";
import { GradeMark, Link, SourceRefs, useSource, useToast } from "../../app/components";
import { t } from "../../app/i18n";
import { pulse } from "../../app/motion";
import { paneWidth, prefetchPage } from "../../app/pageImage";
import { navigate, setQuery } from "../../app/router";
import { distinctRefs, filterLabel, firstSentence, reasonLabel } from "./model";
import { ObservationForm } from "./ObservationForms";
import { useRoles } from "../../app/useRoles";
import { Disclosure, Evidence, ProvenanceChips } from "./parts";
import { SourceCrop, SourcePane } from "./SourcePane";
import { prefetchObservation, useObservationDetail } from "./useReviewData";
import { useWindowed } from "../../app/useWindowed";

const ROW_H = 37;
const typing = el => el && el.closest && el.closest("input, textarea, select, [contenteditable='true']");
const shortRef = label => String(label || "").replace(" - page ", " p. ").replace(" - slide ", " s. ");

/**
 * Detail view of one observation.
 * @param {{review: object, list: object[], filter: object, obs: object, route: object, reload: () => Promise<void>}} props
 *   `list` is the filtered, sorted list the officer steps through; `obs` the selected observation (from the bundle).
 */
export default function ObservationDetail({ review, list, filter, obs, route, reload }) {
  const lens = review.lens || { mode: "read", next_level: null, countersign_ids: [] };
  const perms = review.permissions.actions;
  const roles = useRoles();
  const toast = useToast();
  const { setInlinePane } = useSource();
  const { data: detail } = useObservationDetail(review, obs.id);
  const [form, setForm] = useState(null);
  const [pane, setPane] = useState(true);
  const [seen, setSeen] = useState(() => new Set());
  const [busy, setBusy] = useState(false);
  const status = useRef(null);
  const listBox = useRef(null);

  const pos = list.findIndex(o => o.id === obs.id);
  const qs = route.path.includes("?") ? `?${route.path.split("?")[1]}` : "";
  const query = useMemo(() => { const u = new URLSearchParams(qs); u.delete("src"); const s = u.toString(); return s ? `?${s}` : ""; }, [qs]);
  const go = useCallback((o, replace = true) => { if (o) navigate(`/reviews/${review.id}/observations/${encodeURIComponent(o.id)}${query}`, { replace }); }, [review.id, query]);
  const next = pos >= 0 ? list[pos + 1] : list[0];
  const prev = pos > 0 ? list[pos - 1] : null;

  const srcIndex = Math.max(0, obs.refs.findIndex(r => r.ref_id === route.query.src));
  const setIndex = useCallback(i => { setPane(true); setQuery({ src: obs.refs[i]?.ref_id || null }, { replace: true }); }, [obs.refs]);
  useEffect(() => {
    setInlinePane((refs, i) => {
      const k = obs.refs.findIndex(r => r.ref_id === refs[i].ref_id);
      setPane(true);
      if (k >= 0) setQuery({ src: obs.refs[k].ref_id }, { replace: true });
    });
    return () => setInlinePane(null);
  }, [obs.refs, setInlinePane]);
  useEffect(() => { setForm(null); }, [obs.id]);

  // stepping ahead: the next observation's history and first page
  useEffect(() => {
    if (!next) return;
    prefetchObservation(review, next.id);
    const r = next.refs.find(x => x.kind === "pdf" && x.page);
    if (r) prefetchPage({ rid: review.id, docId: r.doc_id, page: r.page, width: paneWidth() });
  }, [review, next]);

  // keep the selected row visible in the list
  useEffect(() => {
    const el = listBox.current;
    if (!el || pos < 0) return;
    const top = 40 + pos * ROW_H;
    if (top < el.scrollTop + 40 || top + ROW_H > el.scrollTop + el.clientHeight) el.scrollTop = top - el.clientHeight / 3;
  }, [pos]);

  const high = obs.grade.gate === "Critical" || obs.grade.gate === "Major";
  const sourceSeen = seen.has(obs.id);
  const gated = high && !sourceSeen;
  const onShown = useCallback(() => setSeen(s => (s.has(obs.id) ? s : new Set(s).add(obs.id))), [obs.id]);

  const after = useCallback(async (message, undo) => {
    await reload();
    pulse(status.current);
    toast(message, undo ? { undo } : undefined);
  }, [reload, toast]);
  const withdraw = useCallback(async () => {
    await api.post(`/api/v2/reviews/${review.id}/observations/${encodeURIComponent(obs.id)}/decision`, { action: "clear" });
    await reload();
    toast(t("TST-09", { id: obs.id }));
  }, [review.id, obs.id, reload, toast]);
  const accept = useCallback(async () => {
    if (gated || busy) return;
    if (obs.grade.gate === "Critical") { setForm("accept"); return; }  // a Critical is accepted with a reason code and a one-line basis
    setBusy(true);
    try {
      await api.post(`/api/v2/reviews/${review.id}/observations/${encodeURIComponent(obs.id)}/decision`, { action: "accept" });
      await after(t("TST-01", { id: obs.id }), withdraw);
    } catch (e) {
      toast(e.message);
    } finally {
      setBusy(false);
    }
  }, [gated, busy, review.id, obs.id, obs.grade.gate, after, withdraw, toast]);
  const propose = useCallback(async () => {
    try {
      await api.post(`/api/v2/reviews/${review.id}/observations/${encodeURIComponent(obs.id)}/proposal`, { decision: "accept" });
      await after(t("TST-07", { id: obs.id }));
    } catch (e) { toast(e.message); }
  }, [review.id, obs.id, after, toast]);
  const countersign = useCallback(async () => {
    try {
      await api.post(`/api/v2/reviews/${review.id}/observations/${encodeURIComponent(obs.id)}/countersign`, {});
      await after(t("TST-08", { id: obs.id }));
    } catch (e) { toast(e.message); }
  }, [review.id, obs.id, after, toast]);
  const formDone = useCallback(({ kind, body, res }) => {
    setForm(null);
    const msg = {
      accept: t("TST-01", { id: obs.id }),
      dismiss: t("TST-02", { id: obs.id, code: reasonLabel(roles, body.reason_code) || body.reason_code }),
      refer: t("TST-04", { id: obs.id, level: lens.next_level || "" }),
      grade: res?.event?.after?.provisional ? t("TST-03p", { id: obs.id, grade: body.grade }) : t("TST-03", { id: obs.id, grade: body.grade }),
      remark: t("TST-05", { id: obs.id }),
    }[kind] || t("TST-07", { id: obs.id });
    after(msg, kind === "accept" || kind === "dismiss" || kind === "refer" ? withdraw : undefined);
  }, [obs.id, lens.next_level, after, withdraw, roles]);

  const can = {
    decide: lens.mode === "decide" && perms.includes("decide"),
    refer: perms.includes("refer"),
    regrade: perms.includes("regrade"),
    remark: perms.includes("remark"),
    propose: lens.mode === "propose" && perms.includes("propose"),
    countersign: (lens.countersign_ids || []).includes(obs.id),
  };

  useEffect(() => {
    const onKey = e => {
      if (e.ctrlKey || e.metaKey || e.altKey || typing(e.target) || document.querySelector(".modal-backdrop")) return;
      const k = e.key.toLowerCase();
      if (k === "j" && next) { e.preventDefault(); go(next); }
      else if (k === "k" && prev) { e.preventDefault(); go(prev); }
      else if (form) return;
      else if (k === "a" && can.decide) { e.preventDefault(); accept(); }
      else if (k === "d" && can.decide && !gated) { e.preventDefault(); setForm("dismiss"); }
      else if (k === "r" && can.refer) { e.preventDefault(); setForm("refer"); }
      else if (k === "g" && can.regrade) { e.preventDefault(); setForm("grade"); }
      else if (k === "s") { e.preventDefault(); setPane(true); setTimeout(() => document.querySelector(".sp__paper")?.focus(), 0); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [next, prev, go, form, can.decide, can.refer, can.regrade, gated, accept]);

  const win = useWindowed({ count: list.length, rowHeight: ROW_H, scroller: useCallback(() => listBox.current, []), anchor: useCallback(() => listBox.current?.querySelector(".od__rows"), []) });
  const verified = obs.refs.filter(r => r.quote_verified).length;
  const history = detail ? detail.history : null;
  const decisions = history ? history.filter(e => e.decision || e.what === "proposed" || e.what === "comment") : [];
  const lastDecision = decisions[decisions.length - 1];
  const og = obs.grade.officer;
  const label = filterLabel(filter, review.documents, k => t({ reference: "PRV-07", machine: "PRV-08", officer: "PRV-09", check: "PRV-03" }[k] || "PRV-07"));
  const ref = obs.refs[srcIndex];

  return (
    <div className={`od rv-root rv-quiet${pane ? "" : " od--nosrc"}`}>
      <nav className="od__list" ref={listBox} aria-label="Observations in this list">
        <div className="od__lh">
          <span><em>{list.length}</em> {label ? label.toLowerCase() : `of ${review.counts.observations}`}</span>
          <Link to={`/reviews/${review.id}/observations${query}`}>{t("OBL-25t")}</Link>
        </div>
        <div className="od__rows" style={{ paddingTop: win.before, paddingBottom: win.after }}>
          {list.slice(win.start, win.end).map(o => (
            <button key={o.id} type="button" className="od__row" aria-current={o.id === obs.id ? "true" : undefined} title={o.title} onClick={() => go(o, false)}>
              <span className="od__rid">{o.id}</span><GradeMark grade={o.grade.display} bare /><span className="od__rt">{o.title}</span>
            </button>
          ))}
        </div>
      </nav>

      <article className="od__main" aria-labelledby="od-title">
        <div className="od__mbar">
          <Link to={`/reviews/${review.id}/observations${query}`}>‹ {t("MOB-01")}</Link>
          <span>{pos >= 0 ? t("OBD-03", { i: pos + 1, n: list.length }) : ""}</span>
        </div>
        <div className="od__idline">
          <strong>{obs.id}</strong><span className="rv-sep">·</span><GradeMark grade={obs.grade.display} /><span className="rv-sep">·</span><span>{obs.category}</span><span className="rv-sep">·</span><ProvenanceChips obs={obs} />
          <span className="od__step">
            {pos >= 0 ? <em>{t("OBD-03", { i: pos + 1, n: list.length })}</em> : null}
            <span aria-hidden="true">‹</span><button type="button" onClick={() => go(prev)} disabled={!prev} aria-label={t("OBD-28p")}>K</button>
            <button type="button" onClick={() => go(next)} disabled={!next} aria-label={t("OBD-28n")}>J</button><span aria-hidden="true">›</span>
          </span>
        </div>
        <h2 id="od-title" className="od__title">{obs.title.split(": ")[0]}</h2>
        {obs.provenance && obs.provenance.needs_check && obs.provenance.reason ? <p className="prv__why"><strong>{t("PRV-06")}:</strong> {obs.provenance.reason}</p> : null}
        <p className="od__merged">
          <span>{t("OBD-03q", { k: verified, n: obs.refs.length })}</span>
        </p>
        {og ? (
          <p className="od__grade-note">System: {obs.grade.system}. Officer ({og.by?.role_title || ""}, L{og.level}): {og.grade}{obs.grade.provisional ? ", provisional" : og.countersigned ? ", countersigned" : ""}.</p>
        ) : null}

        <div ref={status}>
          {form ? null : <Actions obs={obs} can={can} gated={gated} busy={busy} lens={lens} onAccept={accept} onPropose={propose} onCountersign={countersign} onForm={setForm} />}
          {gated && can.decide && !form ? <p className="od__hint">{t("OBD-24")}</p> : null}
          {form ? <ObservationForm kind={form} obs={obs} review={review} lens={lens} roles={roles} onDone={formDone} onCancel={() => setForm(null)} /> : null}
          <StatusLine obs={obs} roles={roles} canWithdraw={can.decide && obs.status.code !== "to_decide" && obs.status.code !== "issued"} onWithdraw={withdraw} />
          {lens.mode === "read" ? <p className="od__hint">{t("OBD-61")}</p> : null}
        </div>

        <section className="od__ev" aria-labelledby="od-ev">
          <h2 id="od-ev" className="rv-lbl">{t("OBD-04")}</h2>
          {obs.refs.map((r, i) => (
            <div key={r.ref_id} className="od__lv" aria-current={pane && i === srcIndex ? "true" : undefined}>
              <span className="od__lv-l">{r.evidence_label || t("OBD-04v")}</span>
              <span className="od__lv-v" title={r.quote || ""}><Evidence value={r.value || r.quote || ""} /></span>
              <span className="od__lv-s">
                <button type="button" className="source-ref" aria-label={`${shortRef(r.label)}: ${r.aria || r.label}`} title={r.doc_title} onClick={() => setIndex(i)}>{shortRef(r.label)}</button>
              </span>
            </div>
          ))}
        </section>

        <SourceCrop review={review} ref_={obs.refs.find(r => r.kind === "pdf" && r.bbox)} onShown={onShown} />

        <Disclosure head={t("OBD-11", { grade: obs.grade.display })} first={firstSentence(obs.grade.why)}>
          <dl>
            {[["Why", obs.grade.why], ["Size", obs.grade.magnitude], ["Materiality", obs.grade.materiality], ["Consequence", obs.grade.consequence_class],
              ["Would be higher if", obs.grade.would_be_higher], ["Would be lower if", obs.grade.would_be_lower], ["Basis", obs.grade.basis],
              ["Graded for", obs.grade.stage], ["Grading rules", obs.grade.rules]].filter(([, v]) => v).map(([k, v]) => <div key={k} style={{ display: "contents" }}><dt>{k}</dt><dd>{v}</dd></div>)}
          </dl>
          <p className="rv-meta"><SourceRefs refs={distinctRefs(obs.refs, 6)} max={3} short /></p>
        </Disclosure>
        <Disclosure head={t("OBD-09")} first={firstSentence(obs.requirement?.text)}>
          <p>{obs.requirement?.text}</p>
          <p className="rv-meta">Basis: {obs.requirement?.source || "not stated"}{obs.requirement?.status ? ` · ${obs.requirement.status}` : ""}</p>
        </Disclosure>
        <Disclosure head={t("OBD-15")} first={firstSentence(obs.action)}><p>{obs.action}</p></Disclosure>
        <Disclosure head={t("OBD-15d")} first={firstSentence(obs.description)}>
          <p>{obs.description}</p>
          {obs.ai_wording ? <p className="rv-meta">Wording drafted by a language model (Gemini). Grade and evidence are produced by rule-based checks.</p> : null}
          <p className="rv-meta">{obs.evidence_category}</p>
        </Disclosure>
        <Disclosure head={t("OBD-26", { n: decisions.length })}
          first={lastDecision ? `${lastDecision.label} · ${lastDecision.who?.name || ""} · ${lastDecision.at}` : t("OBD-26n")}>
          {history ? (
            decisions.length ? <ol className="od__hist">{decisions.map(e => <li key={e.seq}>{e.sentence}</li>)}</ol> : <p>{t("OBD-26n")}</p>
          ) : <p className="rv-meta" aria-busy="true">Loading the record</p>}
        </Disclosure>
        <p className="od__corridor">
          {obs.chainage ? (
            <><Link to={`/reviews/${review.id}/corridor?ch=${obs.chainage.design_m}`}>{t("OBD-29c", { label: obs.chainage.label })}</Link>{" "}
              <SourceRefs refs={obs.refs.filter(r => r.ref_id === obs.chainage.ref)} /></>
          ) : t("EMP-23")}
        </p>
      </article>

      {pane && ref ? <SourcePane review={review} refs={obs.refs} index={srcIndex} onIndex={setIndex} onShown={onShown}
        onClose={() => { setPane(false); setQuery({ src: null }, { replace: true }); }} /> : null}
    </div>
  );
}

/** The action row for the role's lens (one primary: Accept or Propose accept). */
function Actions({ obs, can, gated, busy, lens, onAccept, onPropose, onCountersign, onForm }) {
  return (
    <div className="od__actions">
      {can.decide ? (
        <>
          <button type="button" className="btn btn-primary" onClick={onAccept} disabled={gated || busy} aria-keyshortcuts="A">{t("OBD-19")} <span className="rv-kbd" aria-hidden="true">A</span></button>
          <button type="button" className="btn rv-btn-quiet" onClick={() => onForm("dismiss")} disabled={gated} aria-keyshortcuts="D">{t("OBD-20")} <span className="rv-kbd" aria-hidden="true">D</span></button>
        </>
      ) : null}
      {can.refer ? <button type="button" className="btn rv-btn-quiet" onClick={() => onForm("refer")} aria-keyshortcuts="R">{t("OBD-21", { level: lens.next_level || "" })} <span className="rv-kbd" aria-hidden="true">R</span></button> : null}
      {can.propose ? (
        <>
          <button type="button" className="btn btn-primary" onClick={onPropose}>{t("OBD-50a")}</button>
          <button type="button" className="btn rv-btn-quiet" onClick={() => onForm("propose_dismiss")}>{t("OBD-50d")}</button>
          <button type="button" className="rv-link" onClick={() => onForm("propose_grade")}>{t("OBD-50g")}</button>
        </>
      ) : null}
      {can.countersign ? <button type="button" className="btn rv-btn-quiet" onClick={onCountersign}>{t("OBD-60")}</button> : null}
      {can.regrade ? <button type="button" className="rv-link" onClick={() => onForm("grade")} aria-keyshortcuts="G">{t("OBD-22")}</button> : null}
      {can.remark ? <button type="button" className="rv-link" onClick={() => onForm("remark")}>{t("OBD-23")}</button> : null}
      {obs.status.code === "issued" ? <span className="rv-meta">Issued to the consultant.</span> : null}
    </div>
  );
}

/** OBD-25 status line: who decided at this level and when; proposal line for the PIU officer's proposal. */
function StatusLine({ obs, roles, canWithdraw, onWithdraw }) {
  const s = obs.status;
  if (s.code === "to_decide" && !s.proposal) return null;
  const p = s.proposal;
  return (
    <p className="od__status" role="status">
      {s.code !== "to_decide" ? <>{s.label}{s.by ? ` by ${s.by.name}, ${s.by.role_title}` : ""}{s.at ? `, ${s.at}` : ""}.{s.why?.reason_code ? ` Reason: ${s.why.reason_label || reasonLabel(roles, s.why.reason_code) || s.why.reason_code}${s.why.reason_text ? ` - "${s.why.reason_text}"` : ""}.` : ""} </> : null}
      {p ? <>Proposed {p.after?.decision || `grade ${p.after?.grade}`} by {p.by?.name}, {p.at}. </> : null}
      {canWithdraw ? <button type="button" className="rv-link" onClick={onWithdraw}>Withdraw decision</button> : null}
    </p>
  );
}
