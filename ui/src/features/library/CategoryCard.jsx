/**
 * @module   features/library/CategoryCard
 * @layer    ui
 * @stability stable
 *
 * One supporting-document category in the Library: title and hint, a drop zone, the documents already
 * uploaded (with extraction stats, observation count and delete), and the section's "Recent analyses".
 *
 * Accepted types come from the server (app/uploads.js). Props: category {id,label,hint}, run, files (support items), busy,
 * onUpload(files), onDelete(docId), readOnly (saved showcase analyses: no uploads or deletes).
 */
import { Button, Card, Chip, Icon } from "../../app/ui";
import RecentAnalyses from "../../app/RecentAnalyses";
import { DropZone } from "../../pages/home/Upload";

/** History kind used for each category's Recent analyses. */
export const HISTORY_KIND = { reports: "reports", schedules: "schedules", drawings: "drawings", boq: "boq", alignment: "alignment", other: "other" };

/** One uploaded document row. */
function DocCard({ s, run, onDelete, disabled }) {
  const found = run.cross ? run.findings.filter(f => (f.evidence || []).some(e => e.docid === s.id)).length : null;
  return <li className="lib-doc">
    <Icon name="file" />
    <div className="lib-doc-body">
      <strong title={s.name}>{s.name}</strong>
      <span className="tiny muted">{`${s.npages || "?"} pages · ${s.tables ?? 0} tables · ${s.facts ?? 0} parameters · ${s.structures ?? 0} structure rows`}{found != null ? ` · ${found} observations` : ""}</span>
    </div>
    <Button variant="ghost" size="sm" iconOnly icon="close" label={`Delete ${s.name}`} disabled={disabled} onClick={() => onDelete(s.id)} />
  </li>;
}

/** @param {{category:{id:string,label:string,hint:string}, run:object, files:object[], busy:boolean, onUpload:Function, onDelete:Function}} props */
export default function CategoryCard({ category, run, files, busy, onUpload, onDelete, readOnly }) {
  return <Card className="lib-cat" aria-labelledby={`cat-${category.id}`}>
    <h2 className="h-card" id={`cat-${category.id}`}><Icon name="layers" /> {category.label}{files.length > 0 && <Chip tone="ok" icon="check">{files.length}</Chip>}</h2>
    <p className="small muted lib-hint">{category.hint}</p>
    <DropZone id={`drop-${category.id}`} label={`Add to ${category.label}`} slot="support" disabled={readOnly} hint={readOnly ? "Saved analyses are read only - make your copy to add documents" : undefined}
      onFiles={fs => !busy && onUpload(fs)} />
    {files.length > 0 && <ul className="lib-docs" aria-label={`${category.label}: uploaded documents`}>
      {files.map(s => <DocCard key={s.id} s={s} run={run} onDelete={onDelete} disabled={busy || readOnly} />)}</ul>}
    <RecentAnalyses kind={HISTORY_KIND[category.id] || "support"} limit={2} emptyText="No saved analyses for this type yet." />
  </Card>;
}
