/**
 * @module   app/expiry
 * @layer    ui
 * @stability stable
 *
 * Sign-in expiry notice (COPY_DECK NTF-03): the bearer token carries its expiry (`exp`, epoch seconds) in its
 * unsigned-readable payload; ten minutes before it the shell shows a non-modal alert with "Stay signed in". Pure
 * helpers here (unit-tested in ui/tests/expiry.test.mjs); the alert is in app/Navbar's sibling `ExpiryAlert`.
 *
 *   expiryOf(token)            -> epoch seconds or null
 *   minutesLeft(exp, nowMs)    -> whole minutes left (never negative)
 *   isEnding(exp, nowMs)       -> true within the last 10 minutes
 */

/** Warning window before the sign-in ends, in minutes. */
export const WARN_MINUTES = 10;

/** `exp` claim of a bearer token ("<payload>.<signature>", payload base64url JSON); null when unreadable. */
export function expiryOf(token) {
  try {
    const p = String(token).split(".")[0].replace(/-/g, "+").replace(/_/g, "/");
    const exp = JSON.parse(atob(p + "=".repeat((4 - (p.length % 4)) % 4))).exp;
    return Number.isFinite(exp) ? exp : null;
  } catch { return null; }
}

/** Whole minutes until `exp` (epoch seconds) at `nowMs`. */
export const minutesLeft = (exp, nowMs) => Math.max(0, Math.ceil((exp * 1000 - nowMs) / 60000));

/** True when the sign-in ends within the warning window and has not already ended. */
export const isEnding = (exp, nowMs) => exp != null && exp * 1000 > nowMs && minutesLeft(exp, nowMs) <= WARN_MINUTES;
