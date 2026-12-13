/**
 * @module   app/components/Icon
 * @layer    ui
 * @stability stable
 *
 * The one icon set (inline SVG, 1.5 px stroke, 16 px default). Icons carry meaning only and always sit beside text
 * (DESIGN_RESEARCH 6.2). Grade shapes are distinct so the grade reads in greyscale: Critical diamond, Major triangle,
 * Minor circle, Advisory dash.
 *
 *   <Icon name="critical|major|minor|advisory|check|differs|one|dash|doc|close|search|sort|sortUp|sortDown|chevron|
 *               warn|info|clock|lock|eye|arrow|next|prev|upload|circle" size={16} />
 */
const P = {
  critical: <path d="M8 1.5 14.5 8 8 14.5 1.5 8Z" fill="currentColor" />,
  major: <path d="M8 2 14.5 13.5H1.5Z" fill="currentColor" />,
  minor: <circle cx="8" cy="8" r="5.5" fill="currentColor" />,
  advisory: <path d="M3 8h10" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />,
  check: <path d="M3 8.5 6.5 12 13 4.5" stroke="currentColor" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />,
  differs: <path d="M3 6h10M3 10h10M10 3 6 13" stroke="currentColor" strokeWidth="1.6" fill="none" strokeLinecap="round" />,
  one: <text x="8" y="12" textAnchor="middle" fontSize="11" fontWeight="600" fill="currentColor">1</text>,
  dash: <path d="M4 8h8" stroke="currentColor" strokeWidth="1.6" />,
  doc: <path d="M4 1.5h5.5L12.5 4.5v10h-8.5Z M9.5 1.5v3h3 M6 8h4.5 M6 10.5h4.5" stroke="currentColor" strokeWidth="1.3" fill="none" />,
  close: <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />,
  search: <path d="M7 12A5 5 0 1 0 7 2a5 5 0 0 0 0 10Zm3.6-1.4L14 14" stroke="currentColor" strokeWidth="1.5" fill="none" />,
  sort: <path d="M5 6 8 3l3 3M5 10l3 3 3-3" stroke="currentColor" strokeWidth="1.4" fill="none" />,
  sortUp: <path d="M5 9 8 6l3 3" stroke="currentColor" strokeWidth="1.6" fill="none" />,
  sortDown: <path d="M5 7l3 3 3-3" stroke="currentColor" strokeWidth="1.6" fill="none" />,
  chevron: <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.6" fill="none" />,
  warn: <path d="M8 2 14.5 13.5H1.5Z M8 6.5v3.2 M8 11.4v.1" stroke="currentColor" strokeWidth="1.4" fill="none" strokeLinejoin="round" />,
  info: <path d="M8 14.5A6.5 6.5 0 1 0 8 1.5a6.5 6.5 0 0 0 0 13ZM8 7v4.5M8 4.6v.1" stroke="currentColor" strokeWidth="1.4" fill="none" />,
  clock: <path d="M8 14.5A6.5 6.5 0 1 0 8 1.5a6.5 6.5 0 0 0 0 13ZM8 4.5V8l2.5 1.5" stroke="currentColor" strokeWidth="1.4" fill="none" />,
  eye: <path d="M1 8c2-3.5 4.5-4.5 7-4.5S13 4.5 15 8c-2 3.5-4.5 4.5-7 4.5S3 11.5 1 8Z M8 10.2a2.2 2.2 0 1 0 0-4.4 2.2 2.2 0 0 0 0 4.4Z" stroke="currentColor" strokeWidth="1.4" fill="none" />,
  arrow: <path d="M2 8h11M9 4l4 4-4 4" stroke="currentColor" strokeWidth="1.4" fill="none" strokeLinecap="round" strokeLinejoin="round" />,
  next: <path d="M6 3.5 10.5 8 6 12.5" stroke="currentColor" strokeWidth="1.6" fill="none" strokeLinecap="round" strokeLinejoin="round" />,
  prev: <path d="M10 3.5 5.5 8 10 12.5" stroke="currentColor" strokeWidth="1.6" fill="none" strokeLinecap="round" strokeLinejoin="round" />,
  upload: <path d="M8 11V2.5M4.5 6 8 2.5 11.5 6M2.5 10.5v3h11v-3" stroke="currentColor" strokeWidth="1.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />,
  circle: <circle cx="8" cy="8" r="5.5" stroke="currentColor" strokeWidth="1.4" fill="none" />,
  lock: <path d="M4 7.5h8v6.5H4Z M5.8 7.5V5.2a2.2 2.2 0 0 1 4.4 0v2.3" stroke="currentColor" strokeWidth="1.4" fill="none" />,
};

export default function Icon({ name, size = 16, title, className }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" aria-hidden={title ? undefined : "true"} role={title ? "img" : undefined} className={className} focusable="false">
      {title ? <title>{title}</title> : null}
      {P[name] || null}
    </svg>
  );
}
