from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable


TOKEN_RE = re.compile(r"[a-z0-9\+\-#\.]{2,}")

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "your",
    "role",
    "team",
    "work",
    "will",
    "into",
    "using",
    "used",
    "have",
    "has",
    "are",
    "our",
    "you",
    "job",
    "about",
    "their",
    "they",
    "but",
    "not",
    "per",
}


def _tokenize(text: str) -> list[str]:
    return [token for token in TOKEN_RE.findall(text.lower()) if token not in STOPWORDS]


def _boosted_counter(tokens: Iterable[str], boosted_terms: set[str]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for token in tokens:
        counts[token] += 2 if token in boosted_terms else 1
    return counts


def _cosine_similarity(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(a[token] * b[token] for token in (set(a) & set(b)))
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def build_candidate_text(profile: dict) -> str:
    parts: list[str] = []
    for key in (
        "headline",
        "skills",
        "target_roles",
        "preferred_locations",
        "preferred_work_arrangements",
        "visa_requirements",
        "avoid_roles",
        "priority_domains",
        "highlighted_projects",
    ):
        value = profile.get(key, "")
        if isinstance(value, list):
            parts.append(" ".join(str(item) for item in value))
        else:
            parts.append(str(value))
    return " ".join(parts)


def build_job_text(job: dict) -> str:
    parts = [
        str(job.get("title", "")),
        str(job.get("company", "")),
        str(job.get("location", "")),
        str(job.get("work_arrangement", "")),
        str(job.get("description", "")),
        str(job.get("required_skills", "")),
        str(job.get("preferred_skills", "")),
        str(job.get("notes", "")),
        str(job.get("sponsorship_hints", "")),
    ]
    return " ".join(parts)


def semantic_similarity(job: dict, profile: dict) -> tuple[int, list[str]]:
    boosted_terms = {
        "python",
        "sql",
        "snowflake",
        "dbt",
        "spark",
        "databricks",
        "llm",
        "retrieval",
        "machine",
        "learning",
        "data",
        "engineer",
        "platform",
        "migration",
        "governance",
        "metadata",
    }

    candidate_tokens = _tokenize(build_candidate_text(profile))
    job_tokens = _tokenize(build_job_text(job))
    similarity = _cosine_similarity(
        _boosted_counter(candidate_tokens, boosted_terms),
        _boosted_counter(job_tokens, boosted_terms),
    )
    normalized = max(0, min(int(round(similarity * 100)), 100))

    matched = []
    job_vocab = set(job_tokens)
    for term in (
        "snowflake",
        "dbt",
        "spark",
        "databricks",
        "llm",
        "retrieval",
        "machine",
        "learning",
        "migration",
        "metadata",
        "governance",
        "fivetran",
    ):
        if term in job_vocab:
            matched.append(term)
    return normalized, matched[:5]
