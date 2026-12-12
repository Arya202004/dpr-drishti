/**
 * @module   features/library/HistoryCard
 * @layer    ui
 * @stability stable
 *
 * One saved analysis on the History page: title, verdict chip, date, who ran it, severity counts, whether AI
 * was used, a "Saved analysis" badge for pinned showcase runs, and Open / Delete. Opening a saved analysis
 * never re-runs the analysis or calls the language model.
 *
 * Saved (read-only) analyses offer "Make my copy" instead of Delete. Props: item (GET /api/history item), index (stagger
 * delay), onOpen(item), onDelete(item).
 */
import { Button, Card, Chip, Icon, SeverityChip } from "../../app/ui";
import { navigate } from "../../app/router";
import { cloneRun } from "../../app/api";
import { useToast } from "../../app/ui";
import { SEVERITIES, VERDICT_STYLE } from "../review/shared";

/** @param {{item:object, index:number, onOpen:Function, onDelete:Function}} props */
export default function HistoryCard({ item, index, onOpen, onDelete }) {
  const toast = useToast();
  const copy = async () => {
    const r = await cloneRun(item.run_id || item.id).catch(() => ({ error: "Could not reach the server. Please try again." }));
    if (r.error) toast(r.error, { tone: "error" }); else { toast("Your copy is ready.", { tone: "ok" }); navigate(`/review/${r.run_id}`); }
  };
  const style = VERDICT_STYLE[item.verdict];
  const counts = item.counts || {};
  const locked = item.pinned || item.showcase;
  return <Card className="hist-card" style={{ "--c": style?.color, animationDelay: Math.min(index, 12) * 40 + "ms" }}>
    <div className="row">
      {style ? <Chip tone={style.tone} icon={style.icon}>{item.verdict_label || item.verdict}</Chip> : <Chip>In progress</Chip>}
      {item.showcase && <Chip tone="accent" icon="pin">Saved analysis</Chip>}
      <Chip tone={item.ai_used ? "ok" : ""} icon={item.ai_used ? "sparkles" : "cpu"}>{item.ai_used ? "AI used" : "Rules only"}</Chip>
    </div>
    <h2 className="h-card">{item.title}</h2>
    <div className="small muted"><Icon name="clock" size={14} /> {item.created}{item.who ? ` · ${item.who}` : ""}{item.total != null ? ` · ${item.total} observations` : ""}</div>
    <div className="hist-counts">{SEVERITIES.filter(s => counts[s]).map(s => <SeverityChip key={s} sev={s} count={counts[s]} />)}</div>
    <div className="hist-actions">
      <Button size="sm" icon="eye" onClick={() => onOpen(item)}>Open</Button>
      {locked ? <Button size="sm" variant="secondary" icon="copy" onClick={copy}>Make my copy</Button>
        : <Button size="sm" variant="ghost" icon="close" onClick={() => onDelete(item)}>Delete</Button>}
    </div>
  </Card>;
}
