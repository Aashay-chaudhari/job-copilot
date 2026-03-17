from __future__ import annotations

import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class LLMError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# OpenAI  (uses /v1/responses endpoint, same as existing code)
# ---------------------------------------------------------------------------

def _openai_post(payload: dict, api_key: str) -> dict:
    request = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=90) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise LLMError(f"OpenAI HTTP {exc.code}: {body[:400]}") from exc


def _extract_openai_text(payload: dict) -> str:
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


def _call_openai(system_text: str, user_text: str) -> tuple[str, str]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise LLMError("OPENAI_API_KEY is not set in .env")
    model = os.getenv("OPENAI_MODEL", "gpt-5-pro").strip() or "gpt-5-pro"
    reasoning_effort = os.getenv("OPENAI_REASONING_EFFORT", "high").strip() or "high"
    payload: dict = {
        "model": model,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_text}]},
            {"role": "user", "content": [{"type": "input_text", "text": user_text}]},
        ],
    }
    if model != "gpt-5-pro":
        payload["reasoning"] = {"effort": reasoning_effort}
    response = _openai_post(payload, api_key)
    text = _extract_openai_text(response)
    if not text:
        raise LLMError("OpenAI response did not contain text output.")
    return text, f"OpenAI {model}"


# ---------------------------------------------------------------------------
# Claude / Anthropic  (uses /v1/messages endpoint)
# ---------------------------------------------------------------------------

def _claude_post(payload: dict, api_key: str) -> dict:
    request = Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=90) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise LLMError(f"Claude HTTP {exc.code}: {body[:400]}") from exc


def _call_claude(system_text: str, user_text: str) -> tuple[str, str]:
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise LLMError("ANTHROPIC_API_KEY is not set in .env")
    model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514").strip()
    payload = {
        "model": model,
        "max_tokens": 4096,
        "system": system_text,
        "messages": [
            {"role": "user", "content": user_text},
        ],
    }
    response = _claude_post(payload, api_key)
    content = response.get("content", [])
    parts: list[str] = []
    for block in content:
        if block.get("type") == "text" and block.get("text"):
            parts.append(block["text"])
    text = "\n".join(parts).strip()
    if not text:
        raise LLMError("Claude response did not contain text output.")
    return text, f"Claude {model}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def call_llm(system_text: str, user_text: str, provider: str = "openai") -> tuple[str, str]:
    """Call an LLM and return (raw_text, provider_label).

    provider: "openai" or "claude"
    """
    if provider == "claude":
        return _call_claude(system_text, user_text)
    return _call_openai(system_text, user_text)


def call_llm_json(system_text: str, user_text: str, provider: str = "openai") -> tuple[dict, str]:
    """Call an LLM expecting JSON output. Returns (parsed_dict, provider_label)."""
    text, label = call_llm(system_text, user_text, provider)
    # Strip markdown code fences if present
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n", 1)
        if len(lines) > 1:
            cleaned = lines[1]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMError(f"LLM output was not valid JSON: {cleaned[:300]}") from exc
    return parsed, label


def available_providers() -> list[str]:
    """Return which providers have API keys configured."""
    providers = []
    if os.getenv("OPENAI_API_KEY", "").strip():
        providers.append("openai")
    if os.getenv("ANTHROPIC_API_KEY", "").strip():
        providers.append("claude")
    return providers
