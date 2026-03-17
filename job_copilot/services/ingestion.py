from __future__ import annotations

import csv
from pathlib import Path
from urllib.parse import urlparse

from job_copilot.models import JobRecord


def parse_manual_job_url(url: str) -> JobRecord:
    host = urlparse(url).netloc.lower()
    platform = "manual_url"
    if "linkedin" in host:
        platform = "linkedin"
    elif "indeed" in host:
        platform = "indeed"

    return JobRecord(
        external_id=url,
        source_platform=platform,
        ingestion_method="manual_url",
        title="Manual intake: update title",
        company="Unknown company",
        application_url=url,
        source_confidence=0.4,
        fit_summary="Waiting for richer job details.",
        risks_summary="Manual URL ingestion needs description enrichment.",
    )


def import_csv_jobs(path: Path) -> list[JobRecord]:
    jobs: list[JobRecord] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            jobs.append(
                JobRecord(
                    external_id=row.get("external_id") or row.get("application_url") or row.get("title", "csv-row"),
                    source_platform=row.get("source_platform", "csv_import"),
                    ingestion_method="csv_import",
                    title=row.get("title", "Untitled role"),
                    company=row.get("company", "Unknown company"),
                    location=row.get("location", ""),
                    work_arrangement=row.get("work_arrangement", ""),
                    salary_text=row.get("salary_text", ""),
                    application_url=row.get("application_url", ""),
                    description=row.get("description", ""),
                    posting_date=row.get("posting_date", ""),
                    employment_type=row.get("employment_type", ""),
                    seniority_level=row.get("seniority_level", ""),
                    required_skills=row.get("required_skills", ""),
                    preferred_skills=row.get("preferred_skills", ""),
                    sponsorship_hints=row.get("sponsorship_hints", ""),
                    source_confidence=float(row.get("source_confidence", 0.6)),
                )
            )
    return jobs


def load_seed_jobs() -> list[JobRecord]:
    return [
        JobRecord(
            external_id="greenhouse:demo-1",
            source_platform="greenhouse",
            ingestion_method="public_api",
            title="Software Engineer, Backend",
            company="Acme AI",
            location="New York, NY",
            work_arrangement="Hybrid",
            salary_text="$140k-$180k",
            application_url="https://boards.greenhouse.io/example/jobs/1",
            description="Python backend role focused on APIs, data pipelines, and platform engineering.",
            posting_date="2026-03-10",
            employment_type="Full-time",
            seniority_level="Mid-Senior",
            required_skills="Python, SQL, APIs, Cloud",
            preferred_skills="LLM tooling, ETL, FastAPI",
            sponsorship_hints="Sponsorship not stated",
            source_confidence=0.95,
        ),
        JobRecord(
            external_id="lever:demo-1",
            source_platform="lever",
            ingestion_method="public_api",
            title="Machine Learning Engineer",
            company="Northwind Labs",
            location="Remote, US",
            work_arrangement="Remote",
            salary_text="",
            application_url="https://jobs.lever.co/example/1",
            description="Applied ML role with production model deployment and experimentation responsibilities.",
            posting_date="2026-03-09",
            employment_type="Full-time",
            seniority_level="Senior",
            required_skills="Python, ML, PyTorch, Experimentation",
            preferred_skills="MLOps, NLP, Retrieval",
            sponsorship_hints="Global hiring noted",
            source_confidence=0.95,
        ),
        JobRecord(
            external_id="ashby:demo-1",
            source_platform="ashby",
            ingestion_method="public_api",
            title="Data Scientist",
            company="SignalWorks",
            location="Boston, MA",
            work_arrangement="Onsite",
            salary_text="$120k-$150k",
            application_url="https://jobs.ashbyhq.com/example/1",
            description="Product-focused data science role with experimentation and analytics ownership.",
            posting_date="2026-03-08",
            employment_type="Full-time",
            seniority_level="Mid-Level",
            required_skills="SQL, Python, Experimentation, Statistics",
            preferred_skills="A/B testing, Product analytics",
            sponsorship_hints="No sponsorship",
            source_confidence=0.95,
        ),
    ]
