"""Ad-hoc resume generation page.

Paste a job URL or raw JD text → parse → AI tailoring → LaTeX resume → PDF.
Standalone flow that doesn't require the full ingestion pipeline.
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from job_copilot.config import EXPERIENCE_PROJECTS_PATH, PROFILE_CONTEXT_PATH
from job_copilot.services.latex_resume import generate_latex_resume
from job_copilot.services.llm import LLMError, available_providers, call_llm_json
from job_copilot.services.profile import load_profile
from job_copilot.services.resume_artifacts import (
    ResumeArtifactError,
    _clean_text,
    _parse_contact_links,
    generate_resume_artifacts,
)
from job_copilot.services.web_jobs import parse_public_job_page
from job_copilot.services.live_sources import SourceFetchError


def _read_optional_text(path: Path) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return ""


def _build_tailoring_input(job_data: dict, profile: dict) -> str:
    """Build the user prompt for resume tailoring."""
    profile_context = _read_optional_text(PROFILE_CONTEXT_PATH)
    experience_projects = _read_optional_text(EXPERIENCE_PROJECTS_PATH)
    job_snapshot = {
        "title": job_data.get("title", ""),
        "company": job_data.get("company", ""),
        "location": job_data.get("location", ""),
        "work_arrangement": job_data.get("work_arrangement", ""),
        "required_skills": job_data.get("required_skills", ""),
        "preferred_skills": job_data.get("preferred_skills", ""),
        "description": job_data.get("description", ""),
    }
    return (
        "Candidate structured profile:\n"
        f"{json.dumps(profile, indent=2)}\n\n"
        "Candidate profile context markdown:\n"
        f"{profile_context or 'Not provided.'}\n\n"
        "Candidate experience/projects markdown:\n"
        f"{experience_projects or 'Not provided.'}\n\n"
        "Job snapshot:\n"
        f"{json.dumps(job_snapshot, indent=2)}"
    )


GENERATOR_SYSTEM = (
    "You are drafting tailored resume content for a manual job application workflow.\n"
    "Use only the provided candidate context and job text.\n"
    "Do not fabricate experience, metrics, tools, dates, ownership, or sponsorship certainty.\n"
    "Prefer omission over speculation.\n"
    "Return valid JSON with exactly these keys: tailored_summary, selected_experience_evidence, tailored_bullets, tailored_resume_notes.\n"
    "selected_experience_evidence should identify the most relevant candidate experiences/projects and why they fit.\n"
    "tailored_bullets must be concise bullet points suitable for a resume and must remain faithful to the source context.\n"
    "Do not produce duplicate or near-duplicate bullets."
)

REVIEWER_SYSTEM = (
    "You are reviewing AI-generated resume tailoring for factual grounding.\n"
    "Use only the provided candidate context, job text, and draft content.\n"
    "Reject or rewrite anything that is unsupported, too speculative, or too strong for the evidence.\n"
    "Return valid JSON with exactly these keys: approved_summary, approved_bullets, approved_resume_notes, review_status, review_notes.\n"
    "review_status must be one of: approved, revised, blocked.\n"
    "If evidence is weak, revise conservatively rather than embellishing.\n"
    "Remove duplicate or near-duplicate bullets. A final resume must not repeat the same point twice."
)


def _run_tailoring(job_data: dict, profile: dict, provider: str) -> dict[str, str]:
    """Run the two-pass AI resume tailoring (generator + reviewer)."""
    user_input = _build_tailoring_input(job_data, profile)

    # Phase 1: Draft
    draft, model_label = call_llm_json(GENERATOR_SYSTEM, user_input, provider)

    # Phase 2: Review
    reviewer_input = (
        user_input + "\n\n"
        "Draft resume tailoring output:\n"
        f"{json.dumps(draft, indent=2)}"
    )
    review, _ = call_llm_json(REVIEWER_SYSTEM, reviewer_input, provider)

    def _stringify(value) -> str:
        if isinstance(value, list):
            return "\n".join(f"- {_clean_text(str(item))}" for item in value if str(item).strip())
        if isinstance(value, dict):
            return "\n".join(f"- {_clean_text(str(k))}: {_clean_text(str(v))}" for k, v in value.items())
        return _clean_text(str(value))

    return {
        "tailored_summary": _stringify(review.get("approved_summary") or draft.get("tailored_summary", "")),
        "selected_experience_evidence": _stringify(draft.get("selected_experience_evidence", "")),
        "tailored_bullets": _stringify(review.get("approved_bullets") or draft.get("tailored_bullets", "")),
        "tailored_resume_notes": _stringify(review.get("approved_resume_notes") or draft.get("tailored_resume_notes", "")),
        "tailoring_review_status": str(review.get("review_status", "")).strip(),
        "tailoring_review_notes": _stringify(review.get("review_notes", "")),
        "ai_provider": model_label,
    }


def adhoc_resume_page() -> None:

    st.title("Ad-Hoc Resume Generator")
    st.caption(
        "Paste a job URL or raw job description, run AI tailoring, and generate a one-page ATS-friendly resume. "
        "No need to ingest the job into the database."
    )

    # ---- Sidebar: LLM provider selection ----
    providers = available_providers()
    st.sidebar.header("Settings")

    if not providers:
        st.sidebar.error("No API keys configured. Add OPENAI_API_KEY or ANTHROPIC_API_KEY to .env")
        provider_choice = "openai"
    else:
        provider_labels = {"openai": "OpenAI", "claude": "Claude (Anthropic)"}
        provider_choice = st.sidebar.radio(
            "LLM Provider",
            options=providers,
            format_func=lambda p: provider_labels.get(p, p),
            help="Choose which AI model to use for resume tailoring.",
        )

    st.sidebar.markdown("---")
    st.sidebar.caption("Profile files used:")
    st.sidebar.caption("- data/profile.json")
    st.sidebar.caption("- data/profile_context.md")
    st.sidebar.caption("- data/experience_projects.md")
    st.sidebar.caption("- data/contact_links.md")

    # ---- Initialize session state ----
    if "adhoc_job" not in st.session_state:
        st.session_state.adhoc_job = {}
    if "adhoc_tailoring" not in st.session_state:
        st.session_state.adhoc_tailoring = {}
    if "adhoc_artifacts" not in st.session_state:
        st.session_state.adhoc_artifacts = {}

    # ---- Step 1: Job input ----
    st.markdown("### Step 1: Job Description")

    input_method = st.radio(
        "How do you want to provide the job?",
        ["Paste a URL", "Paste raw text"],
        horizontal=True,
    )

    if input_method == "Paste a URL":
        url = st.text_input(
            "Job posting URL",
            placeholder="https://boards.greenhouse.io/company/jobs/12345",
            help="Greenhouse, Lever, Ashby, LinkedIn, Indeed, or any public job page.",
        )
        if st.button("Parse URL", use_container_width=True) and url:
            with st.spinner("Parsing job page..."):
                try:
                    parsed = parse_public_job_page(url.strip())
                    st.session_state.adhoc_job = {
                        "title": parsed.title,
                        "company": parsed.company,
                        "location": parsed.location,
                        "work_arrangement": parsed.work_arrangement,
                        "description": parsed.description,
                        "application_url": parsed.application_url,
                        "required_skills": parsed.required_skills,
                        "preferred_skills": parsed.preferred_skills,
                        "id": "adhoc",
                    }
                    st.session_state.adhoc_tailoring = {}
                    st.session_state.adhoc_artifacts = {}
                    st.success(f"Parsed: {parsed.title} at {parsed.company}")
                except (SourceFetchError, Exception) as exc:
                    st.error(f"Could not parse URL: {exc}")

    else:
        col_title, col_company = st.columns(2)
        title = col_title.text_input("Job title", value=st.session_state.adhoc_job.get("title", ""))
        company = col_company.text_input("Company", value=st.session_state.adhoc_job.get("company", ""))
        description = st.text_area(
            "Job description",
            value=st.session_state.adhoc_job.get("description", ""),
            height=300,
            placeholder="Paste the full job description here...",
        )
        if st.button("Use this JD", use_container_width=True) and description.strip():
            st.session_state.adhoc_job = {
                "title": title.strip() or "Unknown Role",
                "company": company.strip() or "Unknown Company",
                "location": "",
                "work_arrangement": "",
                "description": description.strip(),
                "application_url": "",
                "required_skills": "",
                "preferred_skills": "",
                "id": "adhoc",
            }
            st.session_state.adhoc_tailoring = {}
            st.session_state.adhoc_artifacts = {}
            st.success("Job description loaded.")

    # ---- Show / edit parsed job ----
    job = st.session_state.adhoc_job
    if job:
        with st.expander("Parsed job details (editable)", expanded=False):
            job["title"] = st.text_input("Title", value=job.get("title", ""), key="edit_title")
            job["company"] = st.text_input("Company", value=job.get("company", ""), key="edit_company")
            job["location"] = st.text_input("Location", value=job.get("location", ""), key="edit_location")
            updated_desc = st.text_area(
                "Description",
                value=job.get("description", ""),
                height=250,
                key="edit_description",
            )
            if st.button("Update description", key="update_desc"):
                job["description"] = updated_desc.strip()
                st.session_state.adhoc_tailoring = {}
                st.session_state.adhoc_artifacts = {}
                st.success("Description updated. Re-run tailoring to regenerate.")

        st.markdown("---")

        # ---- Step 2: AI Tailoring ----
        st.markdown("### Step 2: AI Resume Tailoring")
        st.caption(f"Using: **{provider_choice}** (change in sidebar)")

        if st.button("Run AI Resume Tailoring", use_container_width=True, type="primary"):
            if not job.get("description", "").strip():
                st.error("No job description to tailor against. Provide one first.")
            else:
                profile = load_profile()
                with st.spinner(f"Running two-pass AI tailoring via {provider_choice}..."):
                    try:
                        result = _run_tailoring(job, profile, provider_choice)
                        st.session_state.adhoc_tailoring = result
                        st.session_state.adhoc_artifacts = {}
                        st.success(f"Tailoring complete (provider: {result.get('ai_provider', provider_choice)})")
                    except LLMError as exc:
                        st.error(f"AI error: {exc}")

        tailoring = st.session_state.adhoc_tailoring
        if tailoring:
            with st.expander("Tailoring output", expanded=True):
                st.text_area("Tailored summary", value=tailoring.get("tailored_summary", ""), height=100, key="t_summary")
                st.text_area("Selected evidence", value=tailoring.get("selected_experience_evidence", ""), height=120, key="t_evidence")
                st.text_area("Tailored bullets", value=tailoring.get("tailored_bullets", ""), height=120, key="t_bullets")
                st.text_area("Resume notes", value=tailoring.get("tailored_resume_notes", ""), height=80, key="t_notes")
                if tailoring.get("tailoring_review_notes"):
                    st.caption(f"Review: {tailoring['tailoring_review_status']} — {tailoring['tailoring_review_notes'][:200]}")

            st.markdown("---")

            # ---- Step 3: Generate Resume ----
            st.markdown("### Step 3: Generate Resume")

            resume_format = st.radio(
                "Resume format",
                ["LaTeX (ATS-friendly)", "HTML (browser-based)"],
                horizontal=True,
                help="LaTeX produces cleaner ATS-friendly PDFs. Requires pdflatex installed. Falls back to browser PDF if not available.",
            )

            if st.button("Generate Resume PDF", use_container_width=True, type="primary"):
                profile = load_profile()
                # Merge tailoring into job data for artifact generation
                job_for_artifact = {**job, **tailoring}

                with st.spinner("Generating resume..."):
                    try:
                        if resume_format.startswith("LaTeX"):
                            result = generate_latex_resume(job_for_artifact, profile, artifact_tag="adhoc")
                            st.session_state.adhoc_artifacts = result
                            if result.get("resume_pdf_path"):
                                method = result.get("resume_method", "")
                                method_label = "LaTeX" if method == "latex" else "browser fallback" if method == "browser" else "unknown"
                                st.success(f"Resume PDF generated via {method_label}")
                            else:
                                st.warning(
                                    "PDF generation failed. LaTeX engine not found and no headless browser available.\n\n"
                                    "**To fix:** Install [MiKTeX](https://miktex.org/download) or [TeX Live](https://tug.org/texlive/), "
                                    "then restart the app. The .tex file is still available for manual compilation."
                                )
                        else:
                            result = generate_resume_artifacts(job_for_artifact, profile)
                            st.session_state.adhoc_artifacts = result
                            if result.get("resume_pdf_path"):
                                st.success("Resume artifacts generated (MD + HTML + PDF)")
                            else:
                                st.warning("MD and HTML generated. PDF requires a local browser (Edge/Chrome).")
                    except ResumeArtifactError as exc:
                        st.error(f"Artifact error: {exc}")

            artifacts = st.session_state.adhoc_artifacts
            if artifacts:
                st.markdown("#### Generated files")

                # Show file paths and download buttons
                for label, key in [
                    ("LaTeX source (.tex)", "resume_tex_path"),
                    ("Markdown", "resume_markdown_path"),
                    ("HTML", "resume_html_path"),
                    ("PDF", "resume_pdf_path"),
                ]:
                    path_str = artifacts.get(key, "")
                    if path_str and Path(path_str).exists():
                        file_path = Path(path_str)
                        col_path, col_download = st.columns([3, 1])
                        col_path.text(f"{label}: {file_path.name}")
                        with open(file_path, "rb") as f:
                            col_download.download_button(
                                f"Download {label}",
                                data=f.read(),
                                file_name=file_path.name,
                                use_container_width=True,
                                key=f"dl_{key}",
                            )

                # Show PDF preview if available
                pdf_path = artifacts.get("resume_pdf_path", "")
                if pdf_path and Path(pdf_path).exists():
                    st.markdown("#### PDF Preview")
                    with open(pdf_path, "rb") as f:
                        pdf_bytes = f.read()
                    # Streamlit doesn't have native PDF preview, but we can offer download prominently
                    st.download_button(
                        "Download Resume PDF",
                        data=pdf_bytes,
                        file_name=f"resume_{_clean_text(job.get('company', 'company'))}_{_clean_text(job.get('title', 'role'))}.pdf".replace(" ", "_").lower(),
                        mime="application/pdf",
                        use_container_width=True,
                        type="primary",
                        key="dl_main_pdf",
                    )
