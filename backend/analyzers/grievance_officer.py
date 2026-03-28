import re
from bs4 import BeautifulSoup
from typing import Optional
from models import Issue, Severity, FixInstructions, CategoryScore, DPDPReference

EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_PATTERN = re.compile(r'(?:\+91[\s-]?)?(?:\d[\s-]?){10}')
PINCODE_PATTERN = re.compile(r'\b\d{6}\b')
ADDRESS_KEYWORDS = ["address","office","registered","पता","कार्यालय","floor","building","road","street","nagar","colony","sector","plot","tower","block"]
GRIEVANCE_KEYWORDS = ["grievance","grievance officer","complaint","redressal","शिकायत अधिकारी","ग्रिवांस","शिकायत","nodal officer","data protection officer","dpo"]
SLA_KEYWORDS = ["within","hours","days","business days","working days","response time","turnaround","resolve","घंटे","दिन","कार्य दिवस","24 hours","48 hours","72 hours","7 days","15 days","30 days"]

class GrievanceOfficerAnalyzer:
    MAX_SCORE = 30

    def analyze(self, contact_html: Optional[str], privacy_html: Optional[str]) -> tuple[CategoryScore, list[Issue]]:
        issues, checks, score = [], [], 0
        texts = []
        if contact_html:
            texts.append(BeautifulSoup(contact_html, "lxml").get_text(separator=" ", strip=True))
        if privacy_html:
            texts.append(BeautifulSoup(privacy_html, "lxml").get_text(separator=" ", strip=True))
        combined_text = " ".join(texts)

        if contact_html:
            score += 5; checks.append({"name": "Contact Page Presence", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Contact Page Presence", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Grievance Officer", severity=Severity.HIGH,
                title="No contact/grievance page found", title_hi="कोई संपर्क/शिकायत पेज नहीं मिला",
                description="Website does not have a dedicated contact or grievance page.",
                description_hi="वेबसाइट पर कोई समर्पित संपर्क या शिकायत पेज नहीं है।",
                what_exists="No /contact, /grievance, or /complaint page found on website.",
                what_exists_hi="वेबसाइट पर कोई /contact, /grievance, या /complaint पेज नहीं मिला।",
                what_is_missing="A dedicated page with grievance officer name, email, phone, address, and response SLA.",
                what_is_missing_hi="शिकायत अधिकारी का नाम, ईमेल, फोन, पता, और प्रतिक्रिया SLA वाला एक समर्पित पेज।",
                example_good='Contact & Grievance / संपर्क और शिकायत:\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\nGrievance Redressal Officer:\n  Name: Mr. Amit Sharma\n  Email: grievance@example.com\n  Phone: +91 98765 43210\n  Address: 456 Park Street, 2nd Floor,\n           New Delhi 110001\n\n  Response Time: Within 72 hours\n  Resolution: Within 30 days\n\nFor general queries: support@example.com',
                dpdp_reference=DPDPReference(
                    section="Section 8(10)", section_title="Grievance Redressal", section_title_hi="शिकायत निवारण",
                    summary="Data Fiduciary must publish contact details of a Data Protection Officer or grievance officer who can answer questions from Data Principals.",
                    summary_hi="डेटा न्यासी को डेटा संरक्षण अधिकारी या शिकायत अधिकारी का संपर्क विवरण प्रकाशित करना होगा।",
                ),
                fix_instructions=FixInstructions(hindi="एक संपर्क/शिकायत पेज बनाएं जिसमें शिकायत अधिकारी का विवरण हो।", english="Create a dedicated contact/grievance page with grievance officer details.")
            ))

        if not combined_text:
            return CategoryScore(name="Grievance Officer", name_hi="शिकायत अधिकारी", score=score, max_score=self.MAX_SCORE, checks=checks), issues

        emails = EMAIL_PATTERN.findall(combined_text)
        relevant_emails = [e for e in emails if not any(skip in e.lower() for skip in ["noreply","no-reply","donotreply","newsletter"])]
        grievance_emails = [e for e in relevant_emails if any(kw in e.lower() for kw in ["grievance","complaint","support","help","dpo","privacy","legal"])]

        if grievance_emails:
            score += 10; checks.append({"name": "Grievance Email", "passed": True, "points": 10, "max": 10})
        elif relevant_emails:
            score += 5; checks.append({"name": "Grievance Email", "passed": False, "points": 5, "max": 10})
            issues.append(Issue(
                category="Grievance Officer", severity=Severity.MEDIUM,
                title="No dedicated grievance email found", title_hi="समर्पित शिकायत ईमेल नहीं मिला",
                description="Contact emails exist but no dedicated grievance email.",
                description_hi="संपर्क ईमेल मौजूद हैं लेकिन समर्पित शिकायत ईमेल नहीं है।",
                what_exists=f"Found general emails: {', '.join(relevant_emails[:3])}",
                what_exists_hi=f"सामान्य ईमेल मिले: {', '.join(relevant_emails[:3])}",
                what_is_missing="A dedicated grievance email like grievance@yourdomain.com",
                what_is_missing_hi="grievance@yourdomain.com जैसा समर्पित शिकायत ईमेल",
                example_good='Grievance Officer Contact:\n  Email: grievance@yourdomain.com\n  (Not: info@ or contact@ — use a dedicated address)',
                dpdp_reference=DPDPReference(section="Section 8(10)", section_title="Grievance Redressal", section_title_hi="शिकायत निवारण",
                    summary="A dedicated grievance contact ensures Data Principals can easily raise concerns about their data processing.",
                    summary_hi="एक समर्पित शिकायत संपर्क यह सुनिश्चित करता है कि डेटा प्रधान अपने डेटा प्रसंस्करण के बारे में आसानी से चिंताएं उठा सकें।"),
                fix_instructions=FixInstructions(hindi="grievance@yourdomain.com जैसा समर्पित शिकायत ईमेल बनाएं।", english="Create a dedicated grievance email like grievance@yourdomain.com.")
            ))
        else:
            checks.append({"name": "Grievance Email", "passed": False, "points": 0, "max": 10})
            issues.append(Issue(
                category="Grievance Officer", severity=Severity.CRITICAL,
                title="No contact email found", title_hi="कोई संपर्क ईमेल नहीं मिला",
                description="No email address found on contact or privacy policy pages.",
                description_hi="संपर्क या प्राइवेसी पॉलिसी पेज पर कोई ईमेल नहीं मिला।",
                what_exists="No email address found anywhere on contact or privacy pages.",
                what_exists_hi="संपर्क या प्राइवेसी पेज पर कहीं भी कोई ईमेल नहीं मिला।",
                what_is_missing="At minimum: grievance officer email, ideally with name, phone, and address.",
                what_is_missing_hi="कम से कम: शिकायत अधिकारी ईमेल, आदर्श रूप से नाम, फोन और पते के साथ।",
                example_good='Grievance Officer / शिकायत अधिकारी:\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\nName: [Officer Name]\nEmail: grievance@yourdomain.com\nPhone: +91 XXXXX XXXXX',
                dpdp_reference=DPDPReference(section="Section 8(10)", section_title="Grievance Redressal", section_title_hi="शिकायत निवारण",
                    summary="Mandatory requirement — Data Fiduciary must publish grievance officer contact details.",
                    summary_hi="अनिवार्य आवश्यकता — डेटा न्यासी को शिकायत अधिकारी का संपर्क विवरण प्रकाशित करना होगा।"),
                fix_instructions=FixInstructions(hindi="शिकायत अधिकारी का ईमेल संपर्क पेज और प्राइवेसी पॉलिसी में जोड़ें।", english="Add grievance officer email to contact page and privacy policy.")
            ))

        phones = PHONE_PATTERN.findall(combined_text)
        if phones:
            score += 5; checks.append({"name": "Phone Number", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Phone Number", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Grievance Officer", severity=Severity.LOW,
                title="No phone number found", title_hi="कोई फोन नंबर नहीं मिला",
                description="No contact phone number found.",
                description_hi="कोई संपर्क फोन नंबर नहीं मिला।",
                what_exists="No phone number on contact or privacy pages.", what_exists_hi="संपर्क या प्राइवेसी पेज पर कोई फोन नंबर नहीं।",
                what_is_missing="Grievance officer phone number.", what_is_missing_hi="शिकायत अधिकारी का फोन नंबर।",
                example_good='Phone: +91 98765 43210\n(Mon-Sat, 10 AM - 6 PM IST)',
                dpdp_reference=DPDPReference(section="Section 8(10)", section_title="Grievance Redressal", section_title_hi="शिकायत निवारण",
                    summary="While email is the minimum, providing a phone number improves accessibility for Data Principals.",
                    summary_hi="ईमेल न्यूनतम है, लेकिन फोन नंबर प्रदान करने से डेटा प्रधानों के लिए पहुंच बेहतर होती है।"),
                fix_instructions=FixInstructions(hindi="शिकायत अधिकारी का फोन नंबर जोड़ें।", english="Add a contact phone number for the grievance officer.")
            ))

        has_address = bool(PINCODE_PATTERN.search(combined_text)) or any(kw in combined_text.lower() for kw in ADDRESS_KEYWORDS)
        if has_address:
            score += 5; checks.append({"name": "Physical Address", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Physical Address", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Grievance Officer", severity=Severity.MEDIUM,
                title="No physical address found", title_hi="कोई भौतिक पता नहीं मिला",
                description="Registered office address not found.", description_hi="पंजीकृत कार्यालय का पता नहीं मिला।",
                what_exists="No physical address found on contact or privacy pages.", what_exists_hi="संपर्क या प्राइवेसी पेज पर कोई भौतिक पता नहीं।",
                what_is_missing="Registered office address with pincode.", what_is_missing_hi="पिनकोड सहित पंजीकृत कार्यालय का पता।",
                example_good='Registered Office:\n  Example Pvt. Ltd.\n  123 MG Road, 4th Floor\n  Bengaluru, Karnataka 560001',
                dpdp_reference=DPDPReference(section="Section 8(10)", section_title="Grievance Redressal", section_title_hi="शिकायत निवारण",
                    summary="Physical address establishes legal presence and aids in formal grievance filings.",
                    summary_hi="भौतिक पता कानूनी उपस्थिति स्थापित करता है और औपचारिक शिकायत दाखिल करने में सहायता करता है।"),
                fix_instructions=FixInstructions(hindi="पंजीकृत कार्यालय का पता संपर्क पेज पर जोड़ें।", english="Add registered office address to the contact page.")
            ))

        has_sla = any(kw in combined_text.lower() for kw in SLA_KEYWORDS)
        if has_sla:
            score += 5; checks.append({"name": "Response SLA", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Response SLA", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Grievance Officer", severity=Severity.LOW,
                title="No response time commitment", title_hi="प्रतिक्रिया समय की प्रतिबद्धता नहीं",
                description="No mention of expected response time.", description_hi="अपेक्षित प्रतिक्रिया समय का उल्लेख नहीं है।",
                what_exists="No response time or SLA mentioned for grievance resolution.", what_exists_hi="शिकायत समाधान के लिए कोई प्रतिक्रिया समय या SLA उल्लेख नहीं।",
                what_is_missing="Stated response time (e.g., 'within 72 hours') and resolution timeline.", what_is_missing_hi="घोषित प्रतिक्रिया समय (जैसे '72 घंटे के भीतर') और समाधान समयसीमा।",
                example_good='Grievance Response Timeline:\n  → Acknowledgment: Within 24 hours\n  → Initial response: Within 72 hours\n  → Resolution: Within 30 days',
                example_good_hi='शिकायत प्रतिक्रिया समयसीमा:\n  → पावती: 24 घंटे के भीतर\n  → प्रारंभिक प्रतिक्रिया: 72 घंटे के भीतर\n  → समाधान: 30 दिनों के भीतर',
                dpdp_reference=DPDPReference(section="Section 8(10)", section_title="Grievance Redressal", section_title_hi="शिकायत निवारण",
                    summary="While the Act doesn't mandate specific SLAs, stating response times demonstrates good faith compliance and builds trust.",
                    summary_hi="अधिनियम विशिष्ट SLA अनिवार्य नहीं करता, लेकिन प्रतिक्रिया समय बताना सद्भावना अनुपालन दर्शाता है।"),
                fix_instructions=FixInstructions(hindi="शिकायत प्रतिक्रिया समय बताएं (जैसे '72 घंटे में')।", english="State your grievance response time (e.g., 'within 72 hours').")
            ))

        return CategoryScore(name="Grievance Officer", name_hi="शिकायत अधिकारी", score=score, max_score=self.MAX_SCORE, checks=checks), issues
