/**
 * @module   features/evaluator/strings
 * @layer    ui
 * @stability stable
 *
 * Words of the Evaluator bar and the guided route (COPY_DECK B0.2, EVB-xx). No sentences: the bar is a stepper and a
 * switch. Hindi strings are drafts (Q-03).
 */
import { register } from "../../app/i18n";

register({
  "EVB-20": { en: "Guided route \u00b7 step {n} of {total}", hi: "निर्देशित मार्ग \u00b7 {total} में से चरण {n}" },
  "EVB-20b": { en: "Guided route", hi: "निर्देशित मार्ग" },
  "EVB-22": { en: "Previous step", hi: "पिछला चरण" },
  "EVB-23": { en: "Next step", hi: "अगला चरण" },
  "EVB-24": { en: "Exit", hi: "बाहर निकलें" },
  "EVB-25": { en: "{level}: view as {role}", hi: "{level}: {role} के रूप में देखें" },
  "EVB-26": { en: "The file is here", hi: "फ़ाइल यहाँ है" },
  "EVB-27": { en: "Viewing as", hi: "इस रूप में देख रहे हैं" },
  "EVB-28": { en: "Follow this DPR through all four levels", hi: "इस डीपीआर को चारों स्तरों से गुज़रते देखें" },
});
