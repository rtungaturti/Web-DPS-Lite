"""
PostgreSQL persistence layer for Web-DPS Lite scan results.

Stores scan records with:
- Unique record_id (UUID)
- Full scan results (JSONB)
- Consent tracking (data processing consent + AI/LLM consent)
- Timestamps (created_at, completed_at)
- Search by URL, domain, scan_id
"""

import asyncpg
import json
import os
import logging
import uuid
from datetime import datetime
from urllib.parse import urlparse
from typing import Optional

logger = logging.getLogger(__name__)

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://webdps:webdps_secret@db:5432/webdps_lite"
)

# Connection pool (initialized on app startup)
_pool: Optional[asyncpg.Pool] = None


async def init_db():
    """Initialize the database connection pool and create tables."""
    global _pool
    try:
        _pool = await asyncpg.create_pool(DATABASE_URL, min_size=2, max_size=10)
        async with _pool.acquire() as conn:
            await conn.execute(SCHEMA_SQL)
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        logger.warning("Falling back to in-memory storage. Set DATABASE_URL to enable persistence.")
        _pool = None


async def close_db():
    """Close the database connection pool."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


def is_db_available() -> bool:
    return _pool is not None


def _extract_domain(url: str) -> str:
    """Extract domain from URL, stripping www. prefix."""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc or parsed.path.split("/")[0]
        return domain.lower().lstrip("www.")
    except Exception:
        return url.lower()


# ═══════════════════════════════════════════════════════
#  SCHEMA
# ═══════════════════════════════════════════════════════

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS scan_records (
    -- Primary key
    record_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Scan identification
    scan_id             VARCHAR(50) NOT NULL UNIQUE,
    website_url         TEXT NOT NULL,
    domain              VARCHAR(255) NOT NULL,

    -- Timestamps
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at        TIMESTAMPTZ,

    -- Consent tracking (DPDP compliance of our own tool)
    consent_scan        BOOLEAN NOT NULL DEFAULT TRUE,
    consent_scan_purpose TEXT NOT NULL DEFAULT 'DPDP compliance assessment of website',
    consent_llm         BOOLEAN NOT NULL DEFAULT FALSE,
    consent_llm_acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    consent_llm_purpose TEXT DEFAULT NULL,
    consent_timestamp   TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Scan results
    status              VARCHAR(20) NOT NULL DEFAULT 'processing',
    overall_score       INTEGER DEFAULT 0,
    max_score           INTEGER DEFAULT 180,
    grade               VARCHAR(5) DEFAULT '',
    badge               VARCHAR(50) DEFAULT '',

    -- Full result (JSONB for flexible querying)
    result_json         JSONB,

    -- AI analysis tracking
    llm_enabled         BOOLEAN NOT NULL DEFAULT FALSE,
    llm_model           VARCHAR(100) DEFAULT NULL,
    llm_analysis_json   JSONB DEFAULT NULL,

    -- Pages scanned
    pages_scanned_count INTEGER DEFAULT 0,
    user_specified_urls JSONB DEFAULT '[]'::jsonb,

    -- Metadata
    language            VARCHAR(10) DEFAULT 'hi',
    user_agent          TEXT DEFAULT NULL,
    ip_hash             VARCHAR(64) DEFAULT NULL
);

-- Indexes for search
CREATE INDEX IF NOT EXISTS idx_scan_domain ON scan_records (domain);
CREATE INDEX IF NOT EXISTS idx_scan_url ON scan_records (website_url);
CREATE INDEX IF NOT EXISTS idx_scan_created ON scan_records (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_scan_status ON scan_records (status);
CREATE INDEX IF NOT EXISTS idx_scan_grade ON scan_records (grade);
CREATE INDEX IF NOT EXISTS idx_scan_score ON scan_records (overall_score);

-- Full text search on domain
CREATE INDEX IF NOT EXISTS idx_scan_domain_trgm ON scan_records USING gin (domain gin_trgm_ops);
"""

# Try to create the trigram extension (needed for fuzzy search)
EXTENSION_SQL = "CREATE EXTENSION IF NOT EXISTS pg_trgm;"


async def _ensure_extensions():
    """Try to create required extensions."""
    if not _pool:
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(EXTENSION_SQL)
    except Exception:
        logger.warning("pg_trgm extension not available — fuzzy search disabled")


# ═══════════════════════════════════════════════════════
#  CRUD OPERATIONS
# ═══════════════════════════════════════════════════════

async def create_scan_record(
    scan_id: str,
    website_url: str,
    consent_llm: bool = False,
    consent_llm_acknowledged: bool = False,
    user_specified_urls: list = None,
    language: str = "hi",
) -> Optional[str]:
    """
    Create a new scan record. Returns record_id (UUID) or None if DB unavailable.
    """
    if not _pool:
        return None

    domain = _extract_domain(website_url)
    record_id = uuid.uuid4()

    llm_purpose = (
        "AI-powered compliance analysis using Groq Llama 3.3 70B — "
        "sanitized scan summary (scores, issue categories) sent to Groq servers"
    ) if consent_llm else None

    try:
        async with _pool.acquire() as conn:
            await conn.execute("""
                INSERT INTO scan_records (
                    record_id, scan_id, website_url, domain,
                    consent_scan, consent_scan_purpose,
                    consent_llm, consent_llm_acknowledged, consent_llm_purpose,
                    consent_timestamp, status, language,
                    user_specified_urls, llm_enabled
                ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,NOW(),'processing',$10,$11,$12)
            """,
                record_id, scan_id, website_url, domain,
                True, "DPDP compliance assessment of website",
                consent_llm, consent_llm_acknowledged, llm_purpose,
                language,
                json.dumps(user_specified_urls or []),
                consent_llm,
            )
        logger.info(f"[{scan_id}] DB record created: {record_id}")
        return str(record_id)
    except Exception as e:
        logger.error(f"[{scan_id}] Failed to create DB record: {e}")
        return None


async def update_scan_result(scan_id: str, result_dict: dict):
    """Update scan record with completed results."""
    if not _pool:
        return

    try:
        llm_analysis = result_dict.get("llm_analysis")
        llm_model = None
        if llm_analysis and isinstance(llm_analysis, dict):
            llm_model = llm_analysis.get("llm_model", "")

        async with _pool.acquire() as conn:
            await conn.execute("""
                UPDATE scan_records SET
                    status = $2,
                    overall_score = $3,
                    max_score = $4,
                    grade = $5,
                    badge = $6,
                    result_json = $7::jsonb,
                    llm_analysis_json = $8::jsonb,
                    llm_model = $9,
                    pages_scanned_count = $10,
                    completed_at = NOW()
                WHERE scan_id = $1
            """,
                scan_id,
                result_dict.get("status", "completed"),
                result_dict.get("overall_score", 0),
                result_dict.get("max_score", 180),
                result_dict.get("grade", ""),
                result_dict.get("badge", ""),
                json.dumps(result_dict),
                json.dumps(llm_analysis) if llm_analysis else None,
                llm_model,
                len(result_dict.get("pages_scanned", [])),
            )
        logger.info(f"[{scan_id}] DB record updated with results")
    except Exception as e:
        logger.error(f"[{scan_id}] Failed to update DB record: {e}")


async def get_scan_by_id(scan_id: str) -> Optional[dict]:
    """Get scan record by scan_id."""
    if not _pool:
        return None
    try:
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM scan_records WHERE scan_id = $1", scan_id
            )
            return _row_to_dict(row) if row else None
    except Exception as e:
        logger.error(f"DB query failed: {e}")
        return None


async def get_scan_by_record_id(record_id: str) -> Optional[dict]:
    """Get scan record by record_id (UUID)."""
    if not _pool:
        return None
    try:
        async with _pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM scan_records WHERE record_id = $1",
                uuid.UUID(record_id),
            )
            return _row_to_dict(row) if row else None
    except Exception as e:
        logger.error(f"DB query failed: {e}")
        return None


async def search_scans(
    query: str = "",
    domain: str = "",
    url: str = "",
    grade: str = "",
    limit: int = 20,
    offset: int = 0,
) -> dict:
    """
    Search past scans by domain, URL, grade, or free text.
    Returns {"results": [...], "total": N}
    """
    if not _pool:
        return {"results": [], "total": 0, "db_available": False}

    conditions = ["status = 'completed'"]
    params = []
    idx = 1

    if domain:
        conditions.append(f"domain ILIKE ${idx}")
        params.append(f"%{domain.lower().lstrip('www.')}%")
        idx += 1
    elif url:
        conditions.append(f"website_url ILIKE ${idx}")
        params.append(f"%{url}%")
        idx += 1
    elif query:
        conditions.append(f"(domain ILIKE ${idx} OR website_url ILIKE ${idx})")
        params.append(f"%{query}%")
        idx += 1

    if grade:
        conditions.append(f"grade = ${idx}")
        params.append(grade.upper())
        idx += 1

    where = " AND ".join(conditions)

    try:
        async with _pool.acquire() as conn:
            # Count
            count_row = await conn.fetchrow(
                f"SELECT COUNT(*) as total FROM scan_records WHERE {where}",
                *params,
            )
            total = count_row["total"] if count_row else 0

            # Results
            params.append(limit)
            params.append(offset)
            rows = await conn.fetch(
                f"""SELECT record_id, scan_id, website_url, domain,
                           created_at, completed_at, overall_score, max_score,
                           grade, badge, status, llm_enabled, pages_scanned_count,
                           consent_llm, consent_llm_acknowledged
                    FROM scan_records
                    WHERE {where}
                    ORDER BY created_at DESC
                    LIMIT ${idx} OFFSET ${idx+1}""",
                *params,
            )

            results = []
            for row in rows:
                results.append({
                    "record_id": str(row["record_id"]),
                    "scan_id": row["scan_id"],
                    "website_url": row["website_url"],
                    "domain": row["domain"],
                    "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                    "completed_at": row["completed_at"].isoformat() if row["completed_at"] else None,
                    "overall_score": row["overall_score"],
                    "max_score": row["max_score"],
                    "grade": row["grade"],
                    "badge": row["badge"],
                    "llm_enabled": row["llm_enabled"],
                    "pages_scanned_count": row["pages_scanned_count"],
                    "consent_llm": row["consent_llm"],
                })

            return {"results": results, "total": total, "db_available": True}

    except Exception as e:
        logger.error(f"Search failed: {e}")
        return {"results": [], "total": 0, "db_available": True, "error": str(e)}


def _row_to_dict(row) -> dict:
    """Convert asyncpg Record to dict."""
    d = dict(row)
    for k, v in d.items():
        if isinstance(v, uuid.UUID):
            d[k] = str(v)
        elif isinstance(v, datetime):
            d[k] = v.isoformat()
    return d
