/**
 * @module   app/format
 * @layer    ui
 * @stability stable
 *
 * Officer formats (COPY_DECK A3). Every number, amount, chainage and date on screen goes through these helpers; the
 * server has the same rules in server/fmt.py.
 *
 *   indian(1234567.8, 2)      -> "12,34,567.80"            (FMT-06..09: Indian grouping, never Western)
 *   rupees(12526832365)       -> "Rs 1,252.68 crore"       (FMT-06; under 1 crore -> "Rs 40.00 lakh", FMT-07)
 *   crore(790.08)             -> "Rs 790.08 crore"
 *   rupeesExact(7901523821)   -> "Rs 7,90,15,23,821"       (FMT-09)
 *   chainage(162950)          -> "Km 162+950"              (FMT-01; existing: "Km 162+840 (existing)", FMT-02)
 *   chainageShort(119999.6)   -> "120+000"                 (dense cells; the accessible name uses chainage())
 *   chainageRange(a, b)       -> "Km 116+670 to Km 172+900" (FMT-03: "to", never a hyphen)
 *   metres(15)                -> "15 m"; length(56230)    -> "56.230 km"; length(640) -> "640 m" (FMT-04/05)
 *   date("2026-12-13T08:35:00Z")     -> "13 Dec 2026"            (FMT-13, IST calendar day)
 *   dateTime("2026-12-13T08:35:00Z") -> "13 Dec 2026, 14:05 IST" (FMT-14)
 *   dayOf(4, 30)              -> "Day 4 of 30"            (FMT-16)
 *   plural(2, "observation")  -> "2 observations"         (TON-10: never "(s)")
 *   parseChainage("131+300" | "131.3" | "131300") -> 131300 | null (ERR-21 formats)
 */

const IST_OFFSET_MIN = 330;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTHS_HI = ["जन.", "फ़र.", "मार्च", "अप्रै.", "मई", "जून", "जुला.", "अग.", "सित.", "अक्टू.", "नव.", "दिस."];

/** Indian digit grouping with fixed decimals. */
export function indian(n, decimals = 0) {
  if (n == null || Number.isNaN(Number(n))) return "";
  return new Intl.NumberFormat("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(Number(n));
}

/** Money in rupees as "Rs n crore" (>= 1 crore) or "Rs n lakh". */
export function rupees(amount) {
  if (amount == null) return "";
  const a = Number(amount);
  return Math.abs(a) >= 1e7 ? `Rs ${indian(a / 1e7, 2)} crore` : `Rs ${indian(a / 1e5, 2)} lakh`;
}

/** A value already in crore. */
export const crore = cr => (cr == null ? "" : rupees(Number(cr) * 1e7));

/** Exact rupees with Indian grouping (arithmetic observations). */
export const rupeesExact = amount => (amount == null ? "" : `Rs ${indian(Math.round(Number(amount)))}`);

/** Metres -> "162+950" (rounded to the metre first, so 119999.6 is "120+000", never "119+1000"). */
export function chainageShort(m) {
  if (m == null || m === "") return "";
  const v = Math.round(Number(m));
  return `${Math.floor(v / 1000)}+${String(v % 1000).padStart(3, "0")}`;
}

/** Metres -> "Km 162+950"; `existing` appends "(existing)". */
export function chainage(m, existing = false) {
  if (m == null || m === "") return "";
  const s = `Km ${chainageShort(m)}`;
  return existing ? `${s} (existing)` : s;
}

/** "116+670" (as printed) -> "Km 116+670". */
export const chainageText = raw => (raw ? `Km ${String(raw).trim()}` : "");

/** Range with "to". */
export const chainageRange = (a, b) => `${chainage(a)} to ${chainage(b)}`;

/** Parse an officer-typed chainage; null when it is not one (ERR-21). */
export function parseChainage(text) {
  const s = String(text || "").toLowerCase().replace("km", "").trim();
  let m = s.match(/^(\d{1,4})\s*\+\s*(\d{1,3}(?:\.\d+)?)$/);
  if (m) return Number(m[1]) * 1000 + Math.round(Number(m[2]));
  m = s.match(/^(\d{1,4})\.(\d{1,3})$/);
  if (m) return Math.round(Number(s) * 1000);
  return /^\d{4,7}$/.test(s) ? Number(s) : null;
}

export const metres = n => `${indian(n)} m`;
/** Length: metres under 1 km, else km with three decimals. */
export const length = m => (Number(m) < 1000 ? `${indian(m)} m` : `${(Number(m) / 1000).toFixed(3)} km`);
export const area = (ha, decimals = 2) => `${indian(ha, decimals)} ha`;

function toIst(iso) {
  const t = new Date(iso);
  if (Number.isNaN(t.getTime())) return null;
  return new Date(t.getTime() + (IST_OFFSET_MIN + t.getTimezoneOffset()) * 60000);
}

/** "13 Dec 2026" in IST; `lang` "hi" uses the Hindi month abbreviations. */
export function date(iso, lang = "en") {
  const t = toIst(iso);
  if (!t) return "";
  const mon = (lang === "hi" ? MONTHS_HI : MONTHS)[t.getMonth()];
  return `${String(t.getDate()).padStart(2, "0")} ${mon} ${t.getFullYear()}`;
}

/** "13 Dec 2026, 14:05 IST". */
export function dateTime(iso, lang = "en") {
  const t = toIst(iso);
  if (!t) return "";
  return `${date(iso, lang)}, ${String(t.getHours()).padStart(2, "0")}:${String(t.getMinutes()).padStart(2, "0")} IST`;
}

/** Relative time, only ever shown beside the absolute time (FMT-14). */
export function relative(iso, now = Date.now()) {
  const d = (now - new Date(iso).getTime()) / 1000;
  if (Number.isNaN(d)) return "";
  if (d < 90) return "just now";
  if (d < 5400) return `${Math.round(d / 60)} minutes ago`;
  if (d < 129600) return `${Math.round(d / 3600)} hours ago`;
  return `${Math.round(d / 86400)} days ago`;
}

export const dayOf = (n, N) => `Day ${n} of ${N}`;

/** Computed plural: plural(1,"observation") -> "1 observation". */
export const plural = (n, one, many) => `${n} ${n === 1 ? one : many || `${one}s`}`;
