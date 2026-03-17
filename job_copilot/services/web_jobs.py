from __future__ import annotations

import json
import os
import re
from html import unescape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import quote_plus, urljoin, urlparse
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from job_copilot.models import JobRecord
from job_copilot.services.live_sources import SourceFetchError


DEFAULT_DISCOVERY_QUERIES = [
    'site:boards.greenhouse.io ("data engineer" OR "ai engineer" OR "gen ai engineer" OR "machine learning engineer")',
    'site:jobs.lever.co ("data engineer" OR "ai engineer" OR "gen ai engineer" OR "machine learning engineer")',
    'site:jobs.ashbyhq.com ("data engineer" OR "ai engineer" OR "gen ai engineer" OR "machine learning engineer")',
    '("ai engineer" OR "gen ai engineer" OR "applied ai engineer") ("apply" OR "careers")',
    '("snowflake dbt engineer" OR "data migration engineer" OR "sql migration") ("apply" OR "careers")',
    '("retrieval engineer" OR "search engineer" OR "ai platform engineer") ("apply" OR "careers")',
]


class _ApplyLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._current_href = ""
        self._current_text: list[str] = []
        self._capture = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        attr_map = dict(attrs)
        self._current_href = attr_map.get("href") or ""
        self._current_text = []
        self._capture = True

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._current_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "a" or not self._capture:
            return
        text = " ".join(" ".join(self._current_text).split())
        self.links.append((self._current_href, text))
        self._capture = False


class _TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            text = " ".join(data.split())
            if text:
                self.parts.append(text)


def _http_get(url: str, headers: dict[str, str] | None = None) -> tuple[str, str]:
    timeout = int(os.getenv("JOB_COPILOT_HTTP_TIMEOUT", "20") or "20")
    request_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
        "Accept": "application/json,text/plain,*/*",
    }
    if headers:
        request_headers.update(headers)
    request = Request(url, headers=request_headers)
    try:
        with urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            body = response.read().decode(charset, errors="replace")
            return body, response.geturl()
    except HTTPError as exc:
        charset = exc.headers.get_content_charset() or "utf-8"
        body = exc.read().decode(charset, errors="replace")
        raise SourceFetchError(f"HTTP {exc.code}: {body[:300]}") from exc


def _extract_json_ld(html: str) -> list[dict[str, Any]]:
    matches = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    payloads: list[dict[str, Any]] = []
    for match in matches:
        text = unescape(match).strip()
        if not text:
            continue
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, list):
            payloads.extend(item for item in parsed if isinstance(item, dict))
        elif isinstance(parsed, dict):
            payloads.append(parsed)
    return payloads


def _find_jobposting(nodes: list[dict[str, Any]]) -> dict[str, Any] | None:
    for node in nodes:
        node_type = node.get("@type")
        if node_type == "JobPosting":
            return node
        if isinstance(node_type, list) and "JobPosting" in node_type:
            return node
        graph = node.get("@graph")
        if isinstance(graph, list):
            nested = _find_jobposting([item for item in graph if isinstance(item, dict)])
            if nested:
                return nested
    return None


def _textify(value: Any) -> str:
    if isinstance(value, str):
        return " ".join(unescape(value).split())
    if isinstance(value, list):
        return ", ".join(_textify(item) for item in value if item)
    if isinstance(value, dict):
        return _textify(value.get("name") or value.get("value") or "")
    return ""


def _extract_location(job_posting: dict[str, Any]) -> str:
    location = job_posting.get("jobLocation")
    if isinstance(location, list):
        return "; ".join(_extract_location({"jobLocation": item}) for item in location if item)
    if isinstance(location, dict):
        address = location.get("address", {})
        if isinstance(address, dict):
            parts = [
                _textify(address.get("addressLocality")),
                _textify(address.get("addressRegion")),
                _textify(address.get("addressCountry")),
            ]
            return ", ".join(part for part in parts if part)
    applicant_location = job_posting.get("applicantLocationRequirements")
    if applicant_location:
        return _textify(applicant_location)
    return ""


def _extract_apply_url(html: str, base_url: str, job_posting: dict[str, Any]) -> str:
    direct_url = _textify(job_posting.get("url"))
    if direct_url:
        return direct_url

    parser = _ApplyLinkParser()
    parser.feed(html)
    preferred_hrefs: list[str] = []
    for href, text in parser.links:
        lowered = text.lower()
        if any(token in lowered for token in ("apply", "apply now", "submit application")) and href:
            preferred_hrefs.append(urljoin(base_url, href))
    if preferred_hrefs:
        return preferred_hrefs[0]

    for href, _ in parser.links:
        if href and any(token in href.lower() for token in ("apply", "job", "careers")):
            return urljoin(base_url, href)
    return base_url


def _extract_title_from_html(html: str) -> str:
    header_patterns = [
        r"<h1[^>]*>(.*?)</h1>",
        r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\'](.*?)["\']',
        r"<title[^>]*>(.*?)</title>",
    ]
    for pattern in header_patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE | re.DOTALL)
        if match:
            return " ".join(unescape(re.sub(r"<[^>]+>", " ", match.group(1))).split())
    return "Untitled role"


def _extract_company_from_domain(final_url: str) -> str:
    host = urlparse(final_url).netloc.lower()
    host = host.replace("www.", "")
    parts = [part for part in host.split(".") if part and part not in {"com", "io", "net", "org", "jobs"}]
    if not parts:
        return host
    return parts[0].replace("-", " ").replace("_", " ").title()


def _extract_meta_content(html: str, attr_name: str, attr_value: str) -> str:
    pattern = (
        rf'<meta[^>]+{attr_name}=["\']{re.escape(attr_value)}["\'][^>]+content=["\'](.*?)["\']'
        rf'|<meta[^>]+content=["\'](.*?)["\'][^>]+{attr_name}=["\']{re.escape(attr_value)}["\']'
    )
    match = re.search(pattern, html, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return ""
    value = match.group(1) or match.group(2) or ""
    return " ".join(unescape(value).split())


def _extract_text_block(html: str) -> str:
    collector = _TextCollector()
    collector.feed(html)
    text = " ".join(collector.parts)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:8000]


def _guess_location_from_html(html: str) -> str:
    patterns = [
        r'["\']jobLocation["\']\s*:\s*["\'](.*?)["\']',
        r'["\']location["\']\s*:\s*["\'](.*?)["\']',
        r"(Remote|Hybrid|Onsite|On-site)(?:\s*[-,|]\s*[A-Za-z .]+)?",
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if match:
            return " ".join(unescape(match.group(1)).split())
    return ""


def _guess_posting_date(html: str) -> str:
    patterns = [
        r'["\']datePosted["\']\s*:\s*["\'](\d{4}-\d{2}-\d{2}[^"\']*)["\']',
        r'["\']publishedAt["\']\s*:\s*["\']([^"\']+)["\']',
        r'["\']updatedAt["\']\s*:\s*["\']([^"\']+)["\']',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if match:
            return match.group(1)
    return ""


def _guess_work_arrangement(description: str, location: str) -> str:
    text = f"{description} {location}".lower()
    if "remote" in text:
        return "Remote"
    if "hybrid" in text:
        return "Hybrid"
    if "onsite" in text or "on-site" in text or "on site" in text:
        return "Onsite"
    return ""


def _parse_job_from_html_fallback(url: str, html: str, final_url: str, discovered_from_url: str) -> JobRecord:
    title = _extract_title_from_html(html)
    company = (
        _extract_meta_content(html, "property", "og:site_name")
        or _extract_meta_content(html, "name", "application-name")
        or _extract_company_from_domain(final_url)
    )
    location = _guess_location_from_html(html)
    description = _extract_text_block(html)
    apply_url = _extract_apply_url(html, final_url, {})
    posting_date = _guess_posting_date(html)
    work_arrangement = _guess_work_arrangement(description, location)

    return JobRecord(
        external_id=f"public_web:{final_url}",
        source_platform="public_web_fallback",
        ingestion_method="public_web_html_fallback",
        title=title,
        company=company,
        location=location,
        work_arrangement=work_arrangement,
        salary_text="",
        application_url=apply_url,
        description=description,
        posting_date=posting_date,
        employment_type="",
        seniority_level="",
        required_skills="",
        preferred_skills="",
        sponsorship_hints="",
        source_confidence=0.55,
        notes="Parsed from public page HTML fallback because structured JobPosting markup was unavailable.",
        discovered_from_url=discovered_from_url,
    )


def parse_public_job_page(url: str, source_hint: str = "public_web", discovered_from_url: str = "") -> JobRecord:
    html, final_url = _http_get(url)
    nodes = _extract_json_ld(html)
    job_posting = _find_jobposting(nodes)
    if not job_posting:
        return _parse_job_from_html_fallback(url, html, final_url, discovered_from_url)

    company = _textify(job_posting.get("hiringOrganization")) or urlparse(final_url).netloc
    title = _textify(job_posting.get("title")) or "Untitled role"
    description = _textify(job_posting.get("description"))
    location = _extract_location(job_posting)
    employment_type = _textify(job_posting.get("employmentType"))
    salary = _textify(job_posting.get("baseSalary"))
    posting_date = _textify(job_posting.get("datePosted"))
    work_arrangement = ""
    remote_flag = str(job_posting.get("jobLocationType", "")).lower()
    if "telecommute" in remote_flag or "remote" in remote_flag:
        work_arrangement = "Remote"

    apply_url = _extract_apply_url(html, final_url, job_posting)

    return JobRecord(
        external_id=f"public_web:{final_url}",
        source_platform=source_hint,
        ingestion_method="public_web_page",
        title=title,
        company=company,
        location=location,
        work_arrangement=work_arrangement,
        salary_text=salary,
        application_url=apply_url,
        description=description,
        posting_date=posting_date,
        employment_type=employment_type,
        seniority_level="",
        required_skills="",
        preferred_skills="",
        sponsorship_hints="",
        source_confidence=0.8,
        notes="Parsed from public page JSON-LD JobPosting markup.",
        discovered_from_url=discovered_from_url,
    )


def google_discover_job_urls(query: str, max_results: int = 10) -> list[str]:
    api_key = os.getenv("GOOGLE_CSE_API_KEY", "").strip()
    cx = os.getenv("GOOGLE_CSE_CX", "").strip()
    if not api_key or not cx:
        raise SourceFetchError("Google discovery requires GOOGLE_CSE_API_KEY and GOOGLE_CSE_CX environment variables.")

    safe_query = quote_plus(query)
    url = (
        "https://www.googleapis.com/customsearch/v1"
        f"?key={api_key}&cx={cx}&q={safe_query}&num={min(max_results, 10)}"
    )
    payload, _ = _http_get(url)
    data = json.loads(payload)
    return [item.get("link", "") for item in data.get("items", []) if item.get("link")]


def discover_and_parse_jobs(query: str, max_results: int = 10) -> list[JobRecord]:
    records: list[JobRecord] = []
    for url in google_discover_job_urls(query, max_results=max_results):
        try:
            records.append(parse_public_job_page(url, source_hint="google_discovery", discovered_from_url=url))
        except Exception:
            continue
    return records
