import re
from bs4 import BeautifulSoup
from typing import Optional
from models import Issue, Severity, FixInstructions, CategoryScore, DPDPReference

LEGAL_JARGON = ["hereinafter","pursuant to","notwithstanding","aforementioned","heretofore","herein","hereof","thereof","whereby","wherein","shall be deemed","in the event that","subject to the provisions","without prejudice","mutatis mutandis","inter alia"]

class NoticeClarityAnalyzer:
    MAX_SCORE = 20

    def analyze(self, privacy_html: Optional[str]) -> tuple[CategoryScore, list[Issue]]:
        issues, checks, score = [], [], 0
        if not privacy_html:
            checks.append({"name": "Plain Language", "passed": False, "points": 0, "max": 10})
            return CategoryScore(name="Notice Clarity", name_hi="सूचना स्पष्टता", score=0, max_score=self.MAX_SCORE, checks=checks), issues

        soup = BeautifulSoup(privacy_html, "lxml")
        text = soup.get_text(separator=" ", strip=True)
        words = text.split()
        word_count = len(words)

        jargon_found = [j for j in LEGAL_JARGON if j.lower() in text.lower()]
        jargon_density = len(jargon_found) / max(word_count, 1) * 1000

        if jargon_density < 2:
            score += 10
            checks.append({"name": "Plain Language", "passed": True, "points": 10, "max": 10})
        elif jargon_density < 5:
            score += 5
            checks.append({"name": "Plain Language", "passed": False, "points": 5, "max": 10})
            issues.append(Issue(
                category="Notice Clarity", severity=Severity.MEDIUM,
                title="Some legal jargon detected", title_hi="कुछ कानूनी शब्दजाल मिले",
                description=f"Privacy policy contains legal terms: {', '.join(jargon_found[:3])}",
                description_hi="प्राइवेसी पॉलिसी में कानूनी शब्द हैं।",
                what_exists=f"Found legal jargon: {', '.join(jargon_found[:5])}",
                what_exists_hi=f"कानूनी शब्दजाल मिले: {', '.join(jargon_found[:5])}",
                what_is_missing="Simple, everyday language that any user can understand.",
                what_is_missing_hi="सरल, रोजमर्रा की भाषा जो कोई भी उपयोगकर्ता समझ सके।",
                example_good='Wrong:  "Hereinafter referred to as the Party\n         of the First Part, pursuant to..."\n\nRight:  "In this policy, \'we\' means Example Ltd.\n         We explain how we use your data."',
                example_good_hi='गलत:  "यतः और तत्पश्चात् उक्त पक्षकार द्वारा..."\n\nसही:  "इस नीति में \'हम\' का मतलब Example Ltd. है।\n       हम बताते हैं कि हम आपके डेटा का उपयोग कैसे करते हैं।"',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)", section_title="Clear and Plain Language", section_title_hi="स्पष्ट और सरल भाषा",
                    summary="Every notice must be in clear and plain language so that the Data Principal can understand what data is being collected and why.",
                    summary_hi="प्रत्येक सूचना स्पष्ट और सरल भाषा में होनी चाहिए ताकि डेटा प्रधान समझ सके कि कौन सा डेटा एकत्र किया जा रहा है और क्यों।",
                ),
                fix_instructions=FixInstructions(hindi="कानूनी शब्दों को सरल भाषा में बदलें।", english="Replace legal jargon with plain language equivalents.")
            ))
        else:
            checks.append({"name": "Plain Language", "passed": False, "points": 0, "max": 10})
            issues.append(Issue(
                category="Notice Clarity", severity=Severity.HIGH,
                title="Heavy legal jargon in privacy policy", title_hi="प्राइवेसी पॉलिसी में अत्यधिक कानूनी शब्दजाल",
                description="Privacy policy is filled with complex legal language.",
                description_hi="प्राइवेसी पॉलिसी जटिल कानूनी भाषा से भरी है।",
                what_exists=f"Heavy legal jargon ({len(jargon_found)} instances): {', '.join(jargon_found[:5])}...",
                what_exists_hi=f"अत्यधिक कानूनी शब्दजाल ({len(jargon_found)} बार): {', '.join(jargon_found[:5])}...",
                what_is_missing="Entire policy should be rewritten in plain, conversational language.",
                what_is_missing_hi="पूरी नीति सरल, बातचीत की भाषा में फिर से लिखी जानी चाहिए।",
                example_good='Replace:\n  "pursuant to" → "under" / "as per"\n  "hereinafter" → (remove, use plain names)\n  "notwithstanding" → "even if" / "regardless"\n  "aforementioned" → "the above" / (name it directly)',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)", section_title="Clear and Plain Language", section_title_hi="स्पष्ट और सरल भाषा",
                    summary="Notice must be in clear and plain language, understandable by the average Data Principal.",
                    summary_hi="सूचना स्पष्ट और सरल भाषा में होनी चाहिए, औसत डेटा प्रधान द्वारा समझने योग्य।",
                ),
                fix_instructions=FixInstructions(hindi="प्राइवेसी पॉलिसी को सरल भाषा में दोबारा लिखें।", english="Rewrite privacy policy in plain, simple language.")
            ))

        headings = soup.find_all(re.compile(r"h[1-6]"))
        has_summary = any(any(kw in h.get_text(strip=True).lower() for kw in ["summary","overview","key points","at a glance","सारांश","मुख्य बिंदु"]) for h in headings)
        lists = soup.find_all(["ul", "ol"])

        if has_summary or word_count < 500:
            score += 5
            checks.append({"name": "Concise Format", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Concise Format", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Notice Clarity", severity=Severity.LOW,
                title="No concise summary in privacy policy", title_hi="प्राइवेसी पॉलिसी में संक्षिप्त सारांश नहीं",
                description="Consider adding a short summary section at the top.",
                description_hi="शीर्ष पर एक संक्षिप्त सारांश जोड़ने पर विचार करें।",
                what_exists=f"Policy is {word_count} words long with no summary section at the top.",
                what_exists_hi=f"नीति {word_count} शब्दों लंबी है और शीर्ष पर कोई सारांश नहीं है।",
                what_is_missing="A 'Key Points' or 'Summary' section at the top of the policy.",
                what_is_missing_hi="नीति के शीर्ष पर 'मुख्य बिंदु' या 'सारांश' अनुभाग।",
                example_good='📋 Key Points at a Glance / मुख्य बिंदु:\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n✓ We collect: Name, email, phone\n✓ Purpose: Order processing & support\n✓ Sharing: Payment & delivery partners only\n✓ Retention: 2 years after last activity\n✓ Your rights: Access, correct, delete, withdraw consent\n✓ Contact: grievance@example.com\n\n[Read Full Policy Below ↓]',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)", section_title="Notice", section_title_hi="सूचना",
                    summary="Notice should be clear and accessible. A summary helps ensure Data Principals actually read and understand the key terms.",
                    summary_hi="सूचना स्पष्ट और सुलभ होनी चाहिए। सारांश यह सुनिश्चित करने में मदद करता है कि डेटा प्रधान मुख्य शर्तें पढ़ें और समझें।",
                ),
                fix_instructions=FixInstructions(hindi="प्राइवेसी पॉलिसी की शुरुआत में मुख्य बिंदुओं का सारांश जोड़ें।", english="Add a 'Key Points' summary section at the top of your privacy policy.")
            ))

        has_structured = len(headings) >= 3 or len(lists) > 0
        if has_structured:
            score += 5
            checks.append({"name": "Key Points Highlighted", "passed": True, "points": 5, "max": 5})
        else:
            checks.append({"name": "Key Points Highlighted", "passed": False, "points": 0, "max": 5})
            issues.append(Issue(
                category="Notice Clarity", severity=Severity.LOW,
                title="Key points not clearly structured", title_hi="मुख्य बिंदु स्पष्ट रूप से संरचित नहीं",
                description="Privacy policy should use headings and bullet points.",
                description_hi="प्राइवेसी पॉलिसी में शीर्षक और बुलेट पॉइंट्स का उपयोग करें।",
                what_exists="Policy is a wall of text with no headings, sections, or bullet points.",
                what_exists_hi="नीति बिना शीर्षक, अनुभाग, या बुलेट पॉइंट्स के पाठ की दीवार है।",
                what_is_missing="Clear section headings (H2/H3) and bullet points for key information.",
                what_is_missing_hi="मुख्य जानकारी के लिए स्पष्ट अनुभाग शीर्षक (H2/H3) और बुलेट पॉइंट्स।",
                example_good='Recommended structure:\n\n<h2>1. What Data We Collect</h2>\n  • Name, Email, Phone...\n\n<h2>2. Why We Collect It</h2>\n  • Account management...\n\n<h2>3. How Long We Keep It</h2>\n  • Active accounts: while active...\n\n<h2>4. Your Rights</h2>\n  • Access, correct, delete...\n\n<h2>5. Grievance Officer</h2>\n  • Name, email, phone...',
                dpdp_reference=DPDPReference(
                    section="Section 5(1)", section_title="Notice", section_title_hi="सूचना",
                    summary="Structured, well-organized notices help meet the 'clear and plain language' requirement of the Act.",
                    summary_hi="संरचित, सुव्यवस्थित सूचनाएं अधिनियम की 'स्पष्ट और सरल भाषा' आवश्यकता को पूरा करने में मदद करती हैं।",
                ),
                fix_instructions=FixInstructions(hindi="डेटा प्रकार, उद्देश्य, अधिकारों के लिए स्पष्ट शीर्षक जोड़ें।", english="Add clear headings for data types, purposes, and user rights.")
            ))

        return CategoryScore(name="Notice Clarity", name_hi="सूचना स्पष्टता", score=score, max_score=self.MAX_SCORE, checks=checks), issues
