from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from job_copilot.config import SOURCES_PATH


@dataclass(slots=True)
class SourceSpec:
    name: str
    platform: str
    identifier: str
    enabled: bool = True
    notes: str = ""


DEFAULT_SOURCE_SPECS = [
    SourceSpec(
        name="Stripe",
        platform="greenhouse",
        identifier="stripe",
        notes="Starter public Greenhouse board.",
    ),
    SourceSpec(
        name="Array",
        platform="greenhouse",
        identifier="array",
        notes="Starter public Greenhouse board.",
    ),
    SourceSpec(
        name="Ladders",
        platform="lever",
        identifier="ladders",
        notes="Starter public Lever board.",
    ),
    SourceSpec(
        name="Dun & Bradstreet",
        platform="lever",
        identifier="dnb",
        notes="Starter public Lever board.",
    ),
    SourceSpec(
        name="OpenAI",
        platform="ashby",
        identifier="openai",
        notes="Starter public Ashby board.",
    ),
    SourceSpec(
        name="Ashby",
        platform="ashby",
        identifier="Ashby",
        notes="Starter public Ashby board.",
    ),
    SourceSpec(
        name="Adzuna - Software Engineer",
        platform="adzuna",
        identifier="software engineer",
        enabled=False,
        notes="Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Data Scientist",
        platform="adzuna",
        identifier="data scientist",
        enabled=False,
        notes="Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Machine Learning Engineer",
        platform="adzuna",
        identifier="machine learning engineer",
        enabled=False,
        notes="Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Data Engineer",
        platform="adzuna",
        identifier="data engineer",
        enabled=False,
        notes="Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Senior Data Engineer",
        platform="adzuna",
        identifier="senior data engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Analytics Engineer",
        platform="adzuna",
        identifier="analytics engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - ML Engineer",
        platform="adzuna",
        identifier="ml engineer",
        enabled=False,
        notes="Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - AI Engineer",
        platform="adzuna",
        identifier="ai engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - LLM Engineer",
        platform="adzuna",
        identifier="llm engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Backend Engineer",
        platform="adzuna",
        identifier="backend engineer",
        enabled=False,
        notes="Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Platform Engineer",
        platform="adzuna",
        identifier="platform engineer",
        enabled=False,
        notes="Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Data Platform Engineer",
        platform="adzuna",
        identifier="data platform engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Snowflake dbt Engineer",
        platform="adzuna",
        identifier="snowflake dbt engineer",
        enabled=False,
        notes="Specialized profile-driven query. Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Adzuna - Data Migration Engineer",
        platform="adzuna",
        identifier="data migration engineer",
        enabled=False,
        notes="Specialized profile-driven query. Disabled by default to avoid burning free-tier quota unintentionally.",
    ),
    SourceSpec(
        name="Remotive - Software Engineer",
        platform="remotive",
        identifier="engineer",
        enabled=True,
        notes="Enabled by default because it is public and no-key.",
    ),
    SourceSpec(
        name="Remotive - Data Engineer",
        platform="remotive",
        identifier="data engineer",
        enabled=True,
        notes="Enabled by default because it is public and no-key.",
    ),
    SourceSpec(
        name="Remotive - Machine Learning",
        platform="remotive",
        identifier="machine learning",
        enabled=True,
        notes="Enabled by default because it is public and no-key.",
    ),
    SourceSpec(
        name="Remotive - Data Scientist",
        platform="remotive",
        identifier="data scientist",
        enabled=True,
        notes="Enabled by default because it is public and no-key.",
    ),
    SourceSpec(
        name="Remotive - Analytics Engineer",
        platform="remotive",
        identifier="analytics engineer",
        enabled=True,
        notes="Enabled by default because it is public and no-key.",
    ),
    SourceSpec(
        name="Remotive - Data Platform Engineer",
        platform="remotive",
        identifier="data platform engineer",
        enabled=True,
        notes="Enabled by default because it is public and no-key.",
    ),
    SourceSpec(
        name="Remotive - AI Engineer",
        platform="remotive",
        identifier="ai engineer",
        enabled=True,
        notes="Enabled by default because it is public and no-key.",
    ),
    SourceSpec(
        name="Remotive - LLM Engineer",
        platform="remotive",
        identifier="llm engineer",
        enabled=True,
        notes="Enabled by default because it is public and no-key.",
    ),
    SourceSpec(
        name="Jooble - Software Engineer",
        platform="jooble",
        identifier="software engineer",
        enabled=False,
        notes="Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - Data Engineer",
        platform="jooble",
        identifier="data engineer",
        enabled=False,
        notes="Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - Machine Learning Engineer",
        platform="jooble",
        identifier="machine learning engineer",
        enabled=False,
        notes="Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - Data Scientist",
        platform="jooble",
        identifier="data scientist",
        enabled=False,
        notes="Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - Senior Data Engineer",
        platform="jooble",
        identifier="senior data engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - Analytics Engineer",
        platform="jooble",
        identifier="analytics engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - AI Engineer",
        platform="jooble",
        identifier="ai engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - LLM Engineer",
        platform="jooble",
        identifier="llm engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - Data Platform Engineer",
        platform="jooble",
        identifier="data platform engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="Jooble - Snowflake dbt Engineer",
        platform="jooble",
        identifier="snowflake dbt engineer",
        enabled=False,
        notes="Specialized profile-driven query. Disabled by default to avoid burning key-based quota unintentionally.",
    ),
    SourceSpec(
        name="SerpApi - Software Engineer",
        platform="serpapi",
        identifier="software engineer",
        enabled=False,
        notes="Disabled by default because the free tier is small.",
    ),
    SourceSpec(
        name="SerpApi - Data Engineer",
        platform="serpapi",
        identifier="data engineer",
        enabled=False,
        notes="Disabled by default because the free tier is small.",
    ),
    SourceSpec(
        name="SerpApi - Machine Learning Engineer",
        platform="serpapi",
        identifier="machine learning engineer",
        enabled=False,
        notes="Disabled by default because the free tier is small.",
    ),
    SourceSpec(
        name="SerpApi - Data Scientist",
        platform="serpapi",
        identifier="data scientist",
        enabled=False,
        notes="Disabled by default because the free tier is small.",
    ),
    SourceSpec(
        name="SerpApi - Senior Data Engineer",
        platform="serpapi",
        identifier="senior data engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default because the free tier is small.",
    ),
    SourceSpec(
        name="SerpApi - Analytics Engineer",
        platform="serpapi",
        identifier="analytics engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default because the free tier is small.",
    ),
    SourceSpec(
        name="SerpApi - AI Engineer",
        platform="serpapi",
        identifier="ai engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default because the free tier is small.",
    ),
    SourceSpec(
        name="SerpApi - LLM Engineer",
        platform="serpapi",
        identifier="llm engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default because the free tier is small.",
    ),
    SourceSpec(
        name="SerpApi - Data Platform Engineer",
        platform="serpapi",
        identifier="data platform engineer",
        enabled=False,
        notes="High-priority profile-driven query. Disabled by default because the free tier is small.",
    ),
]


def load_source_specs() -> list[SourceSpec]:
    SOURCES_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not SOURCES_PATH.exists():
        save_source_specs(DEFAULT_SOURCE_SPECS)
        return DEFAULT_SOURCE_SPECS.copy()

    data = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    return [SourceSpec(**item) for item in data]


def save_source_specs(sources: list[SourceSpec]) -> None:
    SOURCES_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = [asdict(source) for source in sources]
    SOURCES_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def upsert_source_spec(source: SourceSpec) -> None:
    sources = load_source_specs()
    replaced = False
    for idx, existing in enumerate(sources):
        if existing.platform == source.platform and existing.identifier == source.identifier:
            sources[idx] = source
            replaced = True
            break
    if not replaced:
        sources.append(source)
    save_source_specs(sources)
