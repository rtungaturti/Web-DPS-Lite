import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import Optional
import re
import logging

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Web-DPS Lite Bot/1.0 (DPDP Compliance Scanner; +https://dpdpaudits.in)",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-IN,hi;q=0.9,en;q=0.8",
}

TIMEOUT = 10.0

PRIVACY_KEYWORDS = [
    "privacy", "policy", "गोपनीयता", "प्राइवेसी", "नीति",
    "data-protection", "data-policy", "privacy-policy",
]

CONTACT_KEYWORDS = [
    "contact", "grievance", "complaint", "संपर्क", "शिकायत",
    "ग्रिवांस", "support", "help", "reach-us", "get-in-touch",
]

FORM_KEYWORDS = [
    "signup", "register", "sign-up", "join", "subscribe",
    "checkout", "enquiry", "inquiry", "feedback", "apply",
]


class CrawlResult:
    def __init__(self):
        self.homepage_html: Optional[str] = None
        self.homepage_url: str = ""
        self.privacy_policy_html: Optional[str] = None
        self.privacy_policy_url: Optional[str] = None
        self.privacy_policy_source: str = "auto"  # "auto" or "user"
        self.contact_page_html: Optional[str] = None
        self.contact_page_url: Optional[str] = None
        self.contact_page_source: str = "auto"
        self.form_pages: list[dict] = []  # [{"url": ..., "html": ..., "source": ...}]
        self.all_links: list[str] = []
        self.pages_scanned: list[dict] = []  # [{"url": ..., "label": ..., "source": ...}]
        self.errors: list[str] = []


async def fetch_page(client: httpx.AsyncClient, url: str) -> Optional[str]:
    """Fetch a single page, following redirects."""
    try:
        resp = await client.get(url, headers=HEADERS, timeout=TIMEOUT, follow_redirects=True)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        logger.warning(f"Failed to fetch {url}: {e}")
        return None


def extract_links(html: str, base_url: str) -> list[str]:
    """Extract all same-domain links from HTML."""
    soup = BeautifulSoup(html, "lxml")
    base_domain = urlparse(base_url).netloc
    links = []

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].strip()
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        full_url = urljoin(base_url, href)
        parsed = urlparse(full_url)
        if parsed.netloc == base_domain:
            clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
            if clean not in links:
                links.append(clean)

    return links


def find_best_match(links: list[str], keywords: list[str]) -> Optional[str]:
    """Find the best matching URL from a list based on keywords."""
    scored = []
    for link in links:
        path = urlparse(link).path.lower()
        text = path.replace("-", " ").replace("_", " ").replace("/", " ")
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scored.append((score, link))

    if scored:
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1]
    return None


def find_form_pages(links: list[str], exclude: list[str]) -> list[str]:
    """Find pages likely to contain forms."""
    results = []
    for link in links:
        if link in exclude:
            continue
        path = urlparse(link).path.lower()
        text = path.replace("-", " ").replace("_", " ").replace("/", " ")
        if any(kw in text for kw in FORM_KEYWORDS):
            results.append(link)
            if len(results) >= 3:
                break
    return results


def validate_same_domain(base_url: str, check_url: str) -> bool:
    """Ensure a URL belongs to the same domain as the base URL."""
    base_domain = urlparse(base_url).netloc.lower().lstrip("www.")
    check_domain = urlparse(check_url).netloc.lower().lstrip("www.")
    return base_domain == check_domain


def normalize_url(url: str) -> str:
    """Add scheme if missing."""
    if not url.startswith(("http://", "https://")):
        return f"https://{url}"
    return url


async def crawl_website(url: str, additional_urls: list[dict] = None) -> CrawlResult:
    """
    Main crawl function.

    additional_urls: list of {"url": "...", "label": "privacy_policy|contact|form|..."}
        User-specified pages override auto-detection for their label.
    """
    result = CrawlResult()
    additional_urls = additional_urls or []

    # Normalize homepage URL
    url = normalize_url(url)
    result.homepage_url = url

    # Classify user-specified URLs by label
    user_privacy = None
    user_contact = None
    user_forms = []
    user_extra = []
    rejected_urls = []

    for page in additional_urls:
        page_url = normalize_url(page.get("url", "").strip())
        label = (page.get("label") or "").lower().strip()

        if not page_url:
            continue

        # Validate same domain
        if not validate_same_domain(url, page_url):
            rejected_urls.append(page_url)
            result.errors.append(
                f"Rejected URL (different domain): {page_url} — only same-domain URLs are allowed"
            )
            continue

        if label in ("privacy_policy", "privacy", "policy"):
            user_privacy = page_url
        elif label in ("contact", "grievance", "complaint"):
            user_contact = page_url
        elif label in ("form", "signup", "register", "checkout"):
            user_forms.append(page_url)
        else:
            # Unlabeled — try to auto-classify by URL path
            path = urlparse(page_url).path.lower()
            if any(kw in path for kw in ["privacy", "policy"]):
                user_privacy = page_url
            elif any(kw in path for kw in ["contact", "grievance", "complaint"]):
                user_contact = page_url
            elif any(kw in path for kw in ["form", "signup", "register"]):
                user_forms.append(page_url)
            else:
                user_extra.append(page_url)

    async with httpx.AsyncClient(verify=False) as client:
        # Step 1: Fetch homepage
        logger.info(f"Fetching homepage: {url}")
        result.homepage_html = await fetch_page(client, url)
        if not result.homepage_html:
            result.errors.append(f"Could not fetch homepage: {url}")
            return result
        result.pages_scanned.append({"url": url, "label": "Homepage", "source": "auto"})

        # Step 2: Extract links from homepage (for auto-detection fallback)
        result.all_links = extract_links(result.homepage_html, url)

        # Step 3: Privacy policy — user-specified takes priority
        if user_privacy:
            result.privacy_policy_url = user_privacy
            result.privacy_policy_source = "user"
            result.privacy_policy_html = await fetch_page(client, user_privacy)
            if result.privacy_policy_html:
                result.pages_scanned.append({"url": user_privacy, "label": "Privacy Policy", "source": "user"})
            else:
                result.errors.append(f"User-specified privacy policy could not be fetched: {user_privacy}")
        else:
            pp_url = find_best_match(result.all_links, PRIVACY_KEYWORDS)
            if pp_url:
                result.privacy_policy_url = pp_url
                result.privacy_policy_html = await fetch_page(client, pp_url)
                if result.privacy_policy_html:
                    result.pages_scanned.append({"url": pp_url, "label": "Privacy Policy", "source": "auto"})
                else:
                    result.errors.append(f"Privacy policy found but could not be fetched: {pp_url}")
            else:
                result.errors.append("No privacy policy page detected on homepage links")

        # Step 4: Contact page — user-specified takes priority
        if user_contact:
            result.contact_page_url = user_contact
            result.contact_page_source = "user"
            result.contact_page_html = await fetch_page(client, user_contact)
            if result.contact_page_html:
                result.pages_scanned.append({"url": user_contact, "label": "Contact / Grievance", "source": "user"})
            else:
                result.errors.append(f"User-specified contact page could not be fetched: {user_contact}")
        else:
            contact_url = find_best_match(result.all_links, CONTACT_KEYWORDS)
            if contact_url:
                result.contact_page_url = contact_url
                result.contact_page_html = await fetch_page(client, contact_url)
                if result.contact_page_html:
                    result.pages_scanned.append({"url": contact_url, "label": "Contact / Grievance", "source": "auto"})
            else:
                result.errors.append("No contact/grievance page detected on homepage links")

        # Step 5: Form pages — user-specified first, then auto-detect remaining slots
        fetched_form_count = 0
        max_forms = 5

        for form_url in user_forms[:max_forms]:
            html = await fetch_page(client, form_url)
            if html:
                result.form_pages.append({"url": form_url, "html": html, "source": "user"})
                result.pages_scanned.append({"url": form_url, "label": "Form Page", "source": "user"})
                fetched_form_count += 1

        # Auto-detect remaining form slots
        if fetched_form_count < max_forms:
            exclude = [url, result.privacy_policy_url, result.contact_page_url]
            exclude += user_forms
            exclude = [x for x in exclude if x]
            auto_form_urls = find_form_pages(result.all_links, exclude)
            for form_url in auto_form_urls[: max_forms - fetched_form_count]:
                html = await fetch_page(client, form_url)
                if html:
                    result.form_pages.append({"url": form_url, "html": html, "source": "auto"})
                    result.pages_scanned.append({"url": form_url, "label": "Form Page", "source": "auto"})

        # Step 6: Fetch any extra user-specified pages (scanned as additional form/content pages)
        for extra_url in user_extra[:3]:
            html = await fetch_page(client, extra_url)
            if html:
                result.form_pages.append({"url": extra_url, "html": html, "source": "user"})
                result.pages_scanned.append({"url": extra_url, "label": "Additional Page", "source": "user"})

    return result
