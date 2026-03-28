"""
Hindi PDF Report Generator for Web-DPS Lite.

Generates a complete DPDP compliance report in Hindi using fpdf2 with
Noto Sans Devanagari font for full Unicode Hindi support.
"""

import os
import re
import logging
from datetime import datetime
from fpdf import FPDF
from typing import Optional

logger = logging.getLogger(__name__)


def _sanitize_for_pdf(text: str) -> str:
    """Remove emoji and unsupported Unicode characters for PDF rendering."""
    # Remove emoji (U+1F000 and above, plus common symbols)
    text = re.sub(r'[\U0001F000-\U0001FFFF]', '', text)
    # Replace common symbols that may not be in the font
    text = text.replace('→', '->')
    text = text.replace('━', '-')
    text = text.replace('┌', '+').replace('┐', '+').replace('└', '+').replace('┘', '+')
    text = text.replace('├', '+').replace('┤', '+').replace('┼', '+')
    text = text.replace('│', '|').replace('─', '-')
    return text

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
FONT_REGULAR = os.path.join(FONT_DIR, "NotoSansDevanagari-Regular.ttf")
FONT_BOLD = os.path.join(FONT_DIR, "NotoSansDevanagari-Bold.ttf")

SEVERITY_MAP = {
    "CRITICAL": "गंभीर",
    "HIGH": "उच्च",
    "MEDIUM": "मध्यम",
    "LOW": "निम्न",
    "INFO": "सूचना",
}

GRADE_MAP = {
    "A": "A (DPDP तैयार)",
    "B": "B (DPDP अनुपालित)",
    "C": "C (सुधार आवश्यक)",
    "D": "D (अनुपालित नहीं)",
}


class HindiReport(FPDF):
    def __init__(self, result: dict, record_id: str = ""):
        super().__init__()
        self.result = result
        self.record_id = record_id
        self.set_auto_page_break(auto=True, margin=20)

        # Register Hindi fonts
        if os.path.exists(FONT_REGULAR):
            self.add_font("hindi", "", FONT_REGULAR, uni=True)
        if os.path.exists(FONT_BOLD):
            self.add_font("hindi", "B", FONT_BOLD, uni=True)

        self._has_hindi_font = os.path.exists(FONT_REGULAR)

    def _set_font(self, style="", size=10):
        if self._has_hindi_font:
            self.set_font("hindi", style, size)
        else:
            self.set_font("Helvetica", style, size)

    def cell(self, *args, **kwargs):
        # Sanitize text argument (3rd positional or 'text' kwarg)
        if len(args) >= 3 and isinstance(args[2], str):
            args = list(args)
            args[2] = _sanitize_for_pdf(args[2])
        if 'text' in kwargs and isinstance(kwargs['text'], str):
            kwargs['text'] = _sanitize_for_pdf(kwargs['text'])
        return super().cell(*args, **kwargs)

    def multi_cell(self, *args, **kwargs):
        if len(args) >= 3 and isinstance(args[2], str):
            args = list(args)
            args[2] = _sanitize_for_pdf(args[2])
        if 'text' in kwargs and isinstance(kwargs['text'], str):
            kwargs['text'] = _sanitize_for_pdf(kwargs['text'])
        return super().multi_cell(*args, **kwargs)

    def header(self):
        self._set_font("B", 11)
        self.set_text_color(60, 60, 60)
        self.cell(0, 8, "Web-DPS Lite — DPDP अनुपालन स्कैन रिपोर्ट", align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(59, 130, 246)
        self.set_line_width(0.5)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self._set_font("", 7)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"पृष्ठ {self.page_no()}/{{nb}}  |  Web-DPS Lite v1.0  |  dpdpaudits.in", align="C")

    def _separator(self, char="━", width=80):
        self._set_font("", 8)
        self.set_text_color(180, 180, 180)
        self.cell(0, 5, char * width, new_x="LMARGIN", new_y="NEXT")

    def _section_title(self, text: str):
        self.ln(3)
        self.set_fill_color(240, 245, 255)
        self._set_font("B", 12)
        self.set_text_color(30, 30, 30)
        self.cell(0, 10, f"  {text}", fill=True, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def build(self) -> bytes:
        r = self.result
        self.alias_nb_pages()
        self.add_page()

        # ═══ Title block ═══
        self._set_font("B", 16)
        self.set_text_color(30, 30, 30)
        self.ln(5)
        self.cell(0, 10, "Web-DPS Lite स्कैन रिपोर्ट", align="C", new_x="LMARGIN", new_y="NEXT")
        self._separator("═", 70)
        self.ln(2)

        # ═══ Scan info ═══
        self._set_font("", 10)
        self.set_text_color(50, 50, 50)

        scan_date = r.get("scan_date", datetime.now().strftime("%Y-%m-%d"))
        info_lines = [
            f"वेबसाइट: {r.get('website', 'N/A')}",
            f"स्कैन तिथि: {scan_date}",
            f"रिकॉर्ड ID: {self.record_id}" if self.record_id else None,
            f"स्कैन ID: {r.get('scan_id', 'N/A')}",
            f"स्कोर: {r.get('overall_score', 0)}/{r.get('max_score', 180)}",
            f"ग्रेड: {GRADE_MAP.get(r.get('grade', ''), r.get('grade', ''))}",
        ]

        for line in info_lines:
            if line:
                self.cell(0, 7, line, new_x="LMARGIN", new_y="NEXT")

        self.ln(3)

        # ═══ Score badge ═══
        badge = r.get("badge", "")
        grade = r.get("grade", "")
        if grade == "A":
            self.set_fill_color(34, 197, 94)
        elif grade == "B":
            self.set_fill_color(234, 179, 8)
        elif grade == "C":
            self.set_fill_color(249, 115, 22)
        else:
            self.set_fill_color(239, 68, 68)

        self._set_font("B", 12)
        self.set_text_color(255, 255, 255)
        badge_text = f"  {badge}  "
        badge_w = self.get_string_width(badge_text) + 10
        x = (210 - badge_w) / 2
        self.set_x(x)
        self.cell(badge_w, 10, badge_text, fill=True, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(5)

        # ═══ Consent record ═══
        self._section_title("सहमति रिकॉर्ड")
        self._set_font("", 9)
        self.set_text_color(60, 60, 60)
        self.cell(0, 6, "V स्कैन सहमति: हाँ — उद्देश्य: वेबसाइट का DPDP अनुपालन मूल्यांकन", new_x="LMARGIN", new_y="NEXT")

        llm_enabled = r.get("llm_enabled", False)
        if llm_enabled:
            self.cell(0, 6, "V AI विश्लेषण सहमति: हाँ — उद्देश्य: Groq Llama 3.3 70B द्वारा अनुपालन सिफारिशें", new_x="LMARGIN", new_y="NEXT")
            self.cell(0, 6, "  सैनिटाइज्ड स्कैन सारांश (स्कोर, समस्या श्रेणियां) Groq सर्वर पर भेजा गया।", new_x="LMARGIN", new_y="NEXT")
        else:
            self.cell(0, 6, "X AI विश्लेषण सहमति: नहीं — कोई डेटा तृतीय-पक्ष सेवा को नहीं भेजा गया", new_x="LMARGIN", new_y="NEXT")

        self.ln(3)

        # ═══ Category scores ═══
        self._section_title("श्रेणी-वार स्कोर")

        categories = r.get("categories", [])
        cat_name_hi_map = {
            "Privacy Policy": "प्राइवेसी पॉलिसी",
            "Cookie Consent": "कुकी कंसेंट",
            "Notice Clarity": "सूचना स्पष्टता",
            "Form Disclosure": "फॉर्म प्रकटीकरण",
            "Grievance Officer": "शिकायत अधिकारी",
        }

        self._set_font("B", 9)
        self.set_fill_color(230, 235, 245)
        self.set_text_color(30, 30, 30)
        self.cell(90, 8, "  श्रेणी", border=1, fill=True)
        self.cell(30, 8, "स्कोर", border=1, fill=True, align="C")
        self.cell(30, 8, "अधिकतम", border=1, fill=True, align="C")
        self.cell(30, 8, "प्रतिशत", border=1, fill=True, align="C", new_x="LMARGIN", new_y="NEXT")

        self._set_font("", 9)
        for cat in categories:
            name_hi = cat.get("name_hi") or cat_name_hi_map.get(cat.get("name", ""), cat.get("name", ""))
            sc = cat.get("score", 0)
            mx = cat.get("max_score", 0)
            pct = f"{(sc/mx*100):.0f}%" if mx > 0 else "0%"
            self.cell(90, 7, f"  {name_hi}", border=1)
            self.cell(30, 7, str(sc), border=1, align="C")
            self.cell(30, 7, str(mx), border=1, align="C")
            self.cell(30, 7, pct, border=1, align="C", new_x="LMARGIN", new_y="NEXT")

        self.ln(3)

        # ═══ Issues ═══
        issues = r.get("issues", [])
        if issues:
            self._section_title(f"समस्या सूची ({len(issues)} समस्याएँ)")

            # Sort by severity
            sev_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}
            sorted_issues = sorted(issues, key=lambda x: sev_order.get(x.get("severity", "INFO"), 5))

            for idx, issue in enumerate(sorted_issues, 1):
                sev = issue.get("severity", "INFO")
                sev_hi = SEVERITY_MAP.get(sev, sev)

                # Severity color
                if sev == "CRITICAL":
                    self.set_fill_color(220, 38, 38)
                elif sev == "HIGH":
                    self.set_fill_color(239, 68, 68)
                elif sev == "MEDIUM":
                    self.set_fill_color(249, 115, 22)
                else:
                    self.set_fill_color(234, 179, 8)

                # Issue header
                self._set_font("B", 10)
                self.set_text_color(255, 255, 255)
                self.cell(25, 7, f" [{sev_hi}]", fill=True)
                self.set_text_color(30, 30, 30)
                self.set_fill_color(245, 245, 250)
                title_hi = issue.get("title_hi") or issue.get("title", "")
                self.cell(0, 7, f" {idx}. {title_hi}", fill=True, new_x="LMARGIN", new_y="NEXT")

                self._set_font("", 8)
                self.set_text_color(80, 80, 80)

                # Description
                desc_hi = issue.get("description_hi") or issue.get("description", "")
                if desc_hi:
                    self.multi_cell(0, 5, f"   विवरण: {desc_hi}", new_x="LMARGIN", new_y="NEXT")

                # What exists
                exists_hi = issue.get("what_exists_hi") or issue.get("what_exists", "")
                if exists_hi:
                    self.set_text_color(200, 50, 50)
                    self.multi_cell(0, 5, f"   X वर्तमान स्थिति: {exists_hi}", new_x="LMARGIN", new_y="NEXT")

                # What is missing
                missing_hi = issue.get("what_is_missing_hi") or issue.get("what_is_missing", "")
                if missing_hi:
                    self.set_text_color(220, 120, 20)
                    self.multi_cell(0, 5, f"   [!] क्या गायब है: {missing_hi}", new_x="LMARGIN", new_y="NEXT")

                # Example (how it should look)
                example_hi = issue.get("example_good_hi") or issue.get("example_good", "")
                if example_hi:
                    self.set_text_color(34, 140, 34)
                    self._set_font("", 7)
                    self.cell(0, 5, "   V ऐसा होना चाहिए:", new_x="LMARGIN", new_y="NEXT")
                    self.set_fill_color(245, 250, 245)
                    # Limit example length for PDF
                    example_lines = example_hi.split("\n")[:10]
                    for line in example_lines:
                        self.cell(0, 4, f"     {line}", new_x="LMARGIN", new_y="NEXT")

                # DPDP Reference
                dpdp = issue.get("dpdp_reference")
                if dpdp:
                    self._set_font("B", 8)
                    self.set_text_color(59, 130, 246)
                    section = dpdp.get("section", "")
                    title = dpdp.get("section_title_hi") or dpdp.get("section_title", "")
                    self.cell(0, 5, f"   [DPDP] DPDP अधिनियम संदर्भ: {section} — {title}", new_x="LMARGIN", new_y="NEXT")
                    self._set_font("", 7)
                    self.set_text_color(100, 100, 100)
                    summary_hi = dpdp.get("summary_hi") or dpdp.get("summary", "")
                    if summary_hi:
                        self.multi_cell(0, 4, f"     {summary_hi}", new_x="LMARGIN", new_y="NEXT")

                # Fix
                fix = issue.get("fix_instructions", {})
                fix_hi = fix.get("hindi") or fix.get("english", "")
                if fix_hi:
                    self._set_font("B", 8)
                    self.set_text_color(34, 197, 94)
                    self.multi_cell(0, 5, f"   => समाधान: {fix_hi}", new_x="LMARGIN", new_y="NEXT")

                self.ln(3)

        # ═══ Quick wins ═══
        quick_wins_hi = r.get("quick_wins_hi", [])
        if quick_wins_hi:
            self._section_title("त्वरित सुधार")
            self._set_font("", 9)
            self.set_text_color(50, 50, 50)
            for idx, qw in enumerate(quick_wins_hi, 1):
                self.multi_cell(0, 6, f"  {idx}. {qw}", new_x="LMARGIN", new_y="NEXT")
            self.ln(3)

        # ═══ LLM Analysis (if present) ═══
        llm = r.get("llm_analysis")
        if llm and llm.get("summary_hi"):
            self._section_title("AI विश्लेषण (Llama 3.3 70B)")

            self._set_font("", 9)
            self.set_text_color(50, 50, 50)
            self.multi_cell(0, 6, llm.get("summary_hi", ""), new_x="LMARGIN", new_y="NEXT")
            self.ln(2)

            # Risk assessment
            risk_hi = llm.get("risk_assessment_hi", "")
            if risk_hi:
                self._set_font("B", 9)
                self.set_text_color(220, 120, 20)
                self.cell(0, 6, "जोखिम मूल्यांकन:", new_x="LMARGIN", new_y="NEXT")
                self._set_font("", 9)
                self.multi_cell(0, 6, f"  {risk_hi}", new_x="LMARGIN", new_y="NEXT")
                self.ln(2)

            # Recommendations
            recs = llm.get("recommendations", [])
            if recs:
                self._set_font("B", 9)
                self.set_text_color(100, 50, 200)
                self.cell(0, 6, "AI सिफारिशें:", new_x="LMARGIN", new_y="NEXT")
                self._set_font("", 8)
                self.set_text_color(60, 60, 60)
                for rec in recs:
                    title_hi = rec.get("title_hi") or rec.get("title", "")
                    detail_hi = rec.get("detail_hi") or rec.get("detail", "")
                    priority = rec.get("priority", "")
                    effort = rec.get("estimated_effort", "")
                    self.multi_cell(0, 5, f"  → {title_hi} [{priority}] {f'({effort})' if effort else ''}", new_x="LMARGIN", new_y="NEXT")
                    if detail_hi:
                        self.multi_cell(0, 5, f"    {detail_hi}", new_x="LMARGIN", new_y="NEXT")
                    self.ln(1)

            # Roadmap
            roadmap_hi = llm.get("compliance_roadmap_hi", [])
            if roadmap_hi:
                self._set_font("B", 9)
                self.cell(0, 6, "अनुपालन रोडमैप:", new_x="LMARGIN", new_y="NEXT")
                self._set_font("", 8)
                for idx, step in enumerate(roadmap_hi, 1):
                    self.multi_cell(0, 5, f"  {idx}. {step}", new_x="LMARGIN", new_y="NEXT")

            # Disclaimer
            disc_hi = llm.get("llm_disclaimer_hi", "")
            if disc_hi:
                self.ln(3)
                self._set_font("", 7)
                self.set_text_color(150, 150, 150)
                self.multi_cell(0, 4, f"[!] अस्वीकरण: {disc_hi}", new_x="LMARGIN", new_y="NEXT")

        # ═══ Pages scanned ═══
        pages = r.get("pages_scanned", [])
        if pages:
            self._section_title("स्कैन किए गए पेज")
            self._set_font("", 8)
            self.set_text_color(60, 60, 60)
            for p in pages:
                if isinstance(p, dict):
                    source = "उपयोगकर्ता" if p.get("source") == "user" else "ऑटो"
                    label = p.get("label", "")
                    url = p.get("url", "")
                    self.cell(0, 5, f"  [{source}] {label}: {url}", new_x="LMARGIN", new_y="NEXT")
                else:
                    self.cell(0, 5, f"  → {p}", new_x="LMARGIN", new_y="NEXT")

        # ═══ Badge code ═══
        self.ln(5)
        self._section_title("बैज कोड")
        self._set_font("", 9)
        self.set_text_color(50, 50, 50)
        self.cell(0, 6, "अपनी वेबसाइट पर यह कोड जोड़ें:", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)
        self._set_font("", 8)
        self.set_fill_color(240, 240, 245)
        badge_name = r.get("badge", "").lower().replace(" ", "-")
        badge_code = f'<img src="https://dpdpaudits.in/badge/{badge_name}.svg" alt="{r.get("badge", "")}" />'
        self.multi_cell(0, 5, badge_code, fill=True, new_x="LMARGIN", new_y="NEXT")

        # ═══ Final separator ═══
        self.ln(5)
        self._separator("═", 70)
        self._set_font("B", 10)
        self.set_text_color(60, 60, 60)
        self.cell(0, 8, "रिपोर्ट समाप्त", align="C", new_x="LMARGIN", new_y="NEXT")
        self._separator("═", 70)

        return bytes(self.output())


def generate_hindi_report(result: dict, record_id: str = "") -> bytes:
    """Generate a Hindi PDF report and return bytes."""
    report = HindiReport(result, record_id)
    return bytes(report.build())
