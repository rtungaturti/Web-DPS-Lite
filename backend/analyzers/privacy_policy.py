import re
from bs4 import BeautifulSoup
from typing import Optional
from models import Issue, Severity, FixInstructions, CategoryScore, DPDPReference


DATA_COLLECTION_KW = [
    "personal data", "personal information", "collect", "name", "email", "phone",
    "mobile number", "address", "information we collect", "data we collect",
    "व्यक्तिगत डेटा", "डेटा संग्रह", "डेटा एकत्रित", "जानकारी", "नाम", "ईमेल", "फोन",
]

PURPOSE_KW = [
    "purpose", "why we collect", "use of data", "used for", "in order to",
    "we use your", "processing purposes", "उद्देश्य", "कारण", "उपयोग",
]

RETENTION_KW = [
    "retain", "retention", "how long", "storage period", "keep your data",
    "delete after", "stored for", "days", "months", "years",
    "अवधि", "रखना", "संग्रहण अवधि",
]

SHARING_KW = [
    "third party", "third-party", "share", "disclose", "transfer",
    "vendor", "partner", "service provider", "तृतीय पक्ष", "साझा", "हस्तांतरण",
]

CONSENT_WITHDRAWAL_KW = [
    "withdraw consent", "revoke consent", "opt out", "opt-out", "unsubscribe",
    "withdraw your consent", "right to withdraw", "सहमति वापस", "वापस लेना",
]

GRIEVANCE_KW = [
    "grievance", "grievance officer", "complaint", "redressal",
    "शिकायत अधिकारी", "ग्रिवांस", "शिकायत",
]

CHILDREN_KW = [
    "children", "child", "minor", "under 18", "parental consent",
    "बच्चे", "नाबालिग", "अभिभावक", "माता-पिता",
]

HINDI_INDICATORS = [
    "गोपनीयता", "प्राइवेसी", "डेटा", "सहमति", "अनुमति",
    "शिकायत", "जानकारी", "अधिकार", "नीति", "पॉलिसी",
]


def _text_contains(text: str, keywords: list[str]) -> bool:
    text_lower = text.lower()
    return any(kw.lower() in text_lower for kw in keywords)


def _extract_emails(text: str) -> list[str]:
    return re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text)


def _extract_snippet(text: str, keywords: list[str], max_len: int = 120) -> str:
    """Extract a short snippet of text around the first keyword match."""
    text_lower = text.lower()
    for kw in keywords:
        idx = text_lower.find(kw.lower())
        if idx >= 0:
            start = max(0, idx - 40)
            end = min(len(text), idx + len(kw) + 80)
            snippet = text[start:end].strip()
            if start > 0:
                snippet = "…" + snippet
            if end < len(text):
                snippet = snippet + "…"
            return snippet
    return ""


class PrivacyPolicyAnalyzer:
    MAX_SCORE = 65

    def analyze(self, html: Optional[str], url: Optional[str]) -> tuple[CategoryScore, list[Issue]]:
        issues = []
        checks = []
        score = 0

        # Check 1: Presence (15 pts)
        if not html or not url:
            issues.append(Issue(
                category="Privacy Policy",
                severity=Severity.CRITICAL,
                title="Privacy policy not found",
                title_hi="प्राइवेसी पॉलिसी नहीं मिली",
                description="No privacy policy page was detected on your website.",
                description_hi="आपकी वेबसाइट पर कोई प्राइवेसी पॉलिसी पेज नहीं मिला।",
                what_exists="No privacy policy page or link was found on the homepage.",
                what_exists_hi="होमपेज पर कोई प्राइवेसी पॉलिसी पेज या लिंक नहीं मिला।",
                what_is_missing="A dedicated privacy policy page accessible from the homepage footer.",
                what_is_missing_hi="होमपेज फुटर से सुलभ एक समर्पित प्राइवेसी पॉलिसी पेज।",
                example_good='<footer>\n  <a href="/privacy-policy">Privacy Policy | गोपनीयता नीति</a>\n</footer>\n\nThe privacy policy page should contain:\n• What data is collected\n• Why it is collected\n• How long it is stored\n• How to withdraw consent\n• Grievance officer contact',
                example_good_hi='<footer>\n  <a href="/privacy-policy">Privacy Policy | गोपनीयता नीति</a>\n</footer>\n\nप्राइवेसी पॉलिसी पेज में होना चाहिए:\n• कौन सा डेटा एकत्र किया जाता है\n• क्यों एकत्र किया जाता है\n• कितने समय तक रखा जाएगा\n• सहमति कैसे वापस लें\n• शिकायत अधिकारी संपर्क',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)",
                    section_title="Notice for Consent",
                    section_title_hi="सहमति के लिए सूचना",
                    summary="Every Data Fiduciary must give notice to the Data Principal containing: description of personal data, purpose of processing, and the manner of exercising rights.",
                    summary_hi="प्रत्येक डेटा न्यासी को डेटा प्रधान को सूचना देनी होगी जिसमें: व्यक्तिगत डेटा का विवरण, प्रसंस्करण का उद्देश्य, और अधिकारों के प्रयोग का तरीका शामिल हो।",
                ),
                fix_instructions=FixInstructions(
                    hindi="अपनी वेबसाइट पर एक प्राइवेसी पॉलिसी पेज बनाएं और होमपेज से लिंक करें।",
                    english="Create a privacy policy page on your website and link it from the homepage footer."
                )
            ))
            checks.append({"name": "Privacy Policy Presence", "passed": False, "points": 0, "max": 15})
            return CategoryScore(
                name="Privacy Policy", name_hi="प्राइवेसी पॉलिसी",
                score=0, max_score=self.MAX_SCORE, checks=checks
            ), issues

        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text(separator=" ", strip=True)

        score += 15
        checks.append({"name": "Privacy Policy Presence", "passed": True, "points": 15, "max": 15})

        # Check 2: Data Collection Disclosure (10 pts)
        if _text_contains(text, DATA_COLLECTION_KW):
            score += 10
            checks.append({"name": "Data Collection Disclosure", "passed": True, "points": 10, "max": 10})
        else:
            checks.append({"name": "Data Collection Disclosure", "passed": False, "points": 0, "max": 10})
            issues.append(Issue(
                category="Privacy Policy", severity=Severity.HIGH,
                title="Missing data collection disclosure",
                title_hi="डेटा संग्रह विवरण गायब",
                description="Privacy policy does not clearly state what personal data is collected.",
                description_hi="प्राइवेसी पॉलिसी में स्पष्ट नहीं बताया गया है कि कौन सा व्यक्तिगत डेटा एकत्र किया जाता है।",
                what_exists="Privacy policy exists but does not list the types of personal data collected from users.",
                what_exists_hi="प्राइवेसी पॉलिसी मौजूद है लेकिन उपयोगकर्ताओं से एकत्रित व्यक्तिगत डेटा के प्रकारों की सूची नहीं है।",
                what_is_missing="A clear, itemized list of all personal data types collected (name, email, phone, address, payment info, etc.).",
                what_is_missing_hi="एकत्रित सभी व्यक्तिगत डेटा प्रकारों की स्पष्ट, मद-वार सूची (नाम, ईमेल, फोन, पता, भुगतान जानकारी आदि)।",
                example_good='What data we collect / हम कौन सा डेटा एकत्र करते हैं:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n• Full Name / पूरा नाम\n• Email Address / ईमेल पता\n• Phone Number / फोन नंबर\n• Billing Address / बिलिंग पता\n• Payment Information / भुगतान जानकारी\n\nWe collect this data when you:\n→ Create an account\n→ Place an order\n→ Contact our support team',
                example_good_hi='हम कौन सा डेटा एकत्र करते हैं:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n• पूरा नाम\n• ईमेल पता\n• फोन नंबर\n• बिलिंग पता\n• भुगतान जानकारी\n\nयह डेटा तब एकत्र किया जाता है जब आप:\n→ खाता बनाते हैं\n→ ऑर्डर देते हैं\n→ सहायता टीम से संपर्क करते हैं',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)(i)",
                    section_title="Itemised Description of Personal Data",
                    section_title_hi="व्यक्तिगत डेटा का मद-वार विवरण",
                    summary="Notice must contain an itemised description of personal data sought to be collected and the purpose of processing.",
                    summary_hi="सूचना में एकत्र किए जाने वाले व्यक्तिगत डेटा का मद-वार विवरण और प्रसंस्करण का उद्देश्य होना चाहिए।",
                ),
                fix_instructions=FixInstructions(
                    hindi="प्राइवेसी पॉलिसी में बताएं कि कौन सा डेटा एकत्र किया जाता है (नाम, ईमेल, फोन आदि)।",
                    english="List all types of personal data collected (name, email, phone, etc.) in your privacy policy."
                )
            ))

        # Check 3: Purpose Disclosure (10 pts)
        if _text_contains(text, PURPOSE_KW):
            score += 10
            checks.append({"name": "Purpose Disclosure", "passed": True, "points": 10, "max": 10})
        else:
            checks.append({"name": "Purpose Disclosure", "passed": False, "points": 0, "max": 10})
            snippet = _extract_snippet(text, DATA_COLLECTION_KW)
            issues.append(Issue(
                category="Privacy Policy", severity=Severity.HIGH,
                title="Missing purpose of data collection",
                title_hi="डेटा संग्रह का उद्देश्य गायब",
                description="Privacy policy does not state why personal data is collected.",
                description_hi="प्राइवेसी पॉलिसी में नहीं बताया गया है कि डेटा क्यों एकत्र किया जाता है।",
                what_exists=f"Data may be collected but no purpose is stated.{f' Found: {snippet}' if snippet else ''}",
                what_exists_hi="डेटा एकत्र किया जा सकता है लेकिन उद्देश्य नहीं बताया गया है।",
                what_is_missing="For each data type, a clear statement of WHY it is collected and how it will be used.",
                what_is_missing_hi="प्रत्येक डेटा प्रकार के लिए, यह स्पष्ट विवरण कि वह क्यों एकत्र किया जाता है और कैसे उपयोग किया जाएगा।",
                example_good='Purpose of Data Collection / डेटा संग्रह का उद्देश्य:\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n┌─────────────────┬────────────────────────────┐\n│ Data Type       │ Purpose                    │\n├─────────────────┼────────────────────────────┤\n│ Name            │ Account identification     │\n│ Email           │ Order confirmations,       │\n│                 │ password reset             │\n│ Phone           │ Delivery updates, OTP      │\n│ Address         │ Shipping & billing         │\n│ Payment Info    │ Processing transactions    │\n└─────────────────┴────────────────────────────┘',
                example_good_hi='डेटा संग्रह का उद्देश्य:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n┌───────────────┬──────────────────────────┐\n│ डेटा प्रकार    │ उद्देश्य                    │\n├───────────────┼──────────────────────────┤\n│ नाम            │ खाता पहचान               │\n│ ईमेल          │ ऑर्डर पुष्टि, पासवर्ड रीसेट │\n│ फोन           │ डिलीवरी अपडेट, OTP       │\n│ पता           │ शिपिंग और बिलिंग          │\n│ भुगतान जानकारी │ लेनदेन प्रसंस्करण          │\n└───────────────┴──────────────────────────┘',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)(i)",
                    section_title="Purpose of Processing",
                    section_title_hi="प्रसंस्करण का उद्देश्य",
                    summary="The notice must describe the purpose of processing each type of personal data. Data can only be processed for the purpose consented to.",
                    summary_hi="सूचना में प्रत्येक प्रकार के व्यक्तिगत डेटा के प्रसंस्करण का उद्देश्य बताना होगा। डेटा केवल उसी उद्देश्य के लिए प्रसंस्कृत किया जा सकता है जिसके लिए सहमति दी गई है।",
                ),
                fix_instructions=FixInstructions(
                    hindi="हर प्रकार के डेटा के लिए संग्रह का उद्देश्य बताएं।",
                    english="State the purpose for collecting each type of personal data."
                )
            ))

        # Check 4: Retention Period (5 pts)
        if _text_contains(text, RETENTION_KW):
            score += 5
            checks.append({"name": "Retention Period", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Retention Period", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Privacy Policy", severity=Severity.MEDIUM,
                title="Missing data retention period",
                title_hi="डेटा संग्रहण अवधि गायब",
                description="Privacy policy does not mention how long personal data is retained.",
                description_hi="प्राइवेसी पॉलिसी में डेटा कब तक रखा जाएगा, यह नहीं बताया गया।",
                what_exists="No mention of data retention timeline or deletion schedule.",
                what_exists_hi="डेटा संग्रहण समयसीमा या हटाने के शेड्यूल का कोई उल्लेख नहीं।",
                what_is_missing="Specific retention periods for each data type and conditions for data deletion.",
                what_is_missing_hi="प्रत्येक डेटा प्रकार के लिए विशिष्ट संग्रहण अवधि और डेटा हटाने की शर्तें।",
                example_good='Data Retention / डेटा संग्रहण अवधि:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n• Account data: Retained while account is active,\n  deleted within 90 days of account closure\n• Transaction records: 7 years (as required by law)\n• Support tickets: 2 years from resolution\n• Marketing preferences: Until consent is withdrawn\n\nAfter the retention period, data is securely\ndeleted or anonymized.',
                example_good_hi='डेटा संग्रहण अवधि:\n━━━━━━━━━━━━━━━━━━━━━\n• खाता डेटा: खाता सक्रिय रहने तक, बंद होने के\n  90 दिनों के भीतर हटाया जाएगा\n• लेनदेन रिकॉर्ड: 7 वर्ष (कानून अनुसार)\n• सहायता टिकट: समाधान से 2 वर्ष\n• मार्केटिंग: सहमति वापस लेने तक\n\nसंग्रहण अवधि के बाद डेटा सुरक्षित रूप से\nहटाया या गुमनाम किया जाएगा।',
                dpdp_reference=DPDPReference(
                    section="Section 8(7)",
                    section_title="Retention and Erasure",
                    section_title_hi="संग्रहण और मिटाना",
                    summary="Data Fiduciary shall erase personal data when the Data Principal withdraws consent or when the specified purpose is no longer being served — whichever is earlier, unless retention is required by law.",
                    summary_hi="डेटा न्यासी को व्यक्तिगत डेटा तब मिटाना होगा जब डेटा प्रधान सहमति वापस ले ले या जब निर्दिष्ट उद्देश्य पूरा हो जाए — जो भी पहले हो, जब तक कि कानून द्वारा संग्रहण आवश्यक न हो।",
                ),
                fix_instructions=FixInstructions(
                    hindi="बताएं कि डेटा कितने समय तक रखा जाएगा।",
                    english="Specify how long each type of personal data will be retained."
                )
            ))

        # Check 5: Sharing Disclosure (5 pts)
        if _text_contains(text, SHARING_KW):
            score += 5
            checks.append({"name": "Sharing Disclosure", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Sharing Disclosure", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Privacy Policy", severity=Severity.MEDIUM,
                title="Missing third-party sharing disclosure",
                title_hi="तृतीय-पक्ष साझाकरण विवरण गायब",
                description="Privacy policy does not mention if data is shared with third parties.",
                description_hi="प्राइवेसी पॉलिसी में तृतीय पक्षों के साथ डेटा साझा करने का उल्लेख नहीं है।",
                what_exists="No disclosure about data sharing with vendors, partners, or service providers.",
                what_exists_hi="विक्रेताओं, भागीदारों, या सेवा प्रदाताओं के साथ डेटा साझा करने का कोई खुलासा नहीं।",
                what_is_missing="List of third parties with whom data is shared and for what purpose.",
                what_is_missing_hi="तृतीय पक्षों की सूची जिनके साथ डेटा साझा किया जाता है और किस उद्देश्य से।",
                example_good='Data Sharing / डेटा साझाकरण:\n━━━━━━━━━━━━━━━━━━━━━━━\nWe share your data with:\n→ Payment Gateways (Razorpay): To process payments\n→ Shipping Partners (Delhivery): For order delivery\n→ Analytics (Google Analytics): To improve our services\n→ Cloud Storage (AWS): To securely store your data\n\nWe do NOT sell your personal data to any third party.',
                example_good_hi='डेटा साझाकरण:\n━━━━━━━━━━━━━━━━━━━━━━━\nहम आपका डेटा इनके साथ साझा करते हैं:\n→ भुगतान गेटवे (Razorpay): भुगतान प्रसंस्करण के लिए\n→ शिपिंग भागीदार (Delhivery): ऑर्डर डिलीवरी के लिए\n→ एनालिटिक्स (Google Analytics): सेवाओं में सुधार के लिए\n→ क्लाउड स्टोरेज (AWS): डेटा सुरक्षित रखने के लिए\n\nहम किसी तृतीय पक्ष को आपका व्यक्तिगत डेटा नहीं बेचते।',
                dpdp_reference=DPDPReference(
                    section="Section 8(2)",
                    section_title="Obligations of Data Fiduciary",
                    section_title_hi="डेटा न्यासी के दायित्व",
                    summary="Data Fiduciary engaging a Data Processor must do so under a valid contract. The Fiduciary remains responsible for compliance even when processing is outsourced.",
                    summary_hi="डेटा न्यासी जो डेटा प्रोसेसर को नियुक्त करता है, उसे वैध अनुबंध के तहत ऐसा करना होगा। प्रसंस्करण आउटसोर्स होने पर भी न्यासी अनुपालन के लिए जिम्मेदार रहता है।",
                ),
                fix_instructions=FixInstructions(
                    hindi="बताएं कि डेटा किन तृतीय पक्षों के साथ साझा किया जाता है।",
                    english="Disclose whether and with whom personal data is shared."
                )
            ))

        # Check 6: Consent Withdrawal (5 pts)
        if _text_contains(text, CONSENT_WITHDRAWAL_KW):
            score += 5
            checks.append({"name": "Consent Withdrawal", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Consent Withdrawal", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Privacy Policy", severity=Severity.HIGH,
                title="No consent withdrawal mechanism",
                title_hi="सहमति वापसी का तरीका नहीं",
                description="Privacy policy does not explain how users can withdraw their consent.",
                description_hi="प्राइवेसी पॉलिसी में नहीं बताया कि उपयोगकर्ता सहमति कैसे वापस ले सकते हैं।",
                what_exists="No mechanism or process described for withdrawing consent.",
                what_exists_hi="सहमति वापस लेने के लिए कोई तंत्र या प्रक्रिया वर्णित नहीं है।",
                what_is_missing="Clear instructions for withdrawing consent — including email, online form, or account settings option.",
                what_is_missing_hi="सहमति वापस लेने के लिए स्पष्ट निर्देश — ईमेल, ऑनलाइन फॉर्म, या खाता सेटिंग्स विकल्प सहित।",
                example_good='Withdraw Consent / सहमति वापस लें:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\nYou can withdraw your consent at any time by:\n\n1. Email: Send a request to privacy@example.com\n   with subject "Withdraw Consent"\n2. Account Settings: Login → Privacy → Withdraw Consent\n3. Grievance Officer: Contact our Grievance Officer\n\nNote: Withdrawal of consent will not affect the\nlawfulness of processing done before withdrawal.\n\nWe will process your request within 7 working days.',
                example_good_hi='सहमति वापस लें:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\nआप किसी भी समय अपनी सहमति वापस ले सकते हैं:\n\n1. ईमेल: privacy@example.com पर "सहमति वापसी" विषय\n   के साथ अनुरोध भेजें\n2. खाता सेटिंग: लॉगिन → प्राइवेसी → सहमति वापस लें\n3. शिकायत अधिकारी: संपर्क करें\n\nनोट: सहमति वापसी से पहले किए गए प्रसंस्करण\nकी वैधता प्रभावित नहीं होगी।\n\nहम 7 कार्य दिवसों के भीतर आपके अनुरोध पर कार्रवाई करेंगे।',
                dpdp_reference=DPDPReference(
                    section="Section 6(4)",
                    section_title="Right to Withdraw Consent",
                    section_title_hi="सहमति वापस लेने का अधिकार",
                    summary="The Data Principal shall have the right to withdraw consent at any time with the ease of doing so being comparable to the ease with which consent was given.",
                    summary_hi="डेटा प्रधान को किसी भी समय सहमति वापस लेने का अधिकार होगा और ऐसा करने की सुगमता उतनी ही होगी जितनी सहमति देने में थी।",
                ),
                fix_instructions=FixInstructions(
                    hindi="सहमति वापस लेने की प्रक्रिया जोड़ें।",
                    english="Add clear instructions for how users can withdraw their consent."
                )
            ))

        # Check 7: Grievance Contact (10 pts)
        has_grievance = _text_contains(text, GRIEVANCE_KW)
        has_email = bool(_extract_emails(text))
        if has_grievance and has_email:
            score += 10
            checks.append({"name": "Grievance Contact in Policy", "passed": True, "points": 10, "max": 10})
        else:
            pts = 5 if (has_grievance or has_email) else 0
            score += pts
            checks.append({"name": "Grievance Contact in Policy", "passed": False, "points": pts, "max": 10})
            issues.append(Issue(
                category="Privacy Policy", severity=Severity.HIGH,
                title="Incomplete grievance contact in privacy policy",
                title_hi="प्राइवेसी पॉलिसी में अपूर्ण शिकायत संपर्क",
                description="Privacy policy should include a named grievance officer with contact email.",
                description_hi="प्राइवेसी पॉलिसी में शिकायत अधिकारी का नाम और ईमेल होना चाहिए।",
                what_exists="Grievance officer details are incomplete or missing from privacy policy.",
                what_exists_hi="शिकायत अधिकारी का विवरण अपूर्ण है या प्राइवेसी पॉलिसी से गायब है।",
                what_is_missing="Named grievance officer with designation, email, phone, and address.",
                what_is_missing_hi="पदनाम, ईमेल, फोन और पते के साथ नामित शिकायत अधिकारी।",
                example_good='Grievance Officer / शिकायत अधिकारी:\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\nName: Mr. Rajesh Kumar\nDesignation: Grievance Redressal Officer\nEmail: grievance@example.com\nPhone: +91 98765 43210\nAddress: 123 MG Road, 4th Floor,\n         Bengaluru, Karnataka 560001\n\nResponse Time: Within 72 hours of receiving\nyour complaint.',
                example_good_hi='शिकायत अधिकारी:\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\nनाम: श्री राजेश कुमार\nपदनाम: शिकायत निवारण अधिकारी\nईमेल: grievance@example.com\nफोन: +91 98765 43210\nपता: 123 MG रोड, चौथी मंजिल,\n     बेंगलुरु, कर्नाटक 560001\n\nप्रतिक्रिया समय: आपकी शिकायत प्राप्त होने के\n72 घंटे के भीतर।',
                dpdp_reference=DPDPReference(
                    section="Section 8(10)",
                    section_title="Grievance Redressal",
                    section_title_hi="शिकायत निवारण",
                    summary="Data Fiduciary must publish the contact details of a Data Protection Officer or a person to answer questions and grievances from Data Principals.",
                    summary_hi="डेटा न्यासी को डेटा संरक्षण अधिकारी या डेटा प्रधानों के प्रश्नों और शिकायतों का उत्तर देने वाले व्यक्ति का संपर्क विवरण प्रकाशित करना होगा।",
                ),
                fix_instructions=FixInstructions(
                    hindi="शिकायत अधिकारी का नाम और ईमेल प्राइवेसी पॉलिसी में जोड़ें।",
                    english="Add grievance officer name and email address to privacy policy."
                )
            ))

        # Check 8: Children's Data (5 pts)
        if _text_contains(text, CHILDREN_KW):
            score += 5
            checks.append({"name": "Children's Data", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Children's Data", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Privacy Policy", severity=Severity.LOW,
                title="No mention of children's data handling",
                title_hi="बच्चों के डेटा का उल्लेख नहीं",
                description="Privacy policy does not address how children's data is handled.",
                description_hi="प्राइवेसी पॉलिसी में बच्चों के डेटा के बारे में कोई उल्लेख नहीं है।",
                what_exists="No statement about age restrictions or children's data protection.",
                what_exists_hi="आयु प्रतिबंध या बच्चों के डेटा संरक्षण के बारे में कोई विवरण नहीं।",
                what_is_missing="Statement about minimum age, parental consent for minors, and verifiable consent mechanism.",
                what_is_missing_hi="न्यूनतम आयु, नाबालिगों के लिए अभिभावक सहमति, और सत्यापन योग्य सहमति तंत्र का विवरण।",
                example_good="Children's Data / बच्चों का डेटा:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\nOur services are not intended for children\nunder 18 years of age. We do not knowingly\ncollect data from minors.\n\nIf we learn that we have collected personal\ndata from a child without parental consent,\nwe will delete it within 48 hours.\n\nParents/guardians can contact:\nchild-safety@example.com",
                example_good_hi="बच्चों का डेटा:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\nहमारी सेवाएं 18 वर्ष से कम आयु के बच्चों के\nलिए नहीं हैं। हम जानबूझकर नाबालिगों से\nडेटा एकत्र नहीं करते।\n\nयदि हमें पता चलता है कि हमने अभिभावक\nसहमति के बिना किसी बच्चे का डेटा एकत्र\nकिया है, तो 48 घंटे के भीतर हटा दिया जाएगा।\n\nअभिभावक संपर्क कर सकते हैं:\nchild-safety@example.com",
                dpdp_reference=DPDPReference(
                    section="Section 9",
                    section_title="Processing of Children's Data",
                    section_title_hi="बच्चों के डेटा का प्रसंस्करण",
                    summary="Data Fiduciary must obtain verifiable consent from a parent or lawful guardian before processing personal data of a child (under 18). Tracking, behavioural monitoring, and targeted advertising directed at children is prohibited.",
                    summary_hi="डेटा न्यासी को बच्चे (18 वर्ष से कम) के व्यक्तिगत डेटा के प्रसंस्करण से पहले माता-पिता या वैध अभिभावक से सत्यापन योग्य सहमति प्राप्त करनी होगी। बच्चों के लिए ट्रैकिंग, व्यवहार निगरानी और लक्षित विज्ञापन निषिद्ध है।",
                ),
                fix_instructions=FixInstructions(
                    hindi="बताएं कि क्या सेवा बच्चों के लिए है और अभिभावक सहमति प्रक्रिया क्या है।",
                    english="State whether the service is for children and describe parental consent process."
                )
            ))

        # Bonus: Hindi language (5 pts)
        has_hindi = any(ind in text for ind in HINDI_INDICATORS)
        if has_hindi:
            score += 5
            checks.append({"name": "Hindi Language Support", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Hindi Language Support", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Privacy Policy", severity=Severity.MEDIUM,
                title="Privacy policy not available in Hindi",
                title_hi="प्राइवेसी पॉलिसी हिंदी में उपलब्ध नहीं",
                description="DPDP Act requires notices in scheduled languages. Hindi translation is recommended.",
                description_hi="DPDP अधिनियम के तहत अनुसूचित भाषाओं में सूचना आवश्यक है। हिंदी अनुवाद अनुशंसित है।",
                what_exists="Privacy policy is only available in English.",
                what_exists_hi="प्राइवेसी पॉलिसी केवल अंग्रेजी में उपलब्ध है।",
                what_is_missing="Bilingual or Hindi version of the privacy policy accessible from the same page.",
                what_is_missing_hi="उसी पेज से सुलभ प्राइवेसी पॉलिसी का द्विभाषी या हिंदी संस्करण।",
                example_good='Language Toggle / भाषा बदलें:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n[English] [हिंदी] [বাংলা] [தமிழ்]\n\nPrivacy Policy / गोपनीयता नीति\n\nWe collect the following personal data:\nहम निम्नलिखित व्यक्तिगत डेटा एकत्र करते हैं:\n• Name / नाम\n• Email / ईमेल\n• Phone / फोन',
                example_good_hi='भाषा बदलें:\n━━━━━━━━━━━━━━━━━━━━━━━━━━\n[English] [हिंदी] [বাংলা] [தமிழ்]\n\nगोपनीयता नीति\n\nहम निम्नलिखित व्यक्तिगत डेटा एकत्र करते हैं:\n• नाम\n• ईमेल\n• फोन',
                dpdp_reference=DPDPReference(
                    section="Section 5(3)",
                    section_title="Language of Notice",
                    section_title_hi="सूचना की भाषा",
                    summary="Notice must be in clear and plain language, containing the specified particulars. The Central Government may direct notices to be available in languages specified in the Eighth Schedule to the Constitution (22 scheduled languages including Hindi).",
                    summary_hi="सूचना स्पष्ट और सरल भाषा में होनी चाहिए। केंद्र सरकार संविधान की आठवीं अनुसूची में निर्दिष्ट भाषाओं (हिंदी सहित 22 अनुसूचित भाषाओं) में सूचना उपलब्ध कराने का निर्देश दे सकती है।",
                ),
                fix_instructions=FixInstructions(
                    hindi="अपनी प्राइवेसी पॉलिसी का हिंदी अनुवाद करें और वेबसाइट पर जोड़ें।",
                    english="Translate your privacy policy to Hindi and add to website."
                )
            ))

        category = CategoryScore(
            name="Privacy Policy", name_hi="प्राइवेसी पॉलिसी",
            score=score, max_score=self.MAX_SCORE, checks=checks
        )
        return category, issues
