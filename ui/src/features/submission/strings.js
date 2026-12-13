/**
 * @module   features/submission/strings
 * @layer    ui
 * @stability stable
 *
 * Words of the receipt form and the check-progress page (COPY_DECK B14, ERR-10..16, EMP-05). Hindi strings are drafts
 * (Q-03). Server-sent labels (stage names, document roles) are shown as sent.
 */
import { register } from "../../app/i18n";

register({
  "UPL-01": { en: "Record receipt of a submission", hi: "प्रस्तुति की प्राप्ति दर्ज करें" },
  "UPL-02a": { en: "National Highway", hi: "राष्ट्रीय राजमार्ग" },
  "UPL-02b": { en: "Section", hi: "खंड" },
  "UPL-03": { en: "Stage", hi: "चरण" },
  "UPL-04": { en: "Draft or final", hi: "ड्राफ्ट या अंतिम" },
  "UPL-04d": { en: "Draft", hi: "ड्राफ्ट" },
  "UPL-04f": { en: "Final", hi: "अंतिम" },
  "UPL-05": { en: "Revision", hi: "संशोधन" },
  "UPL-06": { en: "Date of receipt", hi: "प्राप्ति का दिनांक" },
  "UPL-07": { en: "Review window: {days} days, due {due}. Basis: {basis}.", hi: "समीक्षा अवधि: {days} दिन, देय {due}। आधार: {basis}।" },
  "UPL-08": { en: "e-Office file number (optional)", hi: "ई-ऑफिस फ़ाइल संख्या (वैकल्पिक)" },
  "UPL-09": { en: "Drop files here or select files. PDF, DOCX, XLSX, KMZ, KML and PPTX.", hi: "फ़ाइलें यहाँ छोड़ें या फ़ाइलें चुनें। PDF, DOCX, XLSX, KMZ, KML और PPTX।" },
  "UPL-10f": { en: "File", hi: "फ़ाइल" },
  "UPL-10s": { en: "Size", hi: "आकार" },
  "UPL-10r": { en: "Role in submission", hi: "प्रस्तुति में भूमिका" },
  "UPL-10t": { en: "Status", hi: "स्थिति" },
  "UPL-12r": { en: "Ready", hi: "तैयार" },
  "UPL-12u": { en: "Uploading {n}%", hi: "अपलोड हो रहा {n}%" },
  "UPL-12x": { en: "Remove", hi: "हटाएँ" },
  "UPL-13": { en: "A DPR main report is required.", hi: "डीपीआर मुख्य रिपोर्ट आवश्यक है।" },
  "UPL-14": { en: "Record receipt and start checks", hi: "प्राप्ति दर्ज करें और जाँच आरंभ करें" },
  "UPL-14r": { en: "Record receipt and start checks is not available: no file has the role DPR main report.", hi: "प्राप्ति दर्ज करें और जाँच आरंभ करें उपलब्ध नहीं: किसी फ़ाइल की भूमिका डीपीआर मुख्य रिपोर्ट नहीं है।" },
  "UPL-20": { en: "Recent submissions", hi: "हाल की प्रस्तुतियाँ" },
  "UPL-21": { en: "Received {date}", hi: "प्राप्त {date}" },
  "UPL-22": { en: "Loading options", hi: "विकल्प लोड हो रहे हैं" },
  "UPL-23": { en: "Record receipt is for the Project Director.", hi: "प्राप्ति दर्ज करना परियोजना निदेशक के लिए है।" },
  "ERR-10": { en: "{file} cannot be used: only PDF, DOCX, XLSX, KMZ, KML and PPTX are accepted.", hi: "{file} उपयोग नहीं हो सकती: केवल PDF, DOCX, XLSX, KMZ, KML और PPTX स्वीकार्य हैं।" },
  "ERR-11": { en: "{file} is {size}; the limit is {limit}. Split the volume or ask the Administrator to raise the limit.", hi: "{file} का आकार {size}; सीमा {limit}। खंड को विभाजित करें या प्रशासक से सीमा बढ़ाने को कहें।" },
  "ERR-13": { en: "{file} is already in this submission. The second copy was not added.", hi: "{file} इस प्रस्तुति में पहले से है। दूसरी प्रति नहीं जोड़ी गई।" },
  "ERR-14": { en: "The connection was lost. Nothing was recorded; the files are kept in this list.", hi: "कनेक्शन टूट गया। कुछ दर्ज नहीं हुआ; फ़ाइलें इस सूची में रखी गई हैं।" },
  "PRG-01": { en: "Checking the submission", hi: "प्रस्तुति की जाँच हो रही है" },
  "PRG-02": { en: "Stages", hi: "चरण" },
  "PRG-03": { en: "{stage} - {document}, page {p} of {P} - about {m} min left", hi: "{stage} - {document}, पृष्ठ {P} में से {p} - लगभग {m} मिनट शेष" },
  "PRG-04": { en: "Waiting for another review to finish: position {n}.", hi: "किसी अन्य समीक्षा के पूर्ण होने की प्रतीक्षा: क्रम {n}।" },
  "PRG-05": { en: "You can leave this page. The review will appear in your Inbox when the checks finish.", hi: "आप यह पृष्ठ छोड़ सकते हैं। जाँच पूर्ण होने पर समीक्षा आपके इनबॉक्स में दिखाई देगी।" },
  "PRG-05l": { en: "Go to Reviews", hi: "समीक्षाओं पर जाएँ" },
  "PRG-06": { en: "Not checked", hi: "जाँचा नहीं गया" },
  "PRG-07": { en: "{doc}: {reason}", hi: "{doc}: {reason}" },
  "PRG-08": { en: "Checks finished", hi: "जाँच पूर्ण" },
  "PRG-09": { en: "Open the review", hi: "समीक्षा खोलें" },
  "PRG-10": { en: "The checks stopped: {reason}. No result was saved. The documents are kept.", hi: "जाँच रुक गई: {reason}। कोई परिणाम सहेजा नहीं गया। दस्तावेज़ रखे गए हैं।" },
  "PRG-11": { en: "Stage state: {state}", hi: "चरण स्थिति: {state}" },
  "PRG-s-done": { en: "Done", hi: "पूर्ण" },
  "PRG-s-current": { en: "In progress", hi: "चल रहा" },
  "PRG-s-todo": { en: "Waiting", hi: "प्रतीक्षा" },
});
