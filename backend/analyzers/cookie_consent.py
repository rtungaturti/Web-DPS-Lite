import re
from bs4 import BeautifulSoup
from typing import Optional
from models import Issue, Severity, FixInstructions, CategoryScore, DPDPReference

COOKIE_BANNER_IDS = ["cookie-banner","cookie-consent","cookie-notice","cookie-bar","gdpr-banner","consent-banner","cookie-popup","cookie-modal","cc-banner","cookiefirst","onetrust-banner","cookie-law-info"]
COOKIE_BANNER_CLASSES = ["cookie-banner","cookie-consent","cookie-notice","cookie-bar","gdpr-banner","consent-banner","cookie-popup","cc-banner","cookie-container","cookie-wrapper","consent-wrapper","cookieconsent","cookie-law","cookie-notification"]
COOKIE_TEXT_KW = ["cookie","cookies","कुकी","कुकीज़","we use cookies","this site uses cookies"]
OPT_OUT_KW = ["reject","decline","refuse","deny","opt out","opt-out","reject all","decline all","necessary only","essential only","अस्वीकार"]
CONSENT_SCRIPTS = ["cookieconsent","onetrust","cookiebot","klaro","cookie-script","complianz","termly","iubenda","quantcast","consentmanager"]

class CookieConsentAnalyzer:
    MAX_SCORE = 30

    def analyze(self, homepage_html: Optional[str]) -> tuple[CategoryScore, list[Issue]]:
        issues, checks, score = [], [], 0
        if not homepage_html:
            checks.append({"name": "Cookie Banner Presence", "passed": False, "points": 0, "max": 10})
            return CategoryScore(name="Cookie Consent", name_hi="कुकी कंसेंट", score=0, max_score=self.MAX_SCORE, checks=checks), issues

        soup = BeautifulSoup(homepage_html, "lxml")
        html_lower = homepage_html.lower()
        text = soup.get_text(separator=" ", strip=True).lower()

        banner_found = False
        for bid in COOKIE_BANNER_IDS:
            if soup.find(id=re.compile(bid, re.I)): banner_found = True; break
        if not banner_found:
            for bcls in COOKIE_BANNER_CLASSES:
                if soup.find(class_=re.compile(bcls, re.I)): banner_found = True; break
        if not banner_found:
            for script in soup.find_all("script", src=True):
                if any(cs in script["src"].lower() for cs in CONSENT_SCRIPTS): banner_found = True; break
        if not banner_found and any(kw in text for kw in COOKIE_TEXT_KW):
            banner_found = True

        if banner_found:
            score += 10
            checks.append({"name": "Cookie Banner Presence", "passed": True, "points": 10, "max": 10})
        else:
            checks.append({"name": "Cookie Banner Presence", "passed": False, "points": 0, "max": 10})
            issues.append(Issue(
                category="Cookie Consent", severity=Severity.HIGH,
                title="Cookie consent banner not found", title_hi="कुकी कंसेंट बैनर नहीं मिला",
                description="No cookie consent banner detected on homepage.",
                description_hi="होमपेज पर कोई कुकी कंसेंट बैनर नहीं मिला।",
                what_exists="Website loads cookies/trackers without informing the user or seeking consent.",
                what_exists_hi="वेबसाइट उपयोगकर्ता को सूचित किए बिना या सहमति लिए बिना कुकीज/ट्रैकर्स लोड करती है।",
                what_is_missing="A cookie consent banner that appears on first visit with Accept/Reject options.",
                what_is_missing_hi="पहली विज़िट पर स्वीकार/अस्वीकार विकल्पों के साथ एक कुकी कंसेंट बैनर।",
                example_good='┌─────────────────────────────────────────────────┐\n│  🍪 Cookie Consent / कुकी सहमति                 │\n│                                                  │\n│  We use cookies to improve your experience.      │\n│  हम आपके अनुभव को बेहतर बनाने के लिए कुकीज़       │\n│  का उपयोग करते हैं।                               │\n│                                                  │\n│  • Essential: Required for site functionality     │\n│  • Analytics: Help us improve (optional)          │\n│  • Marketing: Personalized ads (optional)         │\n│                                                  │\n│  [Accept All]  [Reject Non-Essential]  [Settings] │\n│                                                  │\n│  Read our Cookie Policy → /cookie-policy          │\n└─────────────────────────────────────────────────┘',
                example_good_hi='┌─────────────────────────────────────────────────┐\n│  🍪 कुकी सहमति                                   │\n│                                                  │\n│  हम आपके अनुभव को बेहतर बनाने के लिए कुकीज़       │\n│  का उपयोग करते हैं।                               │\n│                                                  │\n│  • आवश्यक: साइट कार्यक्षमता के लिए               │\n│  • एनालिटिक्स: सुधार में मदद (वैकल्पिक)          │\n│  • मार्केटिंग: व्यक्तिगत विज्ञापन (वैकल्पिक)     │\n│                                                  │\n│  [सभी स्वीकारें]  [गैर-आवश्यक अस्वीकारें] [सेटिंग्स]│\n└─────────────────────────────────────────────────┘',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)", section_title="Notice and Consent", section_title_hi="सूचना और सहमति",
                    summary="Before processing personal data, the Data Fiduciary must give notice and obtain consent. Cookies that track user behavior constitute personal data processing.",
                    summary_hi="व्यक्तिगत डेटा के प्रसंस्करण से पहले, डेटा न्यासी को सूचना देनी होगी और सहमति प्राप्त करनी होगी। उपयोगकर्ता व्यवहार को ट्रैक करने वाली कुकीज़ व्यक्तिगत डेटा प्रसंस्करण हैं।",
                ),
                fix_instructions=FixInstructions(
                    hindi="कुकी कंसेंट बैनर जोड़ें जो उपयोगकर्ता को कुकी स्वीकार या अस्वीकार करने का विकल्प दे।",
                    english="Add a cookie consent banner that allows users to accept or reject cookies."
                )
            ))

        has_opt_out = any(kw in html_lower for kw in OPT_OUT_KW)
        if has_opt_out:
            score += 10
            checks.append({"name": "Opt-Out Option", "passed": True, "points": 10, "max": 10})
        else:
            checks.append({"name": "Opt-Out Option", "passed": False, "points": 0, "max": 10})
            if banner_found:
                issues.append(Issue(
                    category="Cookie Consent", severity=Severity.HIGH,
                    title="No cookie opt-out option", title_hi="कुकी अस्वीकार का विकल्प नहीं",
                    description="Cookie banner does not provide an option to reject non-essential cookies.",
                    description_hi="कुकी बैनर में गैर-आवश्यक कुकीज़ को अस्वीकार करने का विकल्प नहीं है।",
                    what_exists="Cookie banner shows only an 'Accept' button with no way to decline.",
                    what_exists_hi="कुकी बैनर केवल 'स्वीकार करें' बटन दिखाता है, अस्वीकार करने का कोई तरीका नहीं।",
                    what_is_missing="A clearly visible 'Reject All' or 'Necessary Only' button alongside Accept.",
                    what_is_missing_hi="स्वीकार के साथ स्पष्ट रूप से दिखाई देने वाला 'सभी अस्वीकारें' या 'केवल आवश्यक' बटन।",
                    example_good='Current (Wrong):       Correct:\n┌──────────────┐      ┌──────────────────────────┐\n│  [Accept] ✗  │  →   │  [Accept All] [Reject All]│\n└──────────────┘      └──────────────────────────┘\n\nBoth buttons must be equally prominent.\nReject should NOT be hidden in settings.',
                    example_good_hi='वर्तमान (गलत):        सही:\n┌──────────────┐      ┌──────────────────────────────┐\n│ [स्वीकार] ✗  │  →   │ [सभी स्वीकारें] [सभी अस्वीकारें]│\n└──────────────┘      └──────────────────────────────┘\n\nदोनों बटन समान रूप से प्रमुख होने चाहिए।',
                    dpdp_reference=DPDPReference(
                        section="Section 6(1)", section_title="Free, Informed, and Specific Consent", section_title_hi="स्वतंत्र, सूचित, और विशिष्ट सहमति",
                        summary="Consent must be free, specific, informed, unconditional, and an unambiguous indication of the Data Principal's wishes — by a clear affirmative action.",
                        summary_hi="सहमति स्वतंत्र, विशिष्ट, सूचित, बिना शर्त और डेटा प्रधान की इच्छा का स्पष्ट संकेत होनी चाहिए।",
                    ),
                    fix_instructions=FixInstructions(hindi="कुकी बैनर में 'सभी अस्वीकार करें' बटन जोड़ें।", english="Add a 'Reject All' button to your cookie banner.")
                ))

        pre_ticked = False
        for inp in soup.find_all("input", type="checkbox"):
            if inp.has_attr("checked"):
                parent_text = inp.parent.get_text(strip=True).lower() if inp.parent else ""
                if any(kw in parent_text for kw in ["cookie","consent","analytics","marketing","कुकी"]):
                    pre_ticked = True; break

        if not pre_ticked:
            score += 5
            checks.append({"name": "No Pre-Ticked Boxes", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "No Pre-Ticked Boxes", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Cookie Consent", severity=Severity.MEDIUM,
                title="Pre-ticked consent boxes detected", title_hi="पहले से टिक किए गए सहमति बॉक्स मिले",
                description="Cookie consent checkboxes should not be pre-checked.",
                description_hi="कुकी कंसेंट चेकबॉक्स पहले से चेक नहीं होने चाहिए।",
                what_exists='<input type="checkbox" checked> Analytics cookies ← Pre-ticked!',
                what_exists_hi='<input type="checkbox" checked> एनालिटिक्स कुकीज़ ← पहले से टिक!',
                what_is_missing="All optional cookie checkboxes must be unchecked by default.",
                what_is_missing_hi="सभी वैकल्पिक कुकी चेकबॉक्स डिफ़ॉल्ट रूप से अनचेक्ड होने चाहिए।",
                example_good='Wrong:  ☑ Analytics cookies (pre-ticked)\nRight:  ☐ Analytics cookies (user must tick)',
                example_good_hi='गलत:  ☑ एनालिटिक्स कुकीज़ (पहले से टिक)\nसही:  ☐ एनालिटिक्स कुकीज़ (उपयोगकर्ता को टिक करना होगा)',
                dpdp_reference=DPDPReference(
                    section="Section 6(1)", section_title="Clear Affirmative Action", section_title_hi="स्पष्ट सकारात्मक कार्रवाई",
                    summary="Consent must be by clear affirmative action. Pre-ticked boxes, silence, or inactivity do not constitute valid consent.",
                    summary_hi="सहमति स्पष्ट सकारात्मक कार्रवाई द्वारा होनी चाहिए। पहले से टिक किए गए बॉक्स, मौन या निष्क्रियता मान्य सहमति नहीं है।",
                ),
                fix_instructions=FixInstructions(hindi="सभी कुकी कंसेंट चेकबॉक्स को डिफ़ॉल्ट रूप से अनचेक्ड रखें।", english="Ensure all cookie consent checkboxes are unchecked by default.")
            ))

        has_policy_link = False
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"].lower()
            text_a = a_tag.get_text(strip=True).lower()
            if any(kw in href or kw in text_a for kw in ["privacy","cookie-policy","cookie policy","गोपनीयता"]):
                has_policy_link = True; break
        if has_policy_link:
            score += 5
            checks.append({"name": "Link to Policy", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Link to Policy", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Cookie Consent", severity=Severity.LOW,
                title="No link to cookie/privacy policy from banner", title_hi="बैनर से कुकी/प्राइवेसी पॉलिसी का लिंक नहीं",
                description="Cookie banner should link to detailed cookie or privacy policy.",
                description_hi="कुकी बैनर में विस्तृत कुकी या प्राइवेसी पॉलिसी का लिंक होना चाहिए।",
                what_exists="Cookie banner has no link to a detailed policy explaining cookie usage.",
                what_exists_hi="कुकी बैनर में कुकी उपयोग की विस्तृत नीति का कोई लिंक नहीं है।",
                what_is_missing="A hyperlink to the full cookie or privacy policy within the banner text.",
                what_is_missing_hi="बैनर टेक्स्ट में पूर्ण कुकी या प्राइवेसी पॉलिसी का हाइपरलिंक।",
                example_good='Read our <a href="/cookie-policy">Cookie Policy</a>\nfor details on how we use cookies.',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)", section_title="Notice", section_title_hi="सूचना",
                    summary="Notice must provide sufficient detail about data processing; a link to the full policy supplements the banner summary.",
                    summary_hi="सूचना में डेटा प्रसंस्करण के बारे में पर्याप्त विवरण होना चाहिए।",
                ),
                fix_instructions=FixInstructions(hindi="कुकी बैनर में प्राइवेसी पॉलिसी का लिंक जोड़ें।", english="Add a link to your privacy/cookie policy in the cookie banner.")
            ))

        return CategoryScore(name="Cookie Consent", name_hi="कुकी कंसेंट", score=score, max_score=self.MAX_SCORE, checks=checks), issues
