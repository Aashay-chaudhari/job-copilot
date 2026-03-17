from __future__ import annotations

import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from job_copilot.config import EXPERIENCE_PROJECTS_PATH, PROFILE_CONTEXT_PATH


class AIAnalysisError(RuntimeError):
    pass


def _read_optional_text(path) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return ""


def _json_post(url: str, payload: dict, headers: dict[str, str]) -> dict:
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise AIAnalysisError(f"HTTP {exc.code}: {body[:400]}") from exc


def _extract_output_text(payload: dict) -> str:
    output = payload.get("output", [])
    parts: list[str] = []
    for item in output:
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"} and content.get("text"):
                parts.append(content["text"])
    if parts:
        return "\n".join(parts).strip()
    if payload.get("output_text"):
        return str(payload["output_text"]).strip()
    return ""


def _build_input(job: dict, profile: dict) -> str:
    profile_context = _read_optional_text(PROFILE_CONTEXT_PATH)
    experience_projects = _read_optional_text(EXPERIENCE_PROJECTS_PATH)
    job_snapshot = {
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "location": job.get("location", ""),
        "work_arrangement": job.get("work_arrangement", ""),
        "salary_text": job.get("salary_text", ""),
        "posting_date": job.get("posting_date", ""),
        "required_skills": job.get("required_skills", ""),
        "preferred_skills": job.get("preferred_skills", ""),
        "sponsorship_hints": job.get("sponsorship_hints", ""),
        "description": job.get("description", ""),
        "heuristic_fit_score": job.get("fit_score", 0),
        "heuristic_fit_summary": job.get("fit_summary", ""),
        "heuristic_risks_summary": job.get("risks_summary", ""),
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


def run_ai_fit_analysis(job: dict, profile: dict) -> dict[str, str]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise AIAnalysisError("OPENAI_API_KEY is not set. Add it to .env before running AI fit analysis.")

    model = os.getenv("OPENAI_MODEL", "gpt-5-pro").strip() or "gpt-5-pro"
    reasoning_effort = os.getenv("OPENAI_REASONING_EFFORT", "high").strip() or "high"
    instructions = (
        "You are analyzing candidate-job fit for a manual job application workflow.\n"
        "Stay grounded only in the provided candidate context and job text.\n"
        "Do not fabricate experience, metrics, tools, or sponsorship certainty.\n"
        "If a requirement is unclear or unsupported, say so explicitly instead of inferring.\n"
        "Prefer omission over speculation.\n"
        "Return valid JSON with exactly these keys: fit_summary, matching_evidence, red_flags, missing_requirements.\n"
        "Each value must be a concise plain-text paragraph or short bullet block.\n"
        "Focus on quality, credibility, and usefulness for a human applicant."
    )
    payload = {
        "model": model,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": instructions}]},
            {"role": "user", "content": [{"type": "input_text", "text": _build_input(job, profile)}]},
        ],
    }
    if model != "gpt-5-pro":
        payload["reasoning"] = {"effort": reasoning_effort}
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    response = _json_post("https://api.openai.com/v1/responses", payload, headers)
    text = _extract_output_text(response)
    if not text:
        raise AIAnalysisError("OpenAI response did not contain text output.")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AIAnalysisError(f"OpenAI output was not valid JSON: {text[:300]}") from exc

    return {
        "ai_fit_summary": str(parsed.get("fit_summary", "")).strip(),
        "ai_matching_evidence": str(parsed.get("matching_evidence", "")).strip(),
        "ai_red_flags": str(parsed.get("red_flags", "")).strip(),
        "ai_missing_requirements": str(parsed.get("missing_requirements", "")).strip(),
        "ai_provider": f"OpenAI {model}",
    }
