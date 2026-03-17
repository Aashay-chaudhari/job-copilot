from __future__ import annotations

import difflib
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from job_copilot.config import EXPERIENCE_PROJECTS_PATH, PROFILE_CONTEXT_PATH


class ResumeTailoringError(RuntimeError):
    pass


def _clean_text(value: str) -> str:
    replacements = {
        "â€”": "-",
        "â€“": "-",
        "â€™": "'",
        "â€œ": '"',
        "â€": '"',
    }
    cleaned = value
    for bad, good in replacements.items():
        cleaned = cleaned.replace(bad, good)
    return cleaned.strip()


def _stringify_structured(value) -> str:
    if isinstance(value, list):
        lines: list[str] = []
        for item in value:
            if isinstance(item, dict):
                left = _clean_text(str(item.get("experience_or_project", "")).strip())
                right = _clean_text(str(item.get("why_it_fits", "")).strip())
                if left and right:
                    lines.append(f"- {left}: {right}")
                elif left:
                    lines.append(f"- {left}")
                elif right:
                    lines.append(f"- {right}")
            else:
                text = _clean_text(str(item))
                if text:
                    lines.append(f"- {text}")
        return "\n".join(lines)
    if isinstance(value, dict):
        lines = []
        for key, item in value.items():
            key_text = _clean_text(str(key))
            item_text = _clean_text(str(item))
            if key_text and item_text:
                lines.append(f"- {key_text}: {item_text}")
        return "\n".join(lines)
    return _clean_text(str(value))


def _canonical_text(value: str) -> str:
    cleaned = _clean_text(value).lower().replace("/", " ")
    cleaned = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in cleaned)
    return " ".join(cleaned.split())


def _dedupe_bullet_lines(value: str) -> str:
    seen: list[str] = []
    output: list[str] = []
    for raw_line in _stringify_structured(value).splitlines():
        line = raw_line.strip()
        if not line:
            continue
        bullet_text = line[1:].strip() if line.startswith("-") else line
        canonical = _canonical_text(bullet_text)
        is_dup = False
        for prior in seen:
            if canonical == prior:
                is_dup = True
                break
            if canonical in prior or prior in canonical:
                is_dup = True
                break
            if difflib.SequenceMatcher(None, canonical, prior).ratio() >= 0.88:
                is_dup = True
                break
        if is_dup:
            continue
        seen.append(canonical)
        output.append(f"- {bullet_text}")
    return "\n".join(output)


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
        with urlopen(request, timeout=90) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ResumeTailoringError(f"HTTP {exc.code}: {body[:400]}") from exc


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


def _build_job_snapshot(job: dict) -> dict:
    return {
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "location": job.get("location", ""),
        "work_arrangement": job.get("work_arrangement", ""),
        "salary_text": job.get("salary_text", ""),
        "posting_date": job.get("posting_date", ""),
        "required_skills": job.get("required_skills", ""),
        "preferred_skills": job.get("preferred_skills", ""),
        "description": job.get("description", ""),
        "heuristic_fit_summary": job.get("fit_summary", ""),
        "heuristic_risks_summary": job.get("risks_summary", ""),
        "ai_fit_summary": job.get("ai_fit_summary", ""),
        "ai_matching_evidence": job.get("ai_matching_evidence", ""),
        "ai_red_flags": job.get("ai_red_flags", ""),
        "ai_missing_requirements": job.get("ai_missing_requirements", ""),
    }


def _responses_payload(model: str, system_text: str, user_text: str) -> dict:
    payload = {
        "model": model,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_text}]},
            {"role": "user", "content": [{"type": "input_text", "text": user_text}]},
        ],
    }
    reasoning_effort = os.getenv("OPENAI_REASONING_EFFORT", "high").strip() or "high"
    if model != "gpt-5-pro":
        payload["reasoning"] = {"effort": reasoning_effort}
    return payload


def _call_openai(system_text: str, user_text: str) -> tuple[dict, str]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ResumeTailoringError("OPENAI_API_KEY is not set. Add it to .env before running AI resume tailoring.")
    model = os.getenv("OPENAI_MODEL", "gpt-5-pro").strip() or "gpt-5-pro"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = _responses_payload(model, system_text, user_text)
    response = _json_post("https://api.openai.com/v1/responses", payload, headers)
    text = _extract_output_text(response)
    if not text:
        raise ResumeTailoringError("OpenAI response did not contain text output.")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ResumeTailoringError(f"OpenAI output was not valid JSON: {text[:300]}") from exc
    return parsed, model


def run_ai_resume_tailoring(job: dict, profile: dict) -> dict[str, str]:
    profile_context = _read_optional_text(PROFILE_CONTEXT_PATH)
    experience_projects = _read_optional_text(EXPERIENCE_PROJECTS_PATH)
    job_snapshot = _build_job_snapshot(job)

    generator_system = (
        "You are drafting tailored resume content for a manual job application workflow.\n"
        "Use only the provided candidate context and job text.\n"
        "Do not fabricate experience, metrics, tools, dates, ownership, or sponsorship certainty.\n"
        "Prefer omission over speculation.\n"
        "Return valid JSON with exactly these keys: tailored_summary, selected_experience_evidence, tailored_bullets, tailored_resume_notes.\n"
        "selected_experience_evidence should identify the most relevant candidate experiences/projects and why they fit.\n"
        "tailored_bullets must be concise bullet points suitable for a resume and must remain faithful to the source context.\n"
        "Do not produce duplicate or near-duplicate bullets."
    )
    generator_user = (
        "Candidate structured profile:\n"
        f"{json.dumps(profile, indent=2)}\n\n"
        "Candidate profile context markdown:\n"
        f"{profile_context or 'Not provided.'}\n\n"
        "Candidate experience/projects markdown:\n"
        f"{experience_projects or 'Not provided.'}\n\n"
        "Job snapshot:\n"
        f"{json.dumps(job_snapshot, indent=2)}"
    )
    draft, model = _call_openai(generator_system, generator_user)

    reviewer_system = (
        "You are reviewing AI-generated resume tailoring for factual grounding.\n"
        "Use only the provided candidate context, job text, and draft content.\n"
        "Reject or rewrite anything that is unsupported, too speculative, or too strong for the evidence.\n"
        "Return valid JSON with exactly these keys: approved_summary, approved_bullets, approved_resume_notes, review_status, review_notes.\n"
        "review_status must be one of: approved, revised, blocked.\n"
        "If evidence is weak, revise conservatively rather than embellishing.\n"
        "Remove duplicate or near-duplicate bullets. A final resume must not repeat the same point twice."
    )
    reviewer_user = (
        "Candidate structured profile:\n"
        f"{json.dumps(profile, indent=2)}\n\n"
        "Candidate profile context markdown:\n"
        f"{profile_context or 'Not provided.'}\n\n"
        "Candidate experience/projects markdown:\n"
        f"{experience_projects or 'Not provided.'}\n\n"
        "Job snapshot:\n"
        f"{json.dumps(job_snapshot, indent=2)}\n\n"
        "Draft resume tailoring output:\n"
        f"{json.dumps(draft, indent=2)}"
    )
    review, _ = _call_openai(reviewer_system, reviewer_user)

    return {
        "tailored_summary": _stringify_structured(review.get("approved_summary", "") or draft.get("tailored_summary", "")),
        "selected_experience_evidence": _stringify_structured(draft.get("selected_experience_evidence", "")),
        "tailored_bullets": _dedupe_bullet_lines(review.get("approved_bullets", "") or draft.get("tailored_bullets", "")),
        "tailored_resume_notes": _stringify_structured(review.get("approved_resume_notes", "") or draft.get("tailored_resume_notes", "")),
        "tailoring_review_status": _clean_text(str(review.get("review_status", "")).strip()),
        "tailoring_review_notes": _stringify_structured(review.get("review_notes", "")),
        "ai_provider": f"OpenAI {model}",
    }
