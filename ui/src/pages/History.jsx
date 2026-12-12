/**
 * @module   pages/History
 * @layer    ui
 * @stability stable
 *
 * History page, route `/history`: every saved analysis (newest first, pinned showcase runs first) with the
 * verdict, date, counts, "AI used / Rules only" and "Saved analysis" badges. Open reopens the stored result
 * (no re-analysis, no language-model call). Delete asks for confirmation and is hidden for pinned runs.
 *
 * Source: GET /api/history?kind=all&limit=100, DELETE /api/runs/:id (when the server supports it).
 */
import { useMemo, useState } from "react";
import { api, useApi } from "../app/api";
import { navigate } from "../app/router";
import { Button, Callout, EmptyState, Icon, Modal, Skeleton, useToast } from "../app/ui";
import HistoryCard from "../features/library/HistoryCard";
import "../features/review/review.css";
import "../features/library/library.css";

/** @param {object} props route unused. */
export default function HistoryPage() {
  const { data, loading, error, reload } = useApi("/api/history?kind=all&limit=100");
  const [q, setQ] = useState("");
  const [toDelete, setToDelete] = useState(null);
  const toast = useToast();
  const items = useMemo(() => {
    const all = Array.isArray(data) ? data : data?.items || [];
    const needle = q.trim().toLowerCase();
    return needle ? all.filter(i => `${i.title} ${i.who || ""} ${i.created}`.toLowerCase().includes(needle)) : all;
  }, [data, q]);

  const confirmDelete = async () => {
    const item = toDelete;
    setToDelete(null);
    const r = await api.del(`/api/runs/${item.run_id || item.id}`);
    if (r.error) toast(r.__status === 404 || r.__status === 405 ? "Deleting saved analyses is not available on this server." : r.error, { tone: "error" });
    else { toast("Analysis deleted.", { tone: "ok" }); reload(); }
  };

  return <div className="page lib">
    <header>
      <h1 style={{ fontSize: "clamp(22px,3.4vw,30px)" }}><Icon name="history" /> Saved analyses</h1>
      <p className="muted">Every completed review is kept so it can be reopened without uploading again or using the AI quota. You see the saved samples (read only for everyone) and your own analyses; nobody else's.</p>
    </header>
    <div className="row"><input className="input" style={{ maxWidth: 360 }} type="search" aria-label="Search saved analyses" placeholder="Search by title, date or officer…" value={q} onChange={e => setQ(e.target.value)} />
      <span className="small muted tnum" aria-live="polite">{`${items.length} analyses`}</span></div>
    {error && <Callout tone="error">{error}</Callout>}
    {loading && !data && <div className="hist-grid">{[0, 1, 2].map(i => <Skeleton key={i} h={190} />)}</div>}
    {!loading && !error && items.length === 0 && <EmptyState icon="history" title="No saved analyses yet" action={<Button href="#/">Analyse a DPR</Button>}>Completed reviews will appear here.</EmptyState>}
    <div className="hist-grid">{items.map((it, i) => <HistoryCard key={it.run_id || it.id} item={it} index={i} onOpen={x => navigate(`/review/${x.run_id || x.id}`)} onDelete={setToDelete} />)}</div>
    <Modal open={!!toDelete} onClose={() => setToDelete(null)} title="Delete this analysis?"
      footer={<><Button variant="ghost" onClick={() => setToDelete(null)}>Cancel</Button><Button variant="danger" onClick={confirmDelete}>Delete permanently</Button></>}>
      <p>{toDelete?.title}</p><p className="small muted">This removes the saved result and its officer decisions from the server. It cannot be undone.</p>
    </Modal>
  </div>;
}
