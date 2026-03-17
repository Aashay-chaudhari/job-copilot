from __future__ import annotations

from job_copilot.models import PrepArtifacts


def generate_prep(job_id: int, job: dict, profile: dict) -> PrepArtifacts:
    target_title = profile.get("headline", "your background")
    company = job.get("company", "the company")
    title = job.get("title", "the role")
    skills = job.get("required_skills", "the listed skills")

    return PrepArtifacts(
        job_id=job_id,
        tailored_resume_notes=f"Emphasize experience most relevant to {title} at {company}. Reorder bullets to foreground {skills}.",
        tailored_summary=f"{target_title} candidate aligned to {title} at {company}. Keep the summary tight and evidence-based.",
        selected_experience_evidence=(
            "Select the 2-4 experiences or projects that most directly match the role.\n"
            "- Prefer production data engineering, AI platform, or migration work when relevant.\n"
            "- Avoid stretching weakly related experience."
        ),
        tailored_bullets=(
            "- Reframe your strongest project around measurable impact.\n"
            "- Mirror the role language for key skills and domain terms.\n"
            "- Add one bullet showing direct ownership relevant to this job."
        ),
        screening_answers=(
            "Why this role?\n"
            f"- Connect {target_title} to the team's needs.\n\n"
            "Why this company?\n"
            f"- Mention the mission and why your background fits {company}."
        ),
        cover_letter_draft=(
            f"I am applying for the {title} role at {company}. "
            "My background aligns with the core requirements, and I can contribute quickly in areas that overlap with the posting."
        ),
        recruiter_outreach=(
            f"Hi, I applied for the {title} role and wanted to introduce myself. "
            "My background appears to match the team's needs, especially around the listed technical priorities."
        ),
        referral_request=(
            f"Hi, I found the {title} opening at {company}. "
            "If you think my background is relevant, I would appreciate any guidance or referral."
        ),
        interview_prep=(
            "- Prepare 3 stories tied to impact, ownership, and collaboration.\n"
            "- Review role-specific technical topics from the description.\n"
            "- Prepare a concise explanation for any missing requirements."
        ),
        tailoring_review_notes="Not yet reviewed by the AI tailoring reviewer.",
        tailoring_review_status="not_run",
    )
