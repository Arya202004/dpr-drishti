/**
 * @module   pages/Standards
 * @layer    ui
 * @stability stable
 *
 * Standards page, route `/standards[?run=<id>]`. Optional IRC / MoRTH requirement packs: download the Excel
 * template, upload a filled template (or a source PDF/DOCX that yields candidate rules), enable or disable
 * packs and approve individual rules. Enabled packs apply to every analysis. With `?run=` a banner offers
 * "Re-verify DPR now" (POST /api/runs/:id/reverify) and returns to the review.
 *
 * Source: /api/library (GET, POST multipart `file`, PATCH :id, DELETE :id), /api/library/template.xlsx.
 */
import { useCallback, useState } from "react";
import { api, pollJob, useApi } from "../app/api";
import { navigate } from "../app/router";
import { Button, Callout, Card, Icon, Skeleton, useToast } from "../app/ui";
import PackList from "../features/library/PackList";
import { DropZone } from "./home/Upload";
import "../features/review/review.css";
import "../features/library/library.css";

const HOW = [
  ["Template rows", "are enforced as soon as the pack is enabled."],
  ["PDF uploads", "only yield candidate rules; nothing is enforced until an officer switches it on."],
  ["Findings", "cite the pack, code, edition and clause and are tagged officer-supplied."],
  ["Code editions", "in a pack extend the edition catalogue."],
  ["Packs", "are applied to every review while enabled."],
];

/** @param {{route:{path:string}}} props */
export default function StandardsPage({ route }) {
  const runId = new URLSearchParams((route.path.split("?")[1]) || "").get("run");
  const { data, loading, reload } = useApi("/api/library");
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState("");
  const toast = useToast();
  const packs = Array.isArray(data) ? data : [];

  const upload = useCallback(async files => {
    if (!files.length) return;
    const form = new FormData();
    form.append("file", files[0]);
    setBusy("Importing…"); setMsg(null);
    const r = await api.post("/api/library", form, true).catch(e => ({ error: String(e.message || e) }));
    setBusy("");
    setMsg(r.error ? { tone: "error", text: r.error } : { tone: "info", text: `${r.name}: ${r.rules.length} rules imported. ${(r.warnings || []).join(" ")}` });
    reload();
  }, [reload]);
  const patch = useCallback(async (id, body) => { const r = await api.patch("/api/library/" + id, body); if (r.error) toast(r.error, { tone: "error" }); reload(); }, [reload, toast]);
  const remove = useCallback(async id => { await api.del("/api/library/" + id); reload(); }, [reload]);

  const reverify = async () => {
    setBusy("Re-verifying the DPR with your requirements…");
    const r = await api.post(`/api/runs/${runId}/reverify`);
    const j = r.job ? await pollJob(r.job) : r;
    setBusy("");
    if (j.error) toast(j.error, { tone: "error" }); else navigate(`/review/${runId}`);
  };

  return <div className="page lib">
    <header>
      <h1 style={{ fontSize: "clamp(22px,3.4vw,30px)" }}><Icon name="book" /> IRC / MoRTH rule templates</h1>
      <p className="muted">Optional: verify a DPR against additional IRC / MoRTH documents. Enabled packs are applied on top of every analysis.</p>
    </header>
    {runId && <Callout tone="info" icon="bell"><div className="row"><span style={{ flex: 1, minWidth: 220 }}>Download the template, fill in the requirements from your IRC / MoRTH document, upload it below, then re-verify the DPR you were reviewing.</span>
      <Button size="sm" loading={!!busy && busy.startsWith("Re-")} onClick={reverify}>Re-verify DPR now</Button>
      <Button size="sm" variant="secondary" onClick={() => navigate(`/review/${runId}`)}>Back to review</Button></div></Callout>}
    <div className="std-grid">
      <Card>
        <h2 className="h-card">1 · Download the template</h2>
        <p className="small muted">Fill one row per code edition and one row per checkable requirement (code, clause, parameter, operator, value, unit, severity). Dropdowns guide each column; a ParameterKeys sheet lists what can be checked.</p>
        <Button icon="download" href="/api/library/template.xlsx">Standards Pack Template (.xlsx)</Button>
        <h2 className="h-card" style={{ marginTop: 24 }}>2 · Upload</h2>
        <DropZone id="drop-pack" label="Filled template (.xlsx/.csv) or an IRC/MoRTH PDF" accept=".xlsx,.csv,.pdf,.docx" hint="One file at a time" onFiles={upload} />
        <div className="small" role="status" aria-live="polite" style={{ marginTop: 8 }}>{busy && !busy.startsWith("Re-") && busy}</div>
        {msg && <Callout tone={msg.tone}>{msg.text}</Callout>}
      </Card>
      <Card>
        <h2 className="h-card"><Icon name="shield" /> How it is used</h2>
        <ul className="std-list small">{HOW.map(([b, t]) => <li key={b}><strong>{b}</strong> {t}</li>)}</ul>
      </Card>
    </div>
    <Card><h2 className="h-card">Packs</h2>{loading && !data ? <Skeleton h={60} /> : <PackList packs={packs} onPatch={patch} onDelete={remove} />}</Card>
  </div>;
}
