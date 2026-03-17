from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable

from job_copilot.config import DATA_DIR, DB_PATH
from job_copilot.models import JobRecord, PrepArtifacts, VALID_STATUSES


SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    external_id TEXT NOT NULL,
    source_platform TEXT NOT NULL,
    ingestion_method TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT,
    work_arrangement TEXT,
    salary_text TEXT,
    application_url TEXT,
    description TEXT,
    posting_date TEXT,
    employment_type TEXT,
    seniority_level TEXT,
    required_skills TEXT,
    preferred_skills TEXT,
    sponsorship_hints TEXT,
    source_confidence REAL DEFAULT 0.5,
    last_seen_at TEXT NOT NULL,
    normalized_key TEXT NOT NULL,
    fit_score INTEGER DEFAULT 0,
    fit_summary TEXT,
    risks_summary TEXT,
    next_action TEXT,
    status TEXT NOT NULL DEFAULT 'discovered',
    notes TEXT,
    discovered_from_url TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(normalized_key)
);

CREATE TABLE IF NOT EXISTS prep_artifacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL UNIQUE,
    tailored_resume_notes TEXT,
    tailored_summary TEXT,
    selected_experience_evidence TEXT,
    tailored_bullets TEXT,
    screening_answers TEXT,
    cover_letter_draft TEXT,
    recruiter_outreach TEXT,
    referral_request TEXT,
    interview_prep TEXT,
    ai_fit_summary TEXT,
    ai_matching_evidence TEXT,
    ai_red_flags TEXT,
    ai_missing_requirements TEXT,
    ai_provider TEXT,
    tailoring_review_notes TEXT,
    tailoring_review_status TEXT,
    resume_markdown_path TEXT,
    resume_html_path TEXT,
    resume_pdf_path TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(job_id) REFERENCES jobs(id) ON DELETE CASCADE
);
"""

MIGRATIONS = [
    ("jobs", "discovered_from_url", "ALTER TABLE jobs ADD COLUMN discovered_from_url TEXT"),
    ("prep_artifacts", "ai_fit_summary", "ALTER TABLE prep_artifacts ADD COLUMN ai_fit_summary TEXT"),
    ("prep_artifacts", "ai_matching_evidence", "ALTER TABLE prep_artifacts ADD COLUMN ai_matching_evidence TEXT"),
    ("prep_artifacts", "ai_red_flags", "ALTER TABLE prep_artifacts ADD COLUMN ai_red_flags TEXT"),
    ("prep_artifacts", "ai_missing_requirements", "ALTER TABLE prep_artifacts ADD COLUMN ai_missing_requirements TEXT"),
    ("prep_artifacts", "ai_provider", "ALTER TABLE prep_artifacts ADD COLUMN ai_provider TEXT"),
    ("prep_artifacts", "tailored_summary", "ALTER TABLE prep_artifacts ADD COLUMN tailored_summary TEXT"),
    ("prep_artifacts", "selected_experience_evidence", "ALTER TABLE prep_artifacts ADD COLUMN selected_experience_evidence TEXT"),
    ("prep_artifacts", "tailoring_review_notes", "ALTER TABLE prep_artifacts ADD COLUMN tailoring_review_notes TEXT"),
    ("prep_artifacts", "tailoring_review_status", "ALTER TABLE prep_artifacts ADD COLUMN tailoring_review_status TEXT"),
    ("prep_artifacts", "resume_markdown_path", "ALTER TABLE prep_artifacts ADD COLUMN resume_markdown_path TEXT"),
    ("prep_artifacts", "resume_html_path", "ALTER TABLE prep_artifacts ADD COLUMN resume_html_path TEXT"),
    ("prep_artifacts", "resume_pdf_path", "ALTER TABLE prep_artifacts ADD COLUMN resume_pdf_path TEXT"),
]


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def get_connection() -> sqlite3.Connection:
    ensure_data_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        for table_name, column_name, statement in MIGRATIONS:
            columns = {
                row["name"]
                for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
            }
            if column_name not in columns:
                conn.execute(statement)


def make_normalized_key(job: JobRecord) -> str:
    parts = [
        job.company.strip().lower(),
        job.title.strip().lower(),
        job.location.strip().lower(),
        job.application_url.strip().lower(),
    ]
    return "|".join(parts)


def upsert_job(job: JobRecord) -> int:
    normalized_key = make_normalized_key(job)
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO jobs (
                external_id, source_platform, ingestion_method, title, company, location,
                work_arrangement, salary_text, application_url, description, posting_date,
                employment_type, seniority_level, required_skills, preferred_skills,
                sponsorship_hints, source_confidence, last_seen_at, normalized_key,
                fit_score, fit_summary, risks_summary, next_action, status, notes, discovered_from_url
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(normalized_key) DO UPDATE SET
                external_id = excluded.external_id,
                source_platform = excluded.source_platform,
                ingestion_method = excluded.ingestion_method,
                description = excluded.description,
                posting_date = excluded.posting_date,
                required_skills = excluded.required_skills,
                preferred_skills = excluded.preferred_skills,
                sponsorship_hints = excluded.sponsorship_hints,
                source_confidence = excluded.source_confidence,
                last_seen_at = excluded.last_seen_at,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                job.external_id,
                job.source_platform,
                job.ingestion_method,
                job.title,
                job.company,
                job.location,
                job.work_arrangement,
                job.salary_text,
                job.application_url,
                job.description,
                job.posting_date,
                job.employment_type,
                job.seniority_level,
                job.required_skills,
                job.preferred_skills,
                job.sponsorship_hints,
                job.source_confidence,
                job.last_seen_at,
                normalized_key,
                job.fit_score,
                job.fit_summary,
                job.risks_summary,
                job.next_action,
                job.status,
                job.notes,
                job.discovered_from_url,
            ),
        )
        row = conn.execute("SELECT id FROM jobs WHERE normalized_key = ?", (normalized_key,)).fetchone()
        return int(row["id"])


def upsert_prep_artifacts(artifacts: PrepArtifacts) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO prep_artifacts (
                job_id, tailored_resume_notes, tailored_summary, selected_experience_evidence,
                tailored_bullets, screening_answers, cover_letter_draft, recruiter_outreach,
                referral_request, interview_prep, tailoring_review_notes, tailoring_review_status,
                resume_markdown_path, resume_html_path, resume_pdf_path
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                tailored_resume_notes = excluded.tailored_resume_notes,
                tailored_summary = excluded.tailored_summary,
                selected_experience_evidence = excluded.selected_experience_evidence,
                tailored_bullets = excluded.tailored_bullets,
                screening_answers = excluded.screening_answers,
                cover_letter_draft = excluded.cover_letter_draft,
                recruiter_outreach = excluded.recruiter_outreach,
                referral_request = excluded.referral_request,
                interview_prep = excluded.interview_prep,
                tailoring_review_notes = excluded.tailoring_review_notes,
                tailoring_review_status = excluded.tailoring_review_status,
                resume_markdown_path = excluded.resume_markdown_path,
                resume_html_path = excluded.resume_html_path,
                resume_pdf_path = excluded.resume_pdf_path,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                artifacts.job_id,
                artifacts.tailored_resume_notes,
                artifacts.tailored_summary,
                artifacts.selected_experience_evidence,
                artifacts.tailored_bullets,
                artifacts.screening_answers,
                artifacts.cover_letter_draft,
                artifacts.recruiter_outreach,
                artifacts.referral_request,
                artifacts.interview_prep,
                artifacts.tailoring_review_notes,
                artifacts.tailoring_review_status,
                artifacts.resume_markdown_path,
                artifacts.resume_html_path,
                artifacts.resume_pdf_path,
            ),
        )


def list_jobs(status: str | None = None) -> list[sqlite3.Row]:
    query = """
        SELECT jobs.*, prep_artifacts.tailored_resume_notes, prep_artifacts.tailored_bullets,
               prep_artifacts.tailored_summary, prep_artifacts.selected_experience_evidence,
               prep_artifacts.screening_answers, prep_artifacts.cover_letter_draft,
               prep_artifacts.recruiter_outreach, prep_artifacts.referral_request,
               prep_artifacts.interview_prep, prep_artifacts.ai_fit_summary,
               prep_artifacts.ai_matching_evidence, prep_artifacts.ai_red_flags,
               prep_artifacts.ai_missing_requirements, prep_artifacts.ai_provider,
               prep_artifacts.tailoring_review_notes, prep_artifacts.tailoring_review_status,
               prep_artifacts.resume_markdown_path, prep_artifacts.resume_html_path,
               prep_artifacts.resume_pdf_path
        FROM jobs
        LEFT JOIN prep_artifacts ON prep_artifacts.job_id = jobs.id
    """
    params: tuple[str, ...] = ()
    if status:
        query += " WHERE jobs.status = ?"
        params = (status,)
    query += " ORDER BY jobs.fit_score DESC, jobs.last_seen_at DESC"
    with get_connection() as conn:
        return list(conn.execute(query, params).fetchall())


def get_job(job_id: int) -> sqlite3.Row | None:
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT jobs.*, prep_artifacts.tailored_resume_notes, prep_artifacts.tailored_bullets,
                   prep_artifacts.tailored_summary, prep_artifacts.selected_experience_evidence,
                   prep_artifacts.screening_answers, prep_artifacts.cover_letter_draft,
                   prep_artifacts.recruiter_outreach, prep_artifacts.referral_request,
                   prep_artifacts.interview_prep, prep_artifacts.ai_fit_summary,
                   prep_artifacts.ai_matching_evidence, prep_artifacts.ai_red_flags,
                   prep_artifacts.ai_missing_requirements, prep_artifacts.ai_provider,
                   prep_artifacts.tailoring_review_notes, prep_artifacts.tailoring_review_status,
                   prep_artifacts.resume_markdown_path, prep_artifacts.resume_html_path,
                   prep_artifacts.resume_pdf_path
            FROM jobs
            LEFT JOIN prep_artifacts ON prep_artifacts.job_id = jobs.id
            WHERE jobs.id = ?
            """,
            (job_id,),
        ).fetchone()


def update_ai_artifacts(job_id: int, ai_fields: dict[str, str]) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO prep_artifacts (
                job_id, ai_fit_summary, ai_matching_evidence, ai_red_flags,
                ai_missing_requirements, ai_provider
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                ai_fit_summary = excluded.ai_fit_summary,
                ai_matching_evidence = excluded.ai_matching_evidence,
                ai_red_flags = excluded.ai_red_flags,
                ai_missing_requirements = excluded.ai_missing_requirements,
                ai_provider = excluded.ai_provider,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                job_id,
                ai_fields.get("ai_fit_summary", ""),
                ai_fields.get("ai_matching_evidence", ""),
                ai_fields.get("ai_red_flags", ""),
                ai_fields.get("ai_missing_requirements", ""),
                ai_fields.get("ai_provider", ""),
            ),
        )


def update_resume_tailoring(job_id: int, tailoring_fields: dict[str, str]) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO prep_artifacts (
                job_id, tailored_resume_notes, tailored_summary, selected_experience_evidence,
                tailored_bullets, tailoring_review_notes, tailoring_review_status, ai_provider
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                tailored_resume_notes = excluded.tailored_resume_notes,
                tailored_summary = excluded.tailored_summary,
                selected_experience_evidence = excluded.selected_experience_evidence,
                tailored_bullets = excluded.tailored_bullets,
                tailoring_review_notes = excluded.tailoring_review_notes,
                tailoring_review_status = excluded.tailoring_review_status,
                ai_provider = excluded.ai_provider,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                job_id,
                tailoring_fields.get("tailored_resume_notes", ""),
                tailoring_fields.get("tailored_summary", ""),
                tailoring_fields.get("selected_experience_evidence", ""),
                tailoring_fields.get("tailored_bullets", ""),
                tailoring_fields.get("tailoring_review_notes", ""),
                tailoring_fields.get("tailoring_review_status", ""),
                tailoring_fields.get("ai_provider", ""),
            ),
        )


def update_resume_artifacts(job_id: int, artifact_fields: dict[str, str]) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO prep_artifacts (
                job_id, resume_markdown_path, resume_html_path, resume_pdf_path
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                resume_markdown_path = excluded.resume_markdown_path,
                resume_html_path = excluded.resume_html_path,
                resume_pdf_path = excluded.resume_pdf_path,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                job_id,
                artifact_fields.get("resume_markdown_path", ""),
                artifact_fields.get("resume_html_path", ""),
                artifact_fields.get("resume_pdf_path", ""),
            ),
        )


def update_job_status(job_id: int, status: str, notes: str, next_action: str) -> None:
    if status not in VALID_STATUSES:
        raise ValueError(f"Unsupported status: {status}")
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE jobs
            SET status = ?, notes = ?, next_action = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status, notes, next_action, job_id),
        )


def update_job_analysis(job_id: int, fit_score: int, fit_summary: str, risks_summary: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE jobs
            SET fit_score = ?, fit_summary = ?, risks_summary = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (fit_score, fit_summary, risks_summary, job_id),
        )


def update_job_ingestion_fields(
    job_id: int,
    *,
    description: str | None = None,
    posting_date: str | None = None,
    application_url: str | None = None,
    location: str | None = None,
    work_arrangement: str | None = None,
    notes: str | None = None,
    source_confidence: float | None = None,
) -> None:
    assignments: list[str] = []
    params: list[object] = []
    if description is not None:
        assignments.append("description = ?")
        params.append(description)
    if posting_date is not None:
        assignments.append("posting_date = ?")
        params.append(posting_date)
    if application_url is not None:
        assignments.append("application_url = ?")
        params.append(application_url)
    if location is not None:
        assignments.append("location = ?")
        params.append(location)
    if work_arrangement is not None:
        assignments.append("work_arrangement = ?")
        params.append(work_arrangement)
    if notes is not None:
        assignments.append("notes = ?")
        params.append(notes)
    if source_confidence is not None:
        assignments.append("source_confidence = ?")
        params.append(source_confidence)
    if not assignments:
        return

    assignments.append("updated_at = CURRENT_TIMESTAMP")
    params.append(job_id)
    query = f"UPDATE jobs SET {', '.join(assignments)} WHERE id = ?"
    with get_connection() as conn:
        conn.execute(query, tuple(params))


def seed_jobs(jobs: Iterable[JobRecord]) -> None:
    for job in jobs:
        upsert_job(job)


def clear_all_jobs() -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM prep_artifacts")
        conn.execute("DELETE FROM jobs")
