/**
 * @module   app/components/Segmented
 * @layer    ui
 * @stability stable
 *
 * Segmented buttons: one choice among a few views of the same thing (COR-05 views, REG section switch, base map).
 * Not tabs: the choice changes what is drawn, not the page. Role "radiogroup" with roving focus (arrow keys).
 *
 *   <Segmented label="View" items={[{id, label, count?, title?}]} value="map" onChange={(id, {replace}) => ...}
 *              size="sm" />
 */

/**
 * @param {{label: string, items: {id: string, label: any, count?: number, title?: string}[], value: string,
 *          onChange: (id: string, opts?: {replace: boolean}) => void, size?: "sm"}} props
 *   `onChange` gets `{replace: true}` for arrow-key moves (history is not pushed for each step).
 */
export default function Segmented({ label, items, value, onChange, size }) {
  const onKey = e => {
    const i = items.findIndex(it => it.id === value);
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const next = items[(i + d + items.length) % items.length];
    onChange(next.id, { replace: true });
    requestAnimationFrame(() => e.currentTarget.querySelector(`[data-id="${CSS.escape(next.id)}"]`)?.focus());
  };
  return (
    <div className={`seg${size === "sm" ? " seg--sm" : ""}`} role="radiogroup" aria-label={label} onKeyDown={onKey}>
      {items.map(it => (
        <button key={it.id} type="button" role="radio" data-id={it.id} aria-checked={it.id === value} tabIndex={it.id === value ? 0 : -1}
          title={it.title} onClick={() => onChange(it.id)}>
          {it.label}{it.count != null ? <b className="seg__n">{it.count}</b> : null}
        </button>
      ))}
    </div>
  );
}
