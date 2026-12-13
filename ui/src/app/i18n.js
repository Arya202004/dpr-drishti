/**
 * @module   app/i18n
 * @layer    ui
 * @stability stable
 *
 * Interface language (GIGW 5.4.10). Hindi is offered only on the screens that are translated in full - the entry screen
 * and Help (Gate 2 decision); every other screen is English whatever was chosen, and the switch is not shown there. `t(id, vars)` returns the string for a COPY_DECK row
 * id in the current language; `{name}` placeholders are filled from `vars`. Hindi strings are drafts that need
 * official-language review (COPY_DECK Q-03); data (project names, document titles, quotes) is never translated
 * (TON-18), and system text from the documents stays English in Hindi mode this release (Q-05).
 *
 * Add a string: add the COPY_DECK row id to COPY with `en` and `hi`. Screens owned by other modules may pass their own
 * table to `t` via `register(table)`.
 *
 *   useLang() -> "en" | "hi"      setLang("hi")      t("NAV-02") -> "Reviews" | "समीक्षाएँ"
 */
import { useSyncExternalStore } from "react";

const KEY = "drishti.lang";
const subs = new Set();
let lang = localStorage.getItem(KEY) === "hi" ? "hi" : "en";

/** True on the screens whose every string exists in Hindi: the entry screen and Help. */
export const translatedHere = () => location.pathname === "/" || /^\/help(\/|$)/.test(location.pathname);
/** The language in force on this screen: the chosen one where the screen is translated, else English. */
const effective = () => (lang === "hi" && translatedHere() ? "hi" : "en");
const sync = () => { document.documentElement.lang = effective(); subs.forEach(fn => fn()); };
sync();
window.addEventListener("popstate", sync);
window.addEventListener("drishti:route", sync);

/** Shell strings by COPY_DECK row id. */
const COPY = {
  "NAV-01": { en: "DPR Drishti", hi: "डीपीआर दृष्टि" },
  "NAV-02": { en: "Reviews", hi: "समीक्षाएँ" },
  "NAV-03": { en: "Reviews with you: {n}", hi: "आपके पास समीक्षाएँ: {n}" },
  "NAV-04": { en: "Standards", hi: "मानक" },
  "NAV-05": { en: "Help", hi: "सहायता" },
  "NAV-06": { en: "Administration", hi: "प्रशासन" },
  "NAV-07": { en: "Search reviews", hi: "समीक्षाएँ खोजें" },
  "NAV-07p": { en: "NH number, section, stage or e-Office file number", hi: "एनएच संख्या, खंड, चरण या ई-ऑफिस फ़ाइल संख्या" },
  "NAV-08": { en: "हिन्दी", hi: "English" },
  "NAV-10": { en: "Single-key shortcuts: {state}", hi: "एकल-कुंजी शॉर्टकट: {state}" },
  "NAV-11": { en: "Print language: {lang}", hi: "मुद्रण भाषा: {lang}" },
  "NTF-03": { en: "Your sign-in ends at {time} IST.", hi: "आपका साइन-इन {time} IST पर समाप्त होगा।" },
  "NTF-03s": { en: "Stay signed in", hi: "साइन इन बनाए रखें" },
  "HLP-08on": { en: "On", hi: "चालू" },
  "HLP-08off": { en: "Off", hi: "बंद" },
  "NAV-12": { en: "Sign out", hi: "साइन आउट करें" },
  "NAV-14": { en: "Skip to main content", hi: "मुख्य सामग्री पर जाएँ" },
  "NAV-15": { en: "Page not found", hi: "पृष्ठ नहीं मिला" },
  "NAV-16": { en: "Close", hi: "बंद करें" },
  "NAV-13": { en: "Menu", hi: "मेनू" },
  "EVB-02": { en: "Act as", hi: "इस रूप में कार्य करें" },
  "EVB-03": { en: "Evaluator guide", hi: "मूल्यांकनकर्ता मार्गदर्शिका" },
  "EVB-04": { en: "Reset the sample", hi: "नमूना पुनः आरंभ करें" },
  "EVB-05": { en: "Evaluator", hi: "मूल्यांकनकर्ता" },
  "EVB-06": { en: "Where the sample file is in the review chain", hi: "समीक्षा श्रृंखला में नमूना फ़ाइल कहाँ है" },
  "EVB-07": { en: "Received", hi: "प्राप्त" },
  "EVB-08": { en: "Sanction (external)", hi: "स्वीकृति (बाहरी)" },
  "EVB-09": { en: "Matters reserved to the Authority", hi: "प्राधिकरण के लिए आरक्षित विषय" },
  "EVB-10": { en: "Reset the sample review?", hi: "नमूना समीक्षा पुनः आरंभ करें?" },
  "EVB-11": { en: "Your decisions, remarks and notes on the sample will be removed. The sample returns to its state at receipt.", hi: "नमूने पर आपके निर्णय, टिप्पणियाँ और नोट हटा दिए जाएँगे। नमूना प्राप्ति की स्थिति में लौट आएगा।" },
  "EVB-12": { en: "The sample review was reset.", hi: "नमूना समीक्षा पुनः आरंभ की गई।" },
  "SGN-01": { en: "DPR Drishti - review of Detailed Project Reports for National Highways", hi: "डीपीआर दृष्टि - राष्ट्रीय राजमार्गों की विस्तृत परियोजना रिपोर्टों की समीक्षा" },
  "SGN-02": { en: "Sign in", hi: "साइन इन करें" },
  "SGN-03h": { en: "Your name as it should appear in the review record.", hi: "समीक्षा अभिलेख में दिखाया जाने वाला आपका नाम।" },
  "SGN-04": { en: "Role", hi: "भूमिका" },
  "SGN-05": { en: "Your role decides which reviews reach you and what you can record.", hi: "आपकी भूमिका तय करती है कि कौन-सी समीक्षाएँ आप तक पहुँचें और आप क्या दर्ज कर सकते हैं।" },
  "SGN-08": {
    en: "This sign-in records your name and role; it does not check a password. It is a demonstration: sign-in through NHAI single sign-on is planned and not yet connected.",
    hi: "यह साइन-इन आपका नाम और भूमिका दर्ज करता है; यह पासवर्ड की जाँच नहीं करता। यह एक प्रदर्शन है: एनएचएआई सिंगल साइन-ऑन से साइन-इन की योजना है, अभी जुड़ा नहीं है।",
  },
  "ERR-02": { en: "Select your role.", hi: "अपनी भूमिका चुनें।" },
  "INB-01": { en: "Reviews", hi: "समीक्षाएँ" },
  "INB-02-inbox": { en: "Inbox", hi: "इनबॉक्स" },
  "INB-02-sent": { en: "Sent", hi: "भेजी गईं" },
  "INB-02-closed": { en: "Closed", hi: "बंद" },
  "INB-02-all": { en: "All", hi: "सभी" },
  "INB-05": { en: "Reviews with you - {n}, sorted by due date", hi: "आपके पास समीक्षाएँ - {n}, देय तिथि के क्रम में" },
  "INB-06": { en: "Review", hi: "समीक्षा" },
  "INB-07": { en: "Received", hi: "प्राप्त" },
  "INB-08": { en: "Due", hi: "देय" },
  "INB-09": { en: "Next move", hi: "अगला कदम" },
  "INB-PD-06": { en: "Observations to decide", hi: "निर्णय हेतु टिप्पणियाँ" },
  "INB-PD-07": { en: "Critical to decide", hi: "निर्णय हेतु गंभीर" },
  "EMP-01": { en: "No reviews are with you. Reviews reach you when a submission is received or another level sends one.", hi: "कोई समीक्षा आपके पास नहीं है। समीक्षाएँ तब आती हैं जब कोई प्रस्तुति प्राप्त होती है या कोई अन्य स्तर भेजता है।" },
  "EMP-02": { en: "You have no open reviews that you sent.", hi: "आपके द्वारा भेजी गई कोई खुली समीक्षा नहीं है।" },
  "EMP-03": { en: "No review you can see has been closed.", hi: "आपको दिखने वाली कोई समीक्षा बंद नहीं हुई है।" },
  "EMP-04": { en: "No reviews match the filter. Clear filters", hi: "फ़िल्टर से कोई समीक्षा मेल नहीं खाती। फ़िल्टर हटाएँ" },
  "TAB-01": { en: "Overview", hi: "सारांश" },
  "TAB-02": { en: "Observations", hi: "टिप्पणियाँ" },
  "TAB-02i": { en: "Observation {id}", hi: "टिप्पणी {id}" },
  "TAB-03": { en: "Documents", hi: "दस्तावेज़" },
  "TAB-04": { en: "Corridor", hi: "कॉरिडोर" },
  "TAB-05": { en: "Register", hi: "रजिस्टर" },
  "TAB-06": { en: "History", hi: "इतिहास" },
  "RHD-00": { en: "Review header", hi: "समीक्षा शीर्ष" },
  "RHD-07": { en: "Print / export", hi: "मुद्रण / निर्यात" },
  "RHD-RO": { en: "Read only", hi: "केवल पढ़ने हेतु" },
  "RHD-RO-s": { en: "This is the pinned sample review. You can read and print it.", hi: "यह पिन किया गया नमूना समीक्षा है। आप इसे पढ़ और मुद्रित कर सकते हैं।" },
  "SRC-04": { en: "Quoted text", hi: "उद्धृत पाठ" },
  "SRC-07": { en: "Previous source", hi: "पिछला स्रोत" },
  "SRC-08": { en: "Next source ({i} of {n})", hi: "अगला स्रोत ({n} में से {i})" },
  "SRC-09": { en: "Open full page", hi: "पूरा पृष्ठ खोलें" },
  "SRC-10": { en: "Close source pane (Esc)", hi: "स्रोत पैनल बंद करें (Esc)" },
  "SRC-12": { en: "Value / Formula", hi: "मान / सूत्र" },
  "REF-10": { en: "Not sourced - not shown as fact", hi: "स्रोत नहीं - तथ्य के रूप में नहीं दिखाया गया" },
  "LOD-03": { en: "Loading page {n} of {doc}. The quoted text is below.", hi: "{doc} का पृष्ठ {n} लोड हो रहा है। उद्धृत पाठ नीचे है।" },
  "Q-05": { en: "", hi: "इस संस्करण में दस्तावेज़ों से लिया गया पाठ अंग्रेज़ी में रहता है।" },
};

const extra = [];
/** Add a module's own string table (same shape as COPY). */
export const register = table => extra.push(table);

/** True when a string with this row id is registered (lets a screen fall back to the server's label). */
export const has = id => Boolean(COPY[id] || extra.some(tb => tb[id]));

/**
 * The string for a COPY_DECK row id in the current language, placeholders filled from `vars`.
 * @param {string} id row id; an unknown id is returned unchanged
 * @param {object} [vars] values for `{name}` placeholders
 * @param {string} [l] language override ("en" | "hi")
 * @returns {string}
 */
export function t(id, vars = {}, l = effective()) {
  const row = COPY[id] || extra.reduce((f, tb) => f || tb[id], null);
  let s = row ? row[l] ?? row.en : id;
  Object.entries(vars).forEach(([k, v]) => { s = s.split(`{${k}}`).join(String(v)); });
  return s;
}

export const getLang = () => effective();
/** The language the visitor chose (applies on translated screens only). */
export const getChosenLang = () => lang;
export function setLang(l) {
  lang = l === "hi" ? "hi" : "en";
  localStorage.setItem(KEY, lang);
  sync();
}
export const useLang = () => useSyncExternalStore(cb => (subs.add(cb), () => subs.delete(cb)), getLang);
