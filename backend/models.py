from pydantic import BaseModel, HttpUrl, Field
from typing import Optional, List
from enum import Enum
from datetime import datetime
import uuid


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class Grade(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class AdditionalPage(BaseModel):
    url: str
    label: str = ""  # "privacy_policy", "contact", "form", or custom


class ScanRequest(BaseModel):
    url: str
    additional_urls: List[AdditionalPage] = []
    language: str = "hi"
    email_report: bool = False
    enable_llm_analysis: bool = False
    llm_consent_acknowledged: bool = False


class ScanStatus(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class FixInstructions(BaseModel):
    hindi: str
    english: str


class DPDPReference(BaseModel):
    section: str = ""          # e.g., "Section 5(1)"
    section_title: str = ""    # e.g., "Notice and Consent"
    section_title_hi: str = ""
    summary: str = ""          # Brief description of what the section requires
    summary_hi: str = ""


class Issue(BaseModel):
    category: str
    severity: Severity
    title: str
    title_hi: str = ""
    description: str
    description_hi: str = ""
    # What currently exists on the website (found during scan)
    what_exists: str = ""
    what_exists_hi: str = ""
    # What is missing / what the problem is
    what_is_missing: str = ""
    what_is_missing_hi: str = ""
    # Example of how it should look (HTML snippet or text)
    example_good: str = ""
    example_good_hi: str = ""
    # DPDP Act reference
    dpdp_reference: Optional[DPDPReference] = None
    fix_instructions: FixInstructions


class CategoryScore(BaseModel):
    name: str
    name_hi: str = ""
    score: int
    max_score: int
    checks: List[dict] = []


class PageSource(BaseModel):
    url: str
    label: str = ""
    source: str = "auto"  # "auto" or "user"


class LLMAnalysis(BaseModel):
    summary: str = ""
    summary_hi: str = ""
    recommendations: List[dict] = []  # [{"title": ..., "title_hi": ..., "detail": ..., "detail_hi": ..., "priority": ...}]
    risk_assessment: str = ""
    risk_assessment_hi: str = ""
    compliance_roadmap: List[str] = []
    compliance_roadmap_hi: List[str] = []
    llm_model: str = ""
    llm_disclaimer: str = ""
    llm_disclaimer_hi: str = ""


class ScanResult(BaseModel):
    scan_id: str = Field(default_factory=lambda: f"scan_{uuid.uuid4().hex[:8]}")
    website: str
    scan_date: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))
    scan_timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    status: ScanStatus = ScanStatus.PROCESSING
    overall_score: int = 0
    max_score: int = 180
    grade: str = ""
    badge: str = ""
    badge_color: str = ""
    categories: List[CategoryScore] = []
    issues: List[Issue] = []
    passed_checks: List[str] = []
    quick_wins: List[str] = []
    quick_wins_hi: List[str] = []
    pages_scanned: List[PageSource] = []
    llm_analysis: Optional[LLMAnalysis] = None
    llm_enabled: bool = False
    error: Optional[str] = None


def calculate_grade(score: int) -> tuple[str, str, str]:
    """Returns (grade, badge_text, badge_color)"""
    if score >= 150:
        return "A", "DPDP Ready", "#22c55e"
    elif score >= 120:
        return "B", "DPDP Compliant", "#eab308"
    elif score >= 80:
        return "C", "Needs Improvement", "#f97316"
    else:
        return "D", "Not Compliant", "#ef4444"
