/**
 * @module   pages/SignIn
 * @layer    ui
 * @stability stable
 *
 * Sign-in (COPY_DECK B1). One form: Name, Role (grouped by level, NHAI titles from GET /api/v2/roles), one primary
 * button. The demonstration nature is stated (SGN-08): no password is checked. "Sign in as an evaluator" opens
 * evaluator mode; the server creates the evaluator's own copy of the NH-753B sample (Q-17).
 */
import { useEffect, useState } from "react";
import { api } from "../app/api";
import { Alert, Button, Link } from "../app/components";
import { t, useLang, setLang } from "../app/i18n";
import { navigate } from "../app/router";
import { signIn, signInEvaluator } from "../app/session";

export default function SignIn() {
  const lang = useLang();
  const [cat, setCat] = useState(null);
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => { document.title = `${t("SGN-02")} - DPR Drishti`; api.get("/api/v2/roles").then(setCat).catch(() => setCat({ levels: [], roles: [] })); }, [lang]);

  const submit = async e => {
    e.preventDefault();
    const er = {};
    if (!name.trim()) er.name = t("ERR-01");
    if (!role) er.role = t("ERR-02");
    setErrors(er);
    if (Object.keys(er).length) return;
    setBusy(true);
    try { await signIn(role, name.trim()); navigate("/reviews", { replace: true }); }
    catch (x) { setErrors({ form: x.message }); }
    finally { setBusy(false); }
  };
  const evaluator = async () => {
    setBusy(true);
    try { await signInEvaluator(); navigate("/reviews", { replace: true }); }
    catch (x) { setErrors({ form: x.message }); setBusy(false); }
  };

  const roles = cat ? cat.roles.filter(r => ["officer", "external", "reserved", "admin"].includes(r.kind)) : [];
  const groups = cat ? [...cat.levels.map(l => ({ label: l.label, items: roles.filter(r => r.level === l.n) })), { label: "Other", items: roles.filter(r => !r.level) }] : [];
  return (
    <>
      <header className="navbar">
        <span className="navbar-brand"><img src="/favicon.svg" width="22" height="22" alt="" />{t("NAV-01")}</span>
        <span className="ink-2" style={{ alignSelf: "center", fontSize: "var(--fs-14)" }}>{t("SGN-01").replace(/^.*? - /, "")}</span>
        <div className="navbar-utility">
          <button type="button" className="btn btn-link" lang={lang === "en" ? "hi" : "en"} onClick={() => setLang(lang === "en" ? "hi" : "en")}>{t("NAV-08")}</button>
        </div>
      </header>
      <main id="main" className="container" style={{ maxWidth: 520 }}>
        <h1 style={{ fontSize: "var(--fs-32)" }}>{t("SGN-02")}</h1>
        <form className="section stack" onSubmit={submit} noValidate>
          {errors.form ? <Alert kind="danger">{errors.form}</Alert> : null}
          <div>
            <label className="form-label" htmlFor="sg-name">{t("SGN-03")}</label>
            <input id="sg-name" className="form-control" value={name} onChange={e => setName(e.target.value)} autoComplete="name" aria-invalid={errors.name ? "true" : undefined} aria-describedby="sg-name-h" />
            <div className="form-text" id="sg-name-h">{t("SGN-03h")}</div>
            {errors.name ? <div className="invalid-feedback">{errors.name}</div> : null}
          </div>
          <div>
            <label className="form-label" htmlFor="sg-role">{t("SGN-04")}</label>
            <select id="sg-role" className="form-select" value={role} onChange={e => setRole(e.target.value)} aria-invalid={errors.role ? "true" : undefined} aria-describedby="sg-role-h">
              <option value="">-</option>
              {groups.map(g => g.items.length ? (
                <optgroup key={g.label} label={g.label}>
                  {g.items.map(r => <option key={r.id} value={r.id}>{r.designation}</option>)}
                </optgroup>
              ) : null)}
            </select>
            <div className="form-text" id="sg-role-h">{t("SGN-05")}</div>
            {errors.role ? <div className="invalid-feedback">{errors.role}</div> : null}
          </div>
          <div><Button variant="primary" type="submit" disabled={busy}>{t("SGN-02")}</Button></div>
          <p className="form-text">{t("SGN-08")}</p>
        </form>
        <p style={{ marginTop: "var(--s-4)" }}><button type="button" className="btn btn-link" onClick={evaluator} disabled={busy}>{t("SGN-09")}</button></p>
        <p className="small muted"><Link to="/help">{t("SGN-10")}</Link></p>
      </main>
    </>
  );
}
