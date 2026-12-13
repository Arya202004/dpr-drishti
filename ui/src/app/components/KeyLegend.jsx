/**
 * @module   app/components/KeyLegend
 * @layer    ui
 * @stability stable
 *
 * The keyboard map as a table (NAVIGATION_IA 10, COPY_DECK HLP-08): the legend that "?" opens for the current screen
 * and the full list on Help > Keyboard shortcuts. Rows come from app/keymap.js; words are registered here (KEY-nn).
 *
 *   <KeyLegend scope="observations" />   global shortcuts plus that scope's own
 *   <KeyLegend />                        every scope, grouped
 */
import { register, t } from "../i18n";
import { SCOPES, SHORTCUTS, shortcutsFor } from "../keymap";

register({
  "KEY-00": { en: "Keyboard shortcuts", hi: "कुंजीपटल शॉर्टकट" },
  "KEY-col-key": { en: "Key", hi: "कुंजी" },
  "KEY-col-action": { en: "Action", hi: "कार्य" },
  "KEY-col-where": { en: "Where", hi: "कहाँ" },
  "KEY-then": { en: "then", hi: "फिर" },
  "KEY-or": { en: "or", hi: "या" },
  "KEY-scope-global": { en: "Everywhere", hi: "सर्वत्र" },
  "KEY-scope-reviews": { en: "Reviews", hi: "समीक्षाएँ" },
  "KEY-scope-review": { en: "Review", hi: "समीक्षा" },
  "KEY-scope-observations": { en: "Observations", hi: "टिप्पणियाँ" },
  "KEY-scope-corridor": { en: "Corridor", hi: "कॉरिडोर" },
  "KEY-scope-decision": { en: "Decision", hi: "निर्णय" },
  "KEY-01": { en: "Show this list", hi: "यह सूची दिखाएँ" },
  "KEY-02": { en: "Focus search", hi: "खोज पर जाएँ" },
  "KEY-03": { en: "Focus search", hi: "खोज पर जाएँ" },
  "KEY-04": { en: "Go to Reviews", hi: "समीक्षाओं पर जाएँ" },
  "KEY-05": { en: "Go to Standards", hi: "मानकों पर जाएँ" },
  "KEY-06": { en: "Go to Help", hi: "सहायता पर जाएँ" },
  "KEY-07": { en: "Switch language", hi: "भाषा बदलें" },
  "KEY-08": { en: "Next row", hi: "अगली पंक्ति" },
  "KEY-09": { en: "Previous row", hi: "पिछली पंक्ति" },
  "KEY-10": { en: "Open the selected row", hi: "चुनी हुई पंक्ति खोलें" },
  "KEY-11": { en: "Switch tab (Overview to History)", hi: "टैब बदलें (सारांश से इतिहास)" },
  "KEY-12": { en: "Close the source pane", hi: "स्रोत पैनल बंद करें" },
  "KEY-13": { en: "Next observation (while one is open)", hi: "अगली टिप्पणी" },
  "KEY-14": { en: "Previous observation (while one is open)", hi: "पिछली टिप्पणी" },
  "KEY-15": { en: "Open the selected observation", hi: "चुनी हुई टिप्पणी खोलें" },
  "KEY-16": { en: "Accept", hi: "स्वीकार करें" },
  "KEY-17": { en: "Dismiss", hi: "अस्वीकार करें" },
  "KEY-18": { en: "Open the source", hi: "स्रोत खोलें" },
  "KEY-19": { en: "Previous / next source", hi: "पिछला / अगला स्रोत" },
  "KEY-20": { en: "Go to chainage", hi: "चेनेज पर जाएँ" },
  "KEY-21": { en: "Map / Road Preview / Sheet", hi: "मानचित्र / सड़क पूर्वावलोकन / शीट" },
  "KEY-22": { en: "Next / previous structure with a difference", hi: "अंतर वाली अगली / पिछली संरचना" },
  "KEY-23": { en: "Submit, after the confirmation step", hi: "पुष्टि चरण के बाद जमा करें" },
});

const KEY_NAMES = { ctrl: "Ctrl", alt: "Alt", shift: "Shift" };

/** The key cap text of one shortcut: "g then r", "Ctrl + K", "m / p / h". */
function caps(s) {
  const k = s.keys;
  const cap = x => <kbd key={x}>{KEY_NAMES[x] || (x.length === 1 ? x.toUpperCase() : x)}</kbd>;
  if (s.keys[0] === "g") return <>{cap(k[0])} {t("KEY-then")} {cap(k[1])}</>;
  if (k.some(x => KEY_NAMES[x])) return k.map((x, i) => <span key={x}>{i ? " + " : ""}{cap(x)}</span>);
  return k.map((x, i) => <span key={x}>{i ? " / " : ""}{cap(x)}</span>);
}

/**
 * Table of keyboard shortcuts.
 * @param {{scope?: string}} props one scope (with the global ones), or every scope when omitted
 */
export default function KeyLegend({ scope }) {
  const rows = scope ? shortcutsFor(scope) : SHORTCUTS;
  return (
    <table className="table compact keys">
      <caption className="visually-hidden">{t("KEY-00")}</caption>
      <thead><tr><th scope="col">{t("KEY-col-key")}</th><th scope="col">{t("KEY-col-action")}</th><th scope="col">{t("KEY-col-where")}</th></tr></thead>
      <tbody>
        {rows.map(s => (
          <tr key={s.id}>
            <td>{caps(s)}</td>
            <td>{t(s.id)}</td>
            <td>{t(`KEY-scope-${SCOPES.includes(s.scope) ? s.scope : "global"}`)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
