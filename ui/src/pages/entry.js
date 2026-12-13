/**
 * @module   pages/entry
 * @layer    ui
 * @stability stable
 *
 * Pure logic of the entry screen (FIRST_MINUTE 8, variant B2; unit-tested in ui/tests/entry.test.mjs). The links the entry
 * and the public pages share are `/evaluate[/<screen>]` addresses; in the app they open the visitor's own copy of the
 * sample, so each one is mapped to a review path here exactly as the server maps it (server/public.py `screen_path`).
 *
 *   appPath(url, rid)        `/evaluate/observations/F-02?src=r_0011` -> `/reviews/<rid>/observations/F-02?src=r_0011`
 *   landing(login)           where a demonstration sign-in as a role opens: that role's own copy, else the home route
 *   defaultName(title)       the name recorded when the visitor gives none: "Regional Officer (demonstration)"
 *   sampleName(title)        "NH-753B Sagbara-Netrang - Draft DPR R1" -> "NH-753B Sagbara-Netrang"
 *   levelKey(n)              the `?as=` key of a level
 */

const TABS = ["overview", "observations", "documents", "corridor", "register", "history", "decision"];
const KEYS = { 1: "pd", 2: "ro", 3: "hq", 4: "appraisal" };

/** Review path for an `/evaluate...` address and the review id of the visitor's own copy. */
export function appPath(url, rid) {
  const u = new URL(url, "http://x");
  const parts = u.pathname.replace(/^\/evaluate\/?/, "").split("/").filter(Boolean);
  const tab = TABS.includes(parts[0]) ? parts[0] : "overview";
  const base = `/reviews/${rid}/${tab}`;
  if (tab === "observations" && parts[1]) return base + `/${parts[1]}` + (u.searchParams.get("src") ? `?src=${u.searchParams.get("src")}` : "");
  if (tab === "corridor") return base + "?view=map" + (/^\d{1,7}$/.test(u.searchParams.get("ch") || "") ? `&ch=${u.searchParams.get("ch")}` : "");
  return base;
}

/** The `?as=` value of a level (1..4), or null. */
export const levelKey = n => KEYS[n] || null;

/** Level number of an `/evaluate?as=` address, or null when it names none. */
export const levelOf = url => {
  const k = new URL(url, "http://x").searchParams.get("as");
  return Number(Object.keys(KEYS).find(n => KEYS[n] === k)) || null;
};

/** Where a role's demonstration sign-in opens (`login` is the POST /api/login answer). */
export const landing = login => (login && login.sample && login.sample.review_id ? `/reviews/${login.sample.review_id}/overview` : "/");

/** Name recorded for a sign-in that gave none. */
export const defaultName = title => `${title} (demonstration)`;

/** Short name of the sample: the title before " - ". */
export const sampleName = title => String(title || "").split(" - ")[0];
