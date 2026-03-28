# Web-DPS Lite 🛡️

**Lightweight DPDP Compliance Scanner for SMB Websites**

Automated single-page deep analysis for India's Digital Personal Data Protection (DPDP) Act compliance.

---

## Quick Start

```bash
cd web-dps-lite

# Basic (PostgreSQL auto-starts)
docker compose up --build -d

# With AI analysis
GROQ_API_KEY=gsk_your_key docker compose up --build -d

# Open
open http://localhost:8000
```

---

## Features

### Core Scanner
- **5 Analyzers**: Privacy Policy, Cookie Consent, Notice Clarity, Form Disclosure, Grievance Officer
- **180-point scoring** with A/B/C/D grades
- **DPDP Act section references** on every issue (Section 5, 6, 8, 9)
- **"What exists / What's missing / How it should look"** for each issue with pictorial examples
- **Bilingual**: Hindi + English throughout

### Multi-URL Scanning
- Users can specify exact pages (privacy policy, contact, forms) for defensible results
- Same-domain validation enforced
- Auto-detection fills gaps for unlabeled categories

### AI Analysis (Opt-in)
- **Groq Llama 3.3 70B** for expert recommendations
- Full consent workflow with DPDP-aware disclaimer
- Only sanitized scores/categories sent — no raw HTML or PII
- Consent tracked in database

### PostgreSQL Persistence
- Every scan stored with UUID `record_id`
- **Consent tracking**: scan consent, LLM consent, purpose, timestamps
- **Search API**: by domain, URL, or grade
- Full JSONB result storage for flexible querying

### Hindi PDF Report (हिंदी रिपोर्ट)
- Complete report in Hindi with Devanagari font
- Includes: scores, issues with DPDP references, examples, fixes, consent record
- Badge code for website embedding
- Download from UI or API

---

## API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/scan` | POST | Submit URL for scanning |
| `/api/scan/{scan_id}` | GET | Get scan results |
| `/api/record/{record_id}` | GET | Get by UUID record ID (with consent details) |
| `/api/search?q=&domain=&grade=` | GET | Search past scans |
| `/api/report/{scan_id}/hindi` | GET | Download Hindi PDF report |
| `/api/health` | GET | Health check (DB + LLM status) |

---

## Database Schema

```sql
scan_records
├── record_id (UUID PK)
├── scan_id, website_url, domain
├── created_at, completed_at
├── consent_scan, consent_scan_purpose
├── consent_llm, consent_llm_acknowledged, consent_llm_purpose
├── consent_timestamp
├── status, overall_score, grade, badge
├── result_json (JSONB), llm_analysis_json (JSONB)
├── pages_scanned_count, user_specified_urls
└── language, ip_hash
```

Indexed on: domain, URL, created_at, grade, score. Trigram search on domain.

---

## Project Structure

```
web-dps-lite/
├── docker-compose.yml      # App + PostgreSQL
├── Dockerfile
├── init.sql                # pg_trgm extension
├── backend/
│   ├── main.py             # FastAPI + all endpoints
│   ├── models.py           # Pydantic models (Issue, DPDPReference, etc.)
│   ├── crawl_engine.py     # URL fetching + link extraction
│   ├── db.py               # PostgreSQL persistence + search
│   ├── hindi_report.py     # Hindi PDF generator (fpdf2)
│   ├── llm_analyzer.py     # Groq Llama 3.3 integration
│   ├── fonts/              # Devanagari TTF fonts
│   └── analyzers/
│       ├── privacy_policy.py
│       ├── cookie_consent.py
│       ├── notice_clarity.py
│       ├── form_disclosure.py
│       └── grievance_officer.py
└── frontend/
    └── index.html          # Scanner UI
```
