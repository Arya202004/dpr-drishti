/**
 * @module   app/grades
 * @layer    ui
 * @stability stable
 *
 * The four grades and the one grade accessor every screen uses (the server's `effective_grade`, server/lens.py):
 * the officer grade when one is recorded, else the system grade.
 *
 *   GRADES                 ["Critical", "Major", "Minor", "Advisory"] (A2.2 order)
 *   gradeRank(g)           0..3 (9 for an unknown grade)
 *   gradeOf(o)             o.grade.display || o.grade.system || "Advisory"
 */

export const GRADES = ["Critical", "Major", "Minor", "Advisory"];
const RANK = Object.fromEntries(GRADES.map((g, i) => [g, i]));

/** Position of a grade in A2.2 order (Critical first). */
export const gradeRank = g => (g in RANK ? RANK[g] : 9);

/** The grade a screen shows for an observation. */
export const gradeOf = o => (o && o.grade && (o.grade.display || o.grade.system)) || "Advisory";
