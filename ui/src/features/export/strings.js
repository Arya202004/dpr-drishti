/**
 * @module   features/export/strings
 * @layer    ui
 * @stability stable
 *
 * Words of the Print / export menu (COPY_DECK B17.1, LOD-07, TST-12). Hindi strings are drafts (Q-03).
 */
import { register } from "../../app/i18n";

register({
  "PRT-01": { en: "Print", hi: "मुद्रण" },
  "PRT-02": { en: "Observation list (A4 landscape)", hi: "टिप्पणी सूची (ए4 लैंडस्केप)" },
  "PRT-03": { en: "Note for file (A4 portrait)", hi: "फ़ाइल हेतु नोट (ए4 पोर्ट्रेट)" },
  "PRT-04": { en: "Decision record (A4 portrait)", hi: "निर्णय अभिलेख (ए4 पोर्ट्रेट)" },
  "PRT-05": { en: "Download", hi: "डाउनलोड" },
  "PRT-06a": { en: "Observation list - Excel (.xlsx)", hi: "टिप्पणी सूची - एक्सेल (.xlsx)" },
  "PRT-06b": { en: "Register - Excel (.xlsx)", hi: "रजिस्टर - एक्सेल (.xlsx)" },
  "PRT-06c": { en: "Corridor - Google Earth (.kmz)", hi: "कॉरिडोर - गूगल अर्थ (.kmz)" },
  "PRT-07": { en: "Review summary (A4 portrait)", hi: "समीक्षा सारांश (ए4 पोर्ट्रेट)" },
  "LOD-07": { en: "Preparing {file}...", hi: "{file} तैयार हो रही है..." },
  "TST-12": { en: "{file} downloaded.", hi: "{file} डाउनलोड हुई।" },
  "ERR-30": { en: "{file} could not be prepared. Nothing was recorded. Try again.", hi: "{file} तैयार नहीं हो सकी। कुछ दर्ज नहीं हुआ। फिर प्रयास करें।" },
});
