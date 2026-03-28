import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, Response

from models import ScanRequest, ScanResult, ScanStatus, Severity, PageSource, calculate_grade
from crawl_engine import crawl_website, validate_same_domain
from llm_analyzer import analyze_with_llm
from db import init_db, close_db, is_db_available, create_scan_record, update_scan_result, get_scan_by_id, get_scan_by_record_id, search_scans
from hindi_report import generate_hindi_report
from analyzers import (
    PrivacyPolicyAnalyzer, CookieConsentAnalyzer, NoticeClarityAnalyzer,
    FormDisclosureAnalyzer, GrievanceOfficerAnalyzer,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

# In-memory store (fallback when DB is unavailable)
scan_store: dict[str, ScanResult] = {}
scan_record_map: dict[str, str] = {}  # scan_id → record_id


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown: init and close DB pool."""
    await init_db()
    yield
    await close_db()


app = FastAPI(
    title="Web-DPS Lite",
    description="Lightweight DPDP Compliance Scanner for SMB Websites",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ═══════════════════════════════════════════════════════
#  SCAN PIPELINE
# ═══════════════════════════════════════════════════════

async def run_scan(scan_id: str, url: str, additional_urls: list[dict] = None, enable_llm: bool = False):
    """Background task to run the full scan pipeline."""
    result = scan_store[scan_id]

    try:
        logger.info(f"[{scan_id}] Starting crawl for {url} (+{len(additional_urls or [])} user URLs, LLM={'ON' if enable_llm else 'OFF'})")
        crawl = await crawl_website(url, additional_urls=additional_urls)

        if not crawl.homepage_html:
            result.status = ScanStatus.FAILED
            result.error = f"Could not fetch the website: {url}. Please check the URL and try again."
            await _persist_result(scan_id, result)
            return

        result.pages_scanned = [
            PageSource(url=p["url"], label=p.get("label", ""), source=p.get("source", "auto"))
            for p in crawl.pages_scanned
        ]

        # Run all analyzers
        all_issues, all_categories = [], []

        for analyzer, args in [
            (PrivacyPolicyAnalyzer(), (crawl.privacy_policy_html, crawl.privacy_policy_url)),
            (CookieConsentAnalyzer(), (crawl.homepage_html,)),
            (NoticeClarityAnalyzer(), (crawl.privacy_policy_html,)),
        ]:
            cat, iss = analyzer.analyze(*args)
            all_categories.append(cat); all_issues.extend(iss)

        # Form pages
        pages_html = [(crawl.homepage_url, crawl.homepage_html)]
        if crawl.contact_page_url and crawl.contact_page_html:
            pages_html.append((crawl.contact_page_url, crawl.contact_page_html))
        for fp in crawl.form_pages:
            pages_html.append((fp["url"], fp["html"]))
        fd_cat, fd_iss = FormDisclosureAnalyzer().analyze(pages_html)
        all_categories.append(fd_cat); all_issues.extend(fd_iss)

        go_cat, go_iss = GrievanceOfficerAnalyzer().analyze(crawl.contact_page_html, crawl.privacy_policy_html)
        all_categories.append(go_cat); all_issues.extend(go_iss)

        # Calculate scores
        total_score = sum(c.score for c in all_categories)
        grade, badge, badge_color = calculate_grade(total_score)

        passed = []
        for cat in all_categories:
            for check in cat.checks:
                if check.get("passed"):
                    passed.append(f"{cat.name}: {check['name']}")

        quick_wins, quick_wins_hi = [], []
        for issue in [i for i in all_issues if i.severity in (Severity.MEDIUM, Severity.LOW)][:5]:
            quick_wins.append(issue.fix_instructions.english)
            quick_wins_hi.append(issue.fix_instructions.hindi)

        result.overall_score = total_score
        result.grade = grade
        result.badge = badge
        result.badge_color = badge_color
        result.categories = all_categories
        result.issues = all_issues
        result.passed_checks = passed
        result.quick_wins = quick_wins
        result.quick_wins_hi = quick_wins_hi

        # Optional LLM analysis
        if enable_llm and GROQ_API_KEY:
            result.llm_enabled = True
            llm_result = await analyze_with_llm(result, GROQ_API_KEY)
            if llm_result:
                result.llm_analysis = llm_result
        elif enable_llm and not GROQ_API_KEY:
            result.llm_enabled = True
            from models import LLMAnalysis
            result.llm_analysis = LLMAnalysis(
                summary="LLM analysis is not available. GROQ_API_KEY is not configured on the server.",
                summary_hi="LLM विश्लेषण उपलब्ध नहीं है। सर्वर पर GROQ_API_KEY कॉन्फ़िगर नहीं है।",
                llm_model="llama-3.3-70b-versatile",
                llm_disclaimer="Service unavailable — API key not configured.",
                llm_disclaimer_hi="सेवा अनुपलब्ध — API कुंजी कॉन्फ़िगर नहीं है।",
            )

        result.status = ScanStatus.COMPLETED
        logger.info(f"[{scan_id}] Scan completed. Score: {total_score}/180, Grade: {grade}")

        # Persist to DB
        await _persist_result(scan_id, result)

    except Exception as e:
        logger.exception(f"[{scan_id}] Scan failed with error")
        result.status = ScanStatus.FAILED
        result.error = str(e)
        await _persist_result(scan_id, result)


async def _persist_result(scan_id: str, result: ScanResult):
    """Save scan result to PostgreSQL."""
    if is_db_available():
        try:
            result_dict = result.model_dump()
            await update_scan_result(scan_id, result_dict)
        except Exception as e:
            logger.error(f"[{scan_id}] Failed to persist: {e}")


# ═══════════════════════════════════════════════════════
#  API ENDPOINTS
# ═══════════════════════════════════════════════════════

@app.post("/api/scan")
async def start_scan(request: ScanRequest, background_tasks: BackgroundTasks):
    """Submit a URL for DPDP compliance scanning."""
    url = request.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required")
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    additional = [{"url": p.url, "label": p.label} for p in request.additional_urls] if request.additional_urls else []
    if len(additional) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 additional URLs allowed")

    enable_llm = False
    if request.enable_llm_analysis:
        if not request.llm_consent_acknowledged:
            raise HTTPException(status_code=400, detail="LLM analysis requires explicit consent.")
        enable_llm = True

    result = ScanResult(website=url, llm_enabled=enable_llm)
    scan_store[result.scan_id] = result

    # Create DB record with consent tracking
    record_id = await create_scan_record(
        scan_id=result.scan_id,
        website_url=url,
        consent_llm=enable_llm,
        consent_llm_acknowledged=request.llm_consent_acknowledged if enable_llm else False,
        user_specified_urls=additional,
        language=request.language,
    )
    if record_id:
        scan_record_map[result.scan_id] = record_id

    background_tasks.add_task(run_scan, result.scan_id, url, additional, enable_llm)

    return {
        "scan_id": result.scan_id,
        "record_id": record_id,
        "status": "processing",
        "estimated_time": 45 if enable_llm else 30,
        "pages_queued": 1 + len(additional),
        "llm_enabled": enable_llm,
        "db_stored": record_id is not None,
    }


@app.get("/api/scan/{scan_id}")
async def get_scan(scan_id: str):
    """Get scan results by scan_id."""
    # Try in-memory first (for active scans)
    if scan_id in scan_store:
        data = scan_store[scan_id].model_dump()
        data["record_id"] = scan_record_map.get(scan_id)
        return data

    # Try DB
    if is_db_available():
        db_result = await get_scan_by_id(scan_id)
        if db_result and db_result.get("result_json"):
            result = db_result["result_json"]
            result["record_id"] = db_result.get("record_id")
            return result

    raise HTTPException(status_code=404, detail="Scan not found")


@app.get("/api/record/{record_id}")
async def get_record(record_id: str):
    """Get scan results by record_id (UUID)."""
    if not is_db_available():
        raise HTTPException(status_code=503, detail="Database not available")

    db_result = await get_scan_by_record_id(record_id)
    if not db_result:
        raise HTTPException(status_code=404, detail="Record not found")

    response = {
        "record_id": db_result["record_id"],
        "scan_id": db_result["scan_id"],
        "website_url": db_result["website_url"],
        "domain": db_result["domain"],
        "created_at": db_result["created_at"],
        "completed_at": db_result["completed_at"],
        "status": db_result["status"],
        "overall_score": db_result["overall_score"],
        "grade": db_result["grade"],
        "badge": db_result["badge"],
        "consent": {
            "scan_consent": db_result.get("consent_scan", True),
            "scan_purpose": db_result.get("consent_scan_purpose", ""),
            "llm_consent": db_result.get("consent_llm", False),
            "llm_consent_acknowledged": db_result.get("consent_llm_acknowledged", False),
            "llm_purpose": db_result.get("consent_llm_purpose"),
            "consent_timestamp": db_result.get("consent_timestamp"),
        },
        "result": db_result.get("result_json"),
        "llm_analysis": db_result.get("llm_analysis_json"),
    }
    return response


@app.get("/api/search")
async def search(
    q: str = Query("", description="Search by domain or URL"),
    domain: str = Query("", description="Filter by domain"),
    url: str = Query("", description="Filter by URL"),
    grade: str = Query("", description="Filter by grade (A/B/C/D)"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """Search past scans by domain, URL, or grade."""
    results = await search_scans(
        query=q, domain=domain, url=url, grade=grade,
        limit=limit, offset=offset,
    )
    return results


@app.get("/api/report/{scan_id}/hindi")
async def get_hindi_report(scan_id: str):
    """Download Hindi PDF report for a scan."""
    # Get result
    result_dict = None
    record_id = scan_record_map.get(scan_id, "")

    if scan_id in scan_store and scan_store[scan_id].status == ScanStatus.COMPLETED:
        result_dict = scan_store[scan_id].model_dump()
    elif is_db_available():
        db_result = await get_scan_by_id(scan_id)
        if db_result and db_result.get("result_json"):
            result_dict = db_result["result_json"]
            record_id = db_result.get("record_id", "")

    if not result_dict:
        raise HTTPException(status_code=404, detail="Completed scan not found")

    # Generate Hindi PDF
    try:
        pdf_bytes = generate_hindi_report(result_dict, record_id)
        domain = result_dict.get("website", "report").split("//")[-1].split("/")[0].replace(".", "_")
        filename = f"DPDP_Report_{domain}_{datetime.now().strftime('%Y%m%d')}.pdf"

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as e:
        logger.exception("Failed to generate Hindi report")
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "service": "Web-DPS Lite",
        "version": "1.1.0",
        "llm_available": bool(GROQ_API_KEY),
        "db_available": is_db_available(),
    }


# Serve frontend
try:
    app.mount("/app", StaticFiles(directory="/app/frontend", html=True), name="frontend")
except Exception:
    pass
try:
    app.mount("/", StaticFiles(directory="/app/landing", html=True), name="landing")
except Exception:
    pass
