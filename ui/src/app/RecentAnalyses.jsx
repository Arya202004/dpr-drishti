/**
 * @module   app/RecentAnalyses
 * @layer    ui
 * @stability stable
 *
 * "Recent analyses" list for an upload section: one click reopens a saved result (no re-upload, no new
 * LLM call). Reusable by Home and the Library sections.
 *
 * Backend contract: GET /api/history?kind=dpr|schedules|support|drawings|boq|alignment&limit=N returns either
 * an array or `{items:[...]}` of `{id|run_id, title, created, who, verdict, counts:{Critical,Major,...},
 * ai_used:boolean, ai_state_at_run, pinned, showcase}`. A 404, an error or an empty list renders a calm
 * empty state - never an error.
 *
 * Props: kind (string), limit (default 4), onOpen(item) (default: navigate to /review/:id), emptyText.
 */
import { useId } from "react";
import { useApi } from "./api";
import { navigate } from "./router";
import { Chip, Icon, Skeleton } from "./ui";

/** Normalise the history payload to an array. */
const toList = d => Array.isArray(d) ? d : Array.isArray(d?.items) ? d.items : [];

/** @param {{kind:string, limit?:number, onOpen?:(item:object)=>void, emptyText?:string}} props */
export default function RecentAnalyses({ kind, limit = 4, onOpen, emptyText = "Nothing analysed yet." }) {
  const { data, loading } = useApi(`/api/history?kind=${encodeURIComponent(kind)}&limit=${limit}`);
  const items = toList(data).slice(0, limit);
  const hid = useId();
  const open = it => (onOpen ? onOpen(it) : navigate(`/review/${it.run_id || it.id}`));
  return <section className="recent" aria-labelledby={hid}>
    <div id={hid} className="tiny muted" style={{ fontWeight: 700, letterSpacing: ".03em" }}>Recent analyses<span className="sr-only"> for {kind}</span></div>
    {loading && <><Skeleton h={44} style={{ marginTop: 6 }} /><Skeleton h={44} style={{ marginTop: 6 }} /></>}
    {!loading && items.length === 0 && <div className="small muted" style={{ marginTop: 6 }}>{emptyText}</div>}
    {items.map(it => <button key={it.run_id || it.id} type="button" className="recent-item" onClick={() => open(it)}>
      <Icon name={it.showcase ? "pin" : "file"} />
      <span className="ttl">{it.title || it.name || it.id}</span>
      {it.showcase && <Chip tone="accent">Saved analysis</Chip>}
      <Chip tone={it.ai_used ? "ok" : "neutral"} icon={it.ai_used ? "sparkles" : "cpu"}>{it.ai_used ? "AI used" : "Rules only"}</Chip>
      {(it.created || it.date) && <span className="tiny muted hide-sm">{it.created || it.date}</span>}
    </button>)}
  </section>;
}
