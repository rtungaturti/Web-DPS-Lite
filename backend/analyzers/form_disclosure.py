import re
from bs4 import BeautifulSoup
from typing import Optional
from models import Issue, Severity, FixInstructions, CategoryScore, DPDPReference

CONSENT_TEXT_KW = ["i agree","i consent","i accept","agree to","privacy policy","terms","मैं सहमत","सहमत हूँ","मैं स्वीकार","प्राइवेसी पॉलिसी से सहमत"]
PURPOSE_NEAR_FIELD_KW = ["we use this","required for","needed to","will be used","used to contact","for verification","इसका उपयोग","आवश्यक है","संपर्क के लिए"]
PERSONAL_FIELD_TYPES = ["text","email","tel","password","number","url"]
PERSONAL_FIELD_NAMES = ["name","email","phone","mobile","address","city","state","pincode","zip","country","dob","birth","age","gender","company","organization","pan","aadhaar"]

def _has_forms(html):
    return BeautifulSoup(html, "lxml").find_all("form")

def _count_personal_fields(form):
    count = 0
    for inp in form.find_all("input"):
        inp_type = (inp.get("type") or "text").lower()
        inp_name = (inp.get("name") or "").lower()
        inp_placeholder = (inp.get("placeholder") or "").lower()
        inp_id = (inp.get("id") or "").lower()
        if inp_type in PERSONAL_FIELD_TYPES:
            if any(fn in inp_name or fn in inp_placeholder or fn in inp_id for fn in PERSONAL_FIELD_NAMES):
                count += 1
            elif inp_type in ("email","tel"):
                count += 1
    count += len(form.find_all("textarea"))
    return count

class FormDisclosureAnalyzer:
    MAX_SCORE = 35

    def analyze(self, pages_html: list[tuple[str, str]]) -> tuple[CategoryScore, list[Issue]]:
        issues, checks, score = [], [], 0
        all_forms = []
        for url, html in pages_html:
            if not html: continue
            for form in _has_forms(html):
                pf = _count_personal_fields(form)
                if pf > 0: all_forms.append((url, form, pf))

        total_forms = len(all_forms)
        if total_forms == 0:
            for name, pts, mx in [("Consent Checkbox",15,15),("Purpose Disclosure",10,10),("Privacy Policy Link",5,5),("Minimal Data Fields",5,5)]:
                score += pts
                checks.append({"name": name, "passed": True, "points": pts, "max": mx, "note": "No data collection forms found"})
            return CategoryScore(name="Form Disclosure", name_hi="फॉर्म प्रकटीकरण", score=score, max_score=self.MAX_SCORE, checks=checks), issues

        forms_with_consent = forms_with_purpose = forms_with_pp_link = excessive_fields_forms = 0
        for url, form, field_count in all_forms:
            form_text = form.get_text(separator=" ", strip=True).lower()
            has_consent = False
            for inp in form.find_all("input", type="checkbox"):
                label_text = ""
                inp_id = inp.get("id")
                if inp_id:
                    label = form.find("label", {"for": inp_id})
                    if label: label_text = label.get_text(strip=True).lower()
                parent_text = inp.parent.get_text(strip=True).lower() if inp.parent else ""
                if any(kw in f"{label_text} {parent_text}" for kw in CONSENT_TEXT_KW):
                    has_consent = True; break
            if has_consent: forms_with_consent += 1
            if any(kw in form_text for kw in PURPOSE_NEAR_FIELD_KW): forms_with_purpose += 1
            for a in form.find_all("a", href=True):
                if any(kw in a["href"].lower() or kw in a.get_text(strip=True).lower() for kw in ["privacy","policy","गोपनीयता"]):
                    forms_with_pp_link += 1; break
            if field_count > 8: excessive_fields_forms += 1

        consent_ratio = forms_with_consent / total_forms
        if consent_ratio >= 1.0:
            score += 15; checks.append({"name": "Consent Checkbox", "passed": True, "points": 15, "max": 15})
        elif consent_ratio >= 0.5:
            score += 8; checks.append({"name": "Consent Checkbox", "passed": False, "points": 8, "max": 15})
        else:
            checks.append({"name": "Consent Checkbox", "passed": False, "points": 0, "max": 15})

        if consent_ratio < 1.0:
            issues.append(Issue(
                category="Form Disclosure", severity=Severity.HIGH,
                title="Forms missing consent checkbox", title_hi="फॉर्म में सहमति चेकबॉक्स गायब",
                description=f"{total_forms - forms_with_consent} of {total_forms} forms lack an explicit consent checkbox.",
                description_hi=f"{total_forms} में से {total_forms - forms_with_consent} फॉर्म में सहमति चेकबॉक्स नहीं है।",
                what_exists="Form collects personal data (name, email, phone) but has no consent checkbox before submission.",
                what_exists_hi="फॉर्म व्यक्तिगत डेटा एकत्र करता है लेकिन सबमिट करने से पहले कोई सहमति चेकबॉक्स नहीं है।",
                what_is_missing="An unchecked consent checkbox with text linking to privacy policy, placed before the submit button.",
                what_is_missing_hi="प्राइवेसी पॉलिसी से लिंक करने वाले टेक्स्ट के साथ एक अनचेक्ड सहमति चेकबॉक्स, सबमिट बटन से पहले।",
                example_good='Current Form (Wrong):              Correct Form:\n┌─────────────────────┐       ┌─────────────────────────────┐\n│ Name: [__________]  │       │ Name: [__________]          │\n│ Email: [_________]  │       │ Email: [_________]          │\n│ Phone: [_________]  │       │ Phone: [_________]          │\n│                     │       │                             │\n│                     │       │ ☐ I agree to the            │\n│                     │       │   Privacy Policy and consent│\n│                     │       │   to my data being processed│\n│                     │       │   as described therein.     │\n│                     │       │                             │\n│ [Submit]            │       │ [Submit]                    │\n└─────────────────────┘       └─────────────────────────────┘',
                example_good_hi='वर्तमान फॉर्म (गलत):              सही फॉर्म:\n┌─────────────────────┐       ┌──────────────────────────────┐\n│ नाम: [__________]   │       │ नाम: [__________]           │\n│ ईमेल: [_________]   │       │ ईमेल: [_________]           │\n│ फोन: [_________]    │       │ फोन: [_________]            │\n│                     │       │                              │\n│                     │       │ ☐ मैं प्राइवेसी पॉलिसी से     │\n│                     │       │   सहमत हूँ और अपने डेटा के   │\n│                     │       │   प्रसंस्करण के लिए सहमति    │\n│                     │       │   देता/देती हूँ।              │\n│ [सबमिट]             │       │                              │\n└─────────────────────┘       │ [सबमिट]                      │\n                              └──────────────────────────────┘',
                dpdp_reference=DPDPReference(
                    section="Section 6(1)", section_title="Consent", section_title_hi="सहमति",
                    summary="Consent must be free, specific, informed, unconditional, unambiguous, and given by clear affirmative action. Each form collecting personal data needs explicit consent.",
                    summary_hi="सहमति स्वतंत्र, विशिष्ट, सूचित, बिना शर्त, स्पष्ट और सकारात्मक कार्रवाई द्वारा दी जानी चाहिए। प्रत्येक फॉर्म जो व्यक्तिगत डेटा एकत्र करता है, उसे स्पष्ट सहमति की आवश्यकता है।",
                ),
                fix_instructions=FixInstructions(hindi="हर फॉर्म में 'मैं प्राइवेसी पॉलिसी से सहमत हूँ' चेकबॉक्स जोड़ें।", english="Add an 'I agree to the Privacy Policy' checkbox to every data collection form.")
            ))

        purpose_ratio = forms_with_purpose / total_forms
        if purpose_ratio >= 0.75:
            score += 10; checks.append({"name": "Purpose Disclosure", "passed": True, "points": 10, "max": 10})
        elif purpose_ratio >= 0.5:
            score += 5; checks.append({"name": "Purpose Disclosure", "passed": False, "points": 5, "max": 10})
        else:
            checks.append({"name": "Purpose Disclosure", "passed": False, "points": 0, "max": 10})
            issues.append(Issue(
                category="Form Disclosure", severity=Severity.MEDIUM,
                title="Forms lack purpose disclosure", title_hi="फॉर्म में उद्देश्य का खुलासा नहीं",
                description="Forms do not explain why each piece of data is being collected.",
                description_hi="फॉर्म में नहीं बताया गया कि डेटा क्यों एकत्र किया जा रहा है।",
                what_exists="Form fields have no helper text explaining the purpose of data collection.",
                what_exists_hi="फॉर्म फील्ड में डेटा संग्रह का उद्देश्य बताने वाला कोई सहायक पाठ नहीं है।",
                what_is_missing="Inline purpose text below or beside each field.",
                what_is_missing_hi="प्रत्येक फील्ड के नीचे या बगल में इनलाइन उद्देश्य पाठ।",
                example_good='Email: [________________]\n  ↳ Used for order confirmations and password reset\n\nPhone: [________________]\n  ↳ For delivery updates and OTP verification',
                example_good_hi='ईमेल: [________________]\n  ↳ ऑर्डर पुष्टि और पासवर्ड रीसेट के लिए\n\nफोन: [________________]\n  ↳ डिलीवरी अपडेट और OTP सत्यापन के लिए',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)(i)", section_title="Purpose of Processing", section_title_hi="प्रसंस्करण का उद्देश्य",
                    summary="Notice must describe the purpose of processing. Purpose disclosure near forms ensures informed consent at the point of data collection.",
                    summary_hi="सूचना में प्रसंस्करण का उद्देश्य बताना होगा। फॉर्म के पास उद्देश्य का खुलासा डेटा संग्रह के समय सूचित सहमति सुनिश्चित करता है।",
                ),
                fix_instructions=FixInstructions(hindi="हर फॉर्म फील्ड के पास बताएं कि यह जानकारी क्यों ली जा रही है।", english="Add purpose disclosure text near each form field.")
            ))

        pp_ratio = forms_with_pp_link / total_forms
        if pp_ratio >= 0.75:
            score += 5; checks.append({"name": "Privacy Policy Link", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Privacy Policy Link", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Form Disclosure", severity=Severity.MEDIUM,
                title="Forms missing privacy policy link", title_hi="फॉर्म में प्राइवेसी पॉलिसी लिंक गायब",
                description="Forms should include a link to the privacy policy.",
                description_hi="फॉर्म में प्राइवेसी पॉलिसी का लिंक होना चाहिए।",
                what_exists="No link to privacy policy found near or within the data collection form.",
                what_exists_hi="डेटा संग्रह फॉर्म के पास या उसमें प्राइवेसी पॉलिसी का कोई लिंक नहीं मिला।",
                what_is_missing="A visible link to privacy policy within the form area.",
                what_is_missing_hi="फॉर्म क्षेत्र में प्राइवेसी पॉलिसी का एक दृश्य लिंक।",
                example_good='By submitting this form, your data will be processed\nper our <a href="/privacy-policy">Privacy Policy</a>.',
                dpdp_reference=DPDPReference(section="Section 5(1)", section_title="Notice", section_title_hi="सूचना",
                    summary="Data Principals must have access to the full notice at the point of data collection.",
                    summary_hi="डेटा प्रधानों को डेटा संग्रह के समय पूर्ण सूचना तक पहुंच होनी चाहिए।"),
                fix_instructions=FixInstructions(hindi="फॉर्म के पास प्राइवेसी पॉलिसी का लिंक जोड़ें।", english="Add a link to your privacy policy near each data collection form.")
            ))

        if excessive_fields_forms == 0:
            score += 5; checks.append({"name": "Minimal Data Fields", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Minimal Data Fields", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Form Disclosure", severity=Severity.LOW,
                title="Excessive data fields in forms", title_hi="फॉर्म में अत्यधिक डेटा फील्ड",
                description=f"{excessive_fields_forms} form(s) collect more data than necessary.",
                description_hi=f"{excessive_fields_forms} फॉर्म आवश्यकता से अधिक डेटा एकत्र करते हैं।",
                what_exists=f"Form(s) have 8+ personal data fields which may exceed what is necessary.",
                what_exists_hi=f"फॉर्म में 8+ व्यक्तिगत डेटा फील्ड हैं जो आवश्यकता से अधिक हो सकते हैं।",
                what_is_missing="Data minimization — only collect fields that are strictly needed.",
                what_is_missing_hi="डेटा न्यूनीकरण — केवल वही फील्ड एकत्र करें जो सख्ती से आवश्यक हैं।",
                example_good='Contact form — Minimal fields:\n  Name (required), Email (required)\n  Message (required)\n\nNOT needed for a contact form:\n  ✗ Date of birth\n  ✗ Gender\n  ✗ Aadhaar number\n  ✗ Annual income',
                dpdp_reference=DPDPReference(section="Section 4(2)", section_title="Data Minimization", section_title_hi="डेटा न्यूनीकरण",
                    summary="Personal data collected must be limited to what is necessary for the specified purpose.",
                    summary_hi="एकत्रित व्यक्तिगत डेटा निर्दिष्ट उद्देश्य के लिए आवश्यक तक सीमित होना चाहिए।"),
                fix_instructions=FixInstructions(hindi="केवल आवश्यक फील्ड रखें। अनावश्यक फील्ड हटाएं।", english="Keep only necessary fields. Remove unnecessary data collection fields.")
            ))

        return CategoryScore(name="Form Disclosure", name_hi="फॉर्म प्रकटीकरण", score=score, max_score=self.MAX_SCORE, checks=checks), issues
