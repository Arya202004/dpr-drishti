/**
 * @module   app/components/Table
 * @layer    ui
 * @stability stable
 *
 * Data table (DESIGN_RESEARCH 7.2): caption with count, sticky header, 32 / 40 px rows, right-aligned numbers with
 * tabular figures, sortable columns (only the sorted column shows its arrow), optional row selection with a bulk bar
 * that replaces the toolbar, keyboard up/down to move the selected row, Esc clears the selection. Sorting reorders
 * rows with a short FLIP glide (app/motion.js), skipped under reduced motion.
 *
 *   <Table
 *     caption="Reviews with you - 3, sorted by due date"
 *     columns={[{id, label, num?, sort?: (row) => value, render?: (row) => node, width?}]}
 *     rows={[...]} rowKey={r => r.id}
 *     dense                                  // 32 px rows (default 40)
 *     defaultSort={{id: "due", dir: "asc"}}
 *     onRowClick={row => ...}                // row opens its record
 *     selectedKey={key}                      // highlighted row (inspector selection)
 *     selectable bulkActions={sel => <Button .../>}   // tri-state header checkbox + bulk bar
 *     empty={<EmptyState .../>} loading
 *     rowHeight={56}                         // fixed row height in px: lists over 100 rows render only the visible slice
 *     stepRows                               // J / K and Up / Down move a highlighted row; Enter opens it (desk lists)
 *   />
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Icon from "./Icon";
import { Skeleton } from "./basic";
import { reorder } from "../motion";
import { onRowStep } from "../useKeys";
import { useWindowed } from "../useWindowed";

export default function Table({ caption, columns, rows, rowKey = r => r.id, dense = false, defaultSort, onRowClick, selectedKey, selectable = false, bulkActions, empty, loading, maxHeight, rowHeight, stepRows = false }) {
  const [sort, setSort] = useState(defaultSort || null);
  const [sel, setSel] = useState(() => new Set());
  const body = useRef(null);
  const [active, setActive] = useState(null);

  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find(c => c.id === sort.id);
    if (!col || !col.sort) return rows;
    const out = [...rows].sort((a, b) => {
      const x = col.sort(a), y = col.sort(b);
      if (x == null && y == null) return 0;
      if (x == null) return 1;
      if (y == null) return -1;
      return x < y ? -1 : x > y ? 1 : 0;
    });
    return sort.dir === "desc" ? out.reverse() : out;
  }, [rows, sort, columns]);

  const win = useWindowed({ count: sorted.length, rowHeight: rowHeight || 40, scroller: useCallback(() => window, []), anchor: useCallback(() => body.current, []), threshold: rowHeight ? 100 : Infinity });
  const shown = sorted.slice(win.start, win.end);

  const activeIndex = active == null ? -1 : sorted.findIndex(r => rowKey(r) === active);
  const step = useCallback(d => {
    if (!sorted.length) return;
    const i = Math.max(0, Math.min(sorted.length - 1, activeIndex < 0 ? (d > 0 ? 0 : sorted.length - 1) : activeIndex + d));
    const k = rowKey(sorted[i]);
    setActive(k);
    requestAnimationFrame(() => {
      const el = body.current && Array.from(body.current.children).find(c => c.dataset.key === String(k));
      if (el) el.focus({ preventScroll: false });
      else if (rowHeight) window.scrollTo({ top: (body.current ? body.current.getBoundingClientRect().top + window.scrollY : 0) + i * rowHeight - 120 });
    });
  }, [sorted, activeIndex, rowKey, rowHeight]);
  useEffect(() => (stepRows ? onRowStep(step) : undefined), [stepRows, step]);

  const toggleSort = id => reorder(body.current, () => setSort(s => (s && s.id === id ? { id, dir: s.dir === "asc" ? "desc" : "asc" } : { id, dir: "asc" })));
  const keys = sorted.map(rowKey);
  const all = selectable && keys.length > 0 && keys.every(k => sel.has(k));
  const some = selectable && keys.some(k => sel.has(k));
  const toggle = k => setSel(s => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n; });

  const onKey = e => {
    if (!onRowClick || !sorted.length) return;
    if (stepRows) {
      if (e.key === "ArrowDown") { e.preventDefault(); step(1); }
      if (e.key === "ArrowUp") { e.preventDefault(); step(-1); }
      return;
    }
    const i = keys.indexOf(selectedKey);
    if (e.key === "ArrowDown" && i < keys.length - 1) { e.preventDefault(); onRowClick(sorted[i + 1], { replace: true }); }
    if (e.key === "ArrowUp" && i > 0) { e.preventDefault(); onRowClick(sorted[i - 1], { replace: true }); }
    if (e.key === "Escape" && sel.size) setSel(new Set());
  };

  return (
    <div>
      {selectable && sel.size > 0 ? (
        <div className="bulk-bar" role="region" aria-label="Selected rows">
          <strong>{sel.size} selected</strong>
          {bulkActions ? bulkActions([...sel], () => setSel(new Set())) : null}
          <button type="button" className="btn btn-link" onClick={() => setSel(new Set())}>Cancel selection (Esc)</button>
        </div>
      ) : null}
      <div className="table-wrap" style={maxHeight ? { "--table-max": maxHeight } : undefined} onKeyDown={onKey}
        {...(!onRowClick && typeof caption === "string" ? { tabIndex: 0, role: "region", "aria-label": caption } : {})}>
        <table className={`table${dense ? " compact" : ""}`} aria-busy={loading ? "true" : undefined}>
          {caption ? <caption>{caption}</caption> : null}
          <thead>
            <tr>
              {selectable ? (
                <th className="select" scope="col">
                  <input type="checkbox" aria-label="Select all rows" checked={all} ref={el => { if (el) el.indeterminate = some && !all; }} onChange={() => setSel(all ? new Set() : new Set(keys))} />
                </th>
              ) : null}
              {columns.map(c => {
                const active = sort && sort.id === c.id;
                return (
                  <th key={c.id} scope="col" className={c.num ? "num" : undefined} style={c.width ? { width: c.width } : undefined}
                    aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : undefined}>
                    {c.sort ? (
                      <button type="button" className="sort" onClick={() => toggleSort(c.id)}>
                        {c.label}{active ? <Icon name={sort.dir === "asc" ? "sortUp" : "sortDown"} size={12} /> : null}
                      </button>
                    ) : c.label}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody ref={body}>
            {win.before ? <tr aria-hidden="true" className="table__spacer" style={{ height: win.before }}><td colSpan={columns.length + (selectable ? 1 : 0)} /></tr> : null}
            {loading
              ? [0, 1, 2, 3, 4].map(i => <tr key={i}>{(selectable ? [{ id: "_s" }, ...columns] : columns).map(c => <td key={c.id}><Skeleton h={12} /></td>)}</tr>)
              : shown.map(r => {
                  const k = rowKey(r);
                  return (
                    <tr key={k} data-key={k} aria-selected={k === selectedKey || k === active ? "true" : undefined} className={onRowClick ? "clickable" : undefined}
                      tabIndex={onRowClick ? 0 : undefined} onClick={onRowClick ? () => onRowClick(r) : undefined}
                      onKeyDown={onRowClick ? e => { if (e.key === "Enter") onRowClick(r); } : undefined}>
                      {selectable ? (
                        <td className="select" onClick={e => e.stopPropagation()}>
                          <input type="checkbox" aria-label={`Select ${k}`} checked={sel.has(k)} onChange={() => toggle(k)} />
                        </td>
                      ) : null}
                      {columns.map(c => <td key={c.id} className={c.num ? "num" : undefined}>{c.render ? c.render(r) : r[c.id]}</td>)}
                    </tr>
                  );
                })}
            {win.after ? <tr aria-hidden="true" className="table__spacer" style={{ height: win.after }}><td colSpan={columns.length + (selectable ? 1 : 0)} /></tr> : null}
          </tbody>
        </table>
        {!loading && !sorted.length && empty ? empty : null}
      </div>
    </div>
  );
}
