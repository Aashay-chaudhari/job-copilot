from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class SourceDefinition:
    name: str
    source_type: str
    compliance_notes: str
    enabled: bool = False


SUPPORTED_SOURCES = [
    SourceDefinition(
        name="Greenhouse",
        source_type="official_public_api",
        compliance_notes="Use public job board endpoints only; no auth-wall scraping.",
        enabled=True,
    ),
    SourceDefinition(
        name="Lever",
        source_type="official_public_api",
        compliance_notes="Use public postings API/XML only.",
        enabled=True,
    ),
    SourceDefinition(
        name="Ashby",
        source_type="public_job_postings_api",
        compliance_notes="Use public job posting endpoints only.",
        enabled=True,
    ),
    SourceDefinition(
        name="Workable",
        source_type="public_widget_api",
        compliance_notes="Potentially usable via public widget/API, but not yet implemented here because the public contract is less clearly documented.",
        enabled=False,
    ),
    SourceDefinition(
        name="Adzuna",
        source_type="aggregator_api",
        compliance_notes="Official key-based search API with capped free usage.",
        enabled=True,
    ),
    SourceDefinition(
        name="Jooble",
        source_type="aggregator_api",
        compliance_notes="Official key-based search API with account-specific limits.",
        enabled=True,
    ),
    SourceDefinition(
        name="SerpApi",
        source_type="search_aggregator_api",
        compliance_notes="Official API client/service; useful but free tier is small.",
        enabled=True,
    ),
    SourceDefinition(
        name="Remotive",
        source_type="public_api",
        compliance_notes="Public remote-jobs API; delayed feed with attribution requirements.",
        enabled=True,
    ),
    SourceDefinition(
        name="LinkedIn URL Paste",
        source_type="manual_assisted",
        compliance_notes="User pastes public job URLs manually. No login automation.",
        enabled=True,
    ),
    SourceDefinition(
        name="Indeed URL Paste",
        source_type="manual_assisted",
        compliance_notes="User pastes job URLs manually. No apply-flow automation.",
        enabled=True,
    ),
]
