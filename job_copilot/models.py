from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


VALID_STATUSES = (
    "discovered",
    "shortlisted",
    "ready_to_apply",
    "applied",
    "recruiter_contacted",
    "interview",
    "rejected",
    "archived",
)


@dataclass(slots=True)
class JobRecord:
    external_id: str
    source_platform: str
    ingestion_method: str
    title: str
    company: str
    location: str = ""
    work_arrangement: str = ""
    salary_text: str = ""
    application_url: str = ""
    description: str = ""
    posting_date: Optional[str] = None
    employment_type: str = ""
    seniority_level: str = ""
    required_skills: str = ""
    preferred_skills: str = ""
    sponsorship_hints: str = ""
    source_confidence: float = 0.5
    last_seen_at: str = field(default_factory=lambda: datetime.utcnow().isoformat(timespec="seconds"))
    fit_score: int = 0
    fit_summary: str = ""
    risks_summary: str = ""
    next_action: str = "Review"
    status: str = "discovered"
    notes: str = ""
    discovered_from_url: str = ""


@dataclass(slots=True)
class PrepArtifacts:
    job_id: int
    tailored_resume_notes: str = ""
    tailored_summary: str = ""
    selected_experience_evidence: str = ""
    tailored_bullets: str = ""
    screening_answers: str = ""
    cover_letter_draft: str = ""
    recruiter_outreach: str = ""
    referral_request: str = ""
    interview_prep: str = ""
    ai_fit_summary: str = ""
    ai_matching_evidence: str = ""
    ai_red_flags: str = ""
    ai_missing_requirements: str = ""
    ai_provider: str = ""
    tailoring_review_notes: str = ""
    tailoring_review_status: str = ""
    resume_markdown_path: str = ""
    resume_html_path: str = ""
    resume_pdf_path: str = ""
