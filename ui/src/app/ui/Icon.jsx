/**
 * @module   app/ui/Icon
 * @layer    ui
 * @stability stable
 *
 * Named icon set (Lucide via react-icons, tree-shaken). Add a name here before using it anywhere;
 * one registry keeps the bundle small and the visual language consistent.
 */
import { LuActivity, LuArrowLeft, LuArrowRight, LuBell, LuBookOpen, LuCheck, LuChevronDown, LuCircleAlert, LuCircleCheck, LuCircleX, LuClock3,
  LuCpu, LuDownload, LuEye, LuFileCheck2, LuFileText, LuHistory, LuHouse, LuInfo, LuLayers, LuLibrary, LuLoaderCircle, LuLogOut, LuMap, LuMoon,
  LuPlay, LuRoute, LuScanSearch, LuSearch, LuShieldCheck, LuSparkles, LuSun, LuTable2, LuTriangleAlert, LuUpload, LuUserRound, LuX, LuBadgeCheck,
  LuPrinter, LuPin, LuGavel, LuInbox, LuChevronUp, LuChevronRight, LuExternalLink, LuLock, LuCompass, LuCopy } from "react-icons/lu";

const ICONS = { activity: LuActivity, back: LuArrowLeft, next: LuArrowRight, bell: LuBell, book: LuBookOpen, check: LuCheck, down: LuChevronDown,
  alert: LuCircleAlert, ok: LuCircleCheck, fail: LuCircleX, clock: LuClock3, cpu: LuCpu, download: LuDownload, eye: LuEye, report: LuFileCheck2,
  file: LuFileText, history: LuHistory, home: LuHouse, info: LuInfo, layers: LuLayers, library: LuLibrary, spinner: LuLoaderCircle, logout: LuLogOut,
  map: LuMap, moon: LuMoon, play: LuPlay, route: LuRoute, scan: LuScanSearch, search: LuSearch, shield: LuShieldCheck, sparkles: LuSparkles, sun: LuSun,
  table: LuTable2, warn: LuTriangleAlert, upload: LuUpload, user: LuUserRound, close: LuX, verified: LuBadgeCheck, print: LuPrinter, pin: LuPin,
  gavel: LuGavel, inbox: LuInbox, up: LuChevronUp, right: LuChevronRight, external: LuExternalLink, lock: LuLock, compass: LuCompass, copy: LuCopy };

/** Icon names accepted by `<Icon name>`. */
export const ICON_NAMES = Object.keys(ICONS);

/**
 * Decorative (default) or labelled icon.
 * @param {{name:string, size?:number, label?:string, className?:string}} props `label` makes it meaningful for screen readers.
 */
export function Icon({ name, size = 18, label, className = "", ...rest }) {
  const C = ICONS[name] || LuInfo;
  return <C size={size} className={className} aria-hidden={label ? undefined : true} aria-label={label} role={label ? "img" : undefined} focusable="false" {...rest} />;
}
