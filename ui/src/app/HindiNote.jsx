/**
 * @module   app/HindiNote
 * @layer    ui
 * @stability stable
 *
 * Notice shown only in the Hindi interface: the screen labels are Hindi, but observation wording, quoted evidence
 * and AI explanations come from the documents and the rule engine and stay in English (a documented limitation). Said
 * once, near the top, so nobody mistakes the English text for an untranslated bug.
 *
 * Props: none. Renders nothing in English.
 */
import { useLang } from "./i18n";
import { Icon } from "./ui";

/** Hindi-only note about English observation text. */
export default function HindiNote() {
  const [lang] = useLang();
  if (lang !== "hi") return null;
  return <p className="small muted hi-note no-print" lang="hi"><Icon name="info" size={15} /> {" "}
    ध्यान दें: स्क्रीन के लेबल और बटन हिंदी में हैं, पर अवलोकन का शीर्षक, विवरण, दस्तावेज़ से लिए गए उद्धरण और AI स्पष्टीकरण अंग्रेज़ी में ही रहते हैं (दस्तावेज़ और नियम इंजन की मूल भाषा)।</p>;
}
