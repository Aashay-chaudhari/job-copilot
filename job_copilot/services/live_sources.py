from __future__ import annotations

import json
import os
from dataclasses import dataclass
from html import unescape
from typing import Any
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from job_copilot.models import JobRecord
from job_copilot.services.source_catalog import SourceSpec


class SourceFetchError(RuntimeError):
    pass


@dataclass(slots=True)
class SyncResult:
    source: str
    fetched: int
    error: str = ""


def _fetch_json(url: str, headers: dict[str, str] | None = None) -> Any:
    timeout = int(os.getenv("JOB_COPILOT_HTTP_TIMEOUT", "20") or "20")
    default_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
        "Accept": "application/json,text/plain,*/*",
    }
    if headers:
        default_headers.update(headers)
    request = Request(url, headers=default_headers)
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        payload = response.read().decode(charset)
    return json.loads(payload)


def _clean_text(value: str) -> str:
    return " ".join(unescape(value or "").split())


def _extract_greenhouse_salary(metadata: Any) -> str:
    if not isinstance(metadata, list):
        return ""
    for item in metadata:
        name = str(item.get("name", "")).lower()
        if "salary" in name or "compensation" in name:
            return str(item.get("value", ""))
    return ""


def fetch_greenhouse_jobs(source: SourceSpec) -> list[JobRecord]:
    board_token = source.identifier
    url = f"https://boards-api.greenhouse.io/v1/boards/{quote(board_token)}/jobs?content=true"
    payload = _fetch_json(url)
    jobs: list[JobRecord] = []
    for item in payload.get("jobs", []):
        offices = item.get("offices") or []
        departments = item.get("departments") or []
        location = item.get("location", {}).get("name", "")
        if not location and offices:
            location = offices[0].get("location") or offices[0].get("name", "")

        jobs.append(
            JobRecord(
                external_id=f"greenhouse:{board_token}:{item.get('id')}",
                source_platform="greenhouse",
                ingestion_method="public_api",
                title=item.get("title", "Untitled role"),
                company=source.name,
                location=location,
                work_arrangement="",
                salary_text=_extract_greenhouse_salary(item.get("metadata")),
                application_url=item.get("absolute_url", ""),
                description=_clean_text(item.get("content", "")),
                posting_date=item.get("updated_at", ""),
                employment_type="",
                seniority_level="",
                required_skills="",
                preferred_skills="",
                sponsorship_hints="",
                source_confidence=0.95,
                notes=(
                    f"Greenhouse board token: {board_token}. "
                    f"Departments: {', '.join(dept.get('name', '') for dept in departments if dept.get('name'))}. "
                    f"Offices: {', '.join(office.get('name', '') for office in offices if office.get('name'))}."
                ).strip(),
            )
        )
    return jobs


def _format_lever_salary(salary: Any) -> str:
    if not isinstance(salary, dict):
        return ""
    currency = salary.get("currency", "")
    interval = salary.get("interval", "")
    lower = salary.get("min")
    upper = salary.get("max")
    if lower is None and upper is None:
        return ""
    return f"{currency} {lower}-{upper} / {interval}".strip()


def fetch_lever_jobs(source: SourceSpec) -> list[JobRecord]:
    site = source.identifier
    url = f"https://api.lever.co/v0/postings/{quote(site)}?mode=json&limit=100"
    payload = _fetch_json(url)
    jobs: list[JobRecord] = []
    for item in payload:
        categories = item.get("categories") or {}
        location = categories.get("location") or item.get("location") or ""
        department = categories.get("department") or ""
        team = categories.get("team") or ""
        work_arrangement = item.get("workplaceType") or ""
        jobs.append(
            JobRecord(
                external_id=f"lever:{site}:{item.get('id')}",
                source_platform="lever",
                ingestion_method="public_api",
                title=item.get("text", "Untitled role"),
                company=source.name,
                location=location,
                work_arrangement=work_arrangement,
                salary_text=_format_lever_salary(item.get("salaryRange")),
                application_url=item.get("hostedUrl", "") or item.get("applyUrl", ""),
                description=_clean_text(item.get("descriptionPlain") or item.get("description", "")),
                posting_date=item.get("createdAt", ""),
                employment_type=categories.get("commitment", ""),
                seniority_level=categories.get("level", ""),
                required_skills="",
                preferred_skills="",
                sponsorship_hints="",
                source_confidence=0.95,
                notes=f"Lever site: {site}. Department: {department}. Team: {team}.",
            )
        )
    return jobs


def _format_ashby_compensation(job: dict[str, Any]) -> str:
    compensation = job.get("compensation")
    if not isinstance(compensation, dict):
        return ""
    return (
        compensation.get("compensationTierSummary")
        or compensation.get("scrapeableCompensationSalarySummary")
        or ""
    )


def fetch_ashby_jobs(source: SourceSpec) -> list[JobRecord]:
    board = source.identifier
    url = f"https://api.ashbyhq.com/posting-api/job-board/{quote(board)}?includeCompensation=true"
    payload = _fetch_json(url)
    jobs: list[JobRecord] = []
    for item in payload.get("jobs", []):
        jobs.append(
            JobRecord(
                external_id=f"ashby:{board}:{item.get('jobUrl') or item.get('applyUrl')}",
                source_platform="ashby",
                ingestion_method="public_api",
                title=item.get("title", "Untitled role"),
                company=source.name,
                location=item.get("location", ""),
                work_arrangement=item.get("workplaceType", "Remote" if item.get("isRemote") else ""),
                salary_text=_format_ashby_compensation(item),
                application_url=item.get("applyUrl", "") or item.get("jobUrl", ""),
                description=_clean_text(item.get("descriptionPlain") or item.get("descriptionHtml", "")),
                posting_date=item.get("publishedAt", ""),
                employment_type=item.get("employmentType", ""),
                seniority_level="",
                required_skills="",
                preferred_skills="",
                sponsorship_hints="",
                source_confidence=0.95,
                notes=f"Ashby board: {board}. Team: {item.get('team', '')}. Department: {item.get('department', '')}.",
            )
        )
    return jobs


def fetch_adzuna_jobs(source: SourceSpec) -> list[JobRecord]:
    app_id = os.getenv("ADZUNA_APP_ID", "").strip()
    app_key = os.getenv("ADZUNA_APP_KEY", "").strip()
    country = os.getenv("JOB_COPILOT_COUNTRY", "us").strip() or "us"
    location = os.getenv("JOB_COPILOT_DEFAULT_LOCATION", "").strip()
    if not app_id or not app_key:
        raise SourceFetchError("Adzuna requires ADZUNA_APP_ID and ADZUNA_APP_KEY environment variables.")

    jobs: list[JobRecord] = []
    max_pages = 5
    for page in range(1, max_pages + 1):
        params = {
            "app_id": app_id,
            "app_key": app_key,
            "results_per_page": 50,
            "what": source.identifier,
            "content-type": "application/json",
        }
        if location:
            params["where"] = location
        url = f"https://api.adzuna.com/v1/api/jobs/{quote(country)}/search/{page}?{urlencode(params)}"
        payload = _fetch_json(url)
        results = payload.get("results", [])
        if not results:
            break
        for item in results:
            company_name = str((item.get("company") or {}).get("display_name") or source.name).strip() or source.name
            item_location = str((item.get("location") or {}).get("display_name") or "").strip()
            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")
            salary_text = ""
            if salary_min is not None or salary_max is not None:
                salary_text = f"USD {salary_min or ''}-{salary_max or ''}".strip("-")
            jobs.append(
                JobRecord(
                    external_id=f"adzuna:{country}:{item.get('id')}",
                    source_platform="adzuna",
                    ingestion_method="partner_api",
                    title=item.get("title", "Untitled role"),
                    company=company_name,
                    location=item_location,
                    work_arrangement="",
                    salary_text=salary_text,
                    application_url=item.get("redirect_url", ""),
                    description=_clean_text(item.get("description", "")),
                    posting_date=item.get("created", ""),
                    employment_type=item.get("contract_time", "") or item.get("contract_type", ""),
                    seniority_level="",
                    required_skills="",
                    preferred_skills="",
                    sponsorship_hints="Sponsorship unknown; infer later from employer history.",
                    source_confidence=0.85,
                    notes=(
                        f"Adzuna query: {source.identifier}. "
                        f"Page: {page}/{max_pages}. "
                        f"Category: {((item.get('category') or {}).get('label')) or ''}"
                    ),
                )
            )
        if len(results) < 50:
            break
    return jobs


def fetch_remotive_jobs(source: SourceSpec) -> list[JobRecord]:
    query = source.identifier.strip()
    params = {}
    if query:
        params["search"] = query
    url = "https://remotive.com/api/remote-jobs"
    if params:
        url = f"{url}?{urlencode(params)}"
    payload = _fetch_json(url)
    jobs: list[JobRecord] = []
    for item in payload.get("jobs", []):
        salary_text = str(item.get("salary", "") or "")
        jobs.append(
            JobRecord(
                external_id=f"remotive:{item.get('id')}",
                source_platform="remotive",
                ingestion_method="public_api",
                title=item.get("title", "Untitled role"),
                company=item.get("company_name", "Unknown company"),
                location=item.get("candidate_required_location", "Remote"),
                work_arrangement="Remote",
                salary_text=salary_text,
                application_url=item.get("url", ""),
                description=_clean_text(item.get("description", "")),
                posting_date=item.get("publication_date", ""),
                employment_type=item.get("job_type", ""),
                seniority_level="",
                required_skills="",
                preferred_skills="",
                sponsorship_hints="Sponsorship unknown; infer later from employer history.",
                source_confidence=0.85,
                notes=f"Remotive category: {item.get('category', '')}. Source URL should retain Remotive attribution.",
            )
        )
    return jobs


def fetch_jooble_jobs(source: SourceSpec) -> list[JobRecord]:
    api_key = os.getenv("JOOBLE_API_KEY", "").strip()
    location = os.getenv("JOB_COPILOT_DEFAULT_LOCATION", "").strip()
    timeout = int(os.getenv("JOB_COPILOT_HTTP_TIMEOUT", "20") or "20")
    if not api_key:
        raise SourceFetchError("Jooble requires JOOBLE_API_KEY environment variable.")

    payload = json.dumps(
        {
            "keywords": source.identifier,
            "location": location,
            "page": 1,
            "ResultOnPage": 50,
        }
    ).encode("utf-8")
    request = Request(
        f"https://jooble.org/api/{quote(api_key)}",
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        result = json.loads(response.read().decode(charset))

    jobs: list[JobRecord] = []
    max_pages = 3
    for page in range(1, max_pages + 1):
        payload = json.dumps(
            {
                "keywords": source.identifier,
                "location": location,
                "page": page,
                "ResultOnPage": 50,
            }
        ).encode("utf-8")
        request = Request(
            f"https://jooble.org/api/{quote(api_key)}",
            data=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            result = json.loads(response.read().decode(charset))

        page_jobs = result.get("jobs", [])
        if not page_jobs:
            break
        for item in page_jobs:
            jobs.append(
                JobRecord(
                    external_id=f"jooble:{item.get('id') or item.get('link')}",
                    source_platform="jooble",
                    ingestion_method="partner_api",
                    title=item.get("title", "Untitled role"),
                    company=item.get("company", "Unknown company"),
                    location=item.get("location", ""),
                    work_arrangement="",
                    salary_text=str(item.get("salary", "") or ""),
                    application_url=item.get("link", ""),
                    description=_clean_text(item.get("jobDescription", "") or item.get("snippet", "")),
                    posting_date=item.get("updated", "") or item.get("pubdate", ""),
                    employment_type=item.get("type", ""),
                    seniority_level="",
                    required_skills="",
                    preferred_skills="",
                    sponsorship_hints="Sponsorship unknown; infer later from employer history.",
                    source_confidence=0.8,
                    notes=f"Jooble query: {source.identifier}. Page: {page}/{max_pages}",
                )
            )
        if len(page_jobs) < 50:
            break
    return jobs


def fetch_serpapi_jobs(source: SourceSpec) -> list[JobRecord]:
    api_key = os.getenv("SERPAPI_API_KEY", "").strip()
    location = os.getenv("JOB_COPILOT_DEFAULT_LOCATION", "").strip()
    country = os.getenv("JOB_COPILOT_COUNTRY", "us").strip() or "us"
    if not api_key:
        raise SourceFetchError("SerpApi requires SERPAPI_API_KEY environment variable.")

    params = {
        "engine": "google_jobs",
        "q": source.identifier,
        "api_key": api_key,
        "hl": "en",
        "gl": country,
    }
    if location:
        params["location"] = location
    url = f"https://serpapi.com/search?{urlencode(params)}"
    payload = _fetch_json(url)

    jobs: list[JobRecord] = []
    for item in payload.get("jobs_results", []):
        apply_options = item.get("apply_options") or []
        apply_url = ""
        if apply_options and isinstance(apply_options, list):
            first_option = apply_options[0]
            if isinstance(first_option, dict):
                apply_url = str(first_option.get("link", "") or first_option.get("apply_link", ""))
        if not apply_url:
            related_links = item.get("related_links") or []
            if related_links and isinstance(related_links, list):
                first_related = related_links[0]
                if isinstance(first_related, dict):
                    apply_url = str(first_related.get("link", ""))

        detected_extensions = item.get("detected_extensions") or {}
        salary_text = str(detected_extensions.get("salary", "")) if isinstance(detected_extensions, dict) else ""
        posted_at = str(detected_extensions.get("posted_at", "")) if isinstance(detected_extensions, dict) else ""
        work_arrangement = "Remote" if "remote" in str(detected_extensions).lower() else ""

        jobs.append(
            JobRecord(
                external_id=f"serpapi:{item.get('job_id') or item.get('title')}:{item.get('company_name')}",
                source_platform="serpapi",
                ingestion_method="partner_api",
                title=item.get("title", "Untitled role"),
                company=item.get("company_name", "Unknown company"),
                location=item.get("location", ""),
                work_arrangement=work_arrangement,
                salary_text=salary_text,
                application_url=apply_url,
                description=_clean_text(item.get("description", "")),
                posting_date=posted_at,
                employment_type="",
                seniority_level="",
                required_skills="",
                preferred_skills="",
                sponsorship_hints="Sponsorship unknown; infer later from employer history.",
                source_confidence=0.8,
                notes=f"SerpApi Google Jobs query: {source.identifier}",
            )
        )
    return jobs


def sync_source(source: SourceSpec) -> list[JobRecord]:
    try:
        if source.platform == "greenhouse":
            return fetch_greenhouse_jobs(source)
        if source.platform == "lever":
            return fetch_lever_jobs(source)
        if source.platform == "ashby":
            return fetch_ashby_jobs(source)
        if source.platform == "adzuna":
            return fetch_adzuna_jobs(source)
        if source.platform == "remotive":
            return fetch_remotive_jobs(source)
        if source.platform == "jooble":
            return fetch_jooble_jobs(source)
        if source.platform == "serpapi":
            return fetch_serpapi_jobs(source)
        raise SourceFetchError(f"Unsupported live source: {source.platform}")
    except Exception as exc:
        raise SourceFetchError(str(exc)) from exc
