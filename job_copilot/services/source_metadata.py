from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SourceMetadata:
    platform: str
    display_name: str
    free_tier: str
    auth: str
    use_case: str
    h1b_relevance: str
    priority: int
    sync_limit_note: str = ""


SOURCE_METADATA = {
    "greenhouse": SourceMetadata(
        platform="greenhouse",
        display_name="Greenhouse",
        free_tier="Public job board API. No key required.",
        auth="None",
        use_case="Best free ATS coverage if you know board tokens.",
        h1b_relevance="High for private-sector tech employers.",
        priority=1,
        sync_limit_note="No app-side cap beyond the feed's natural result size.",
    ),
    "lever": SourceMetadata(
        platform="lever",
        display_name="Lever",
        free_tier="Public postings API. No key required.",
        auth="None",
        use_case="Best free ATS coverage if you know site identifiers.",
        h1b_relevance="High for private-sector tech employers.",
        priority=1,
        sync_limit_note="No app-side cap beyond the feed's natural result size.",
    ),
    "ashby": SourceMetadata(
        platform="ashby",
        display_name="Ashby",
        free_tier="Public job board API. No key required.",
        auth="None",
        use_case="Public ATS source for companies using Ashby.",
        h1b_relevance="High for startup and growth-stage employers.",
        priority=1,
        sync_limit_note="No app-side cap beyond the feed's natural result size.",
    ),
    "google_discovery": SourceMetadata(
        platform="google_discovery",
        display_name="Google Custom Search",
        free_tier="100 queries/day free, then paid per 1,000 queries.",
        auth="GOOGLE_CSE_API_KEY + GOOGLE_CSE_CX",
        use_case="URL discovery for public job pages.",
        h1b_relevance="High for broad employer discovery.",
        priority=2,
        sync_limit_note="Current app cap: 10 results per query to stay inside the free tier.",
    ),
    "adzuna": SourceMetadata(
        platform="adzuna",
        display_name="Adzuna",
        free_tier="Default limits: 25/minute, 250/day, 1,000/week, 2,500/month.",
        auth="ADZUNA_APP_ID + ADZUNA_APP_KEY",
        use_case="Broad job aggregator coverage for the U.S. market.",
        h1b_relevance="High, but needs later sponsor-likelihood filtering.",
        priority=2,
        sync_limit_note="Current app cap: 5 pages x 50 results = up to 250 jobs/query to match the daily free limit.",
    ),
    "serpapi": SourceMetadata(
        platform="serpapi",
        display_name="SerpApi",
        free_tier="250 searches/month on free plan.",
        auth="SERPAPI_API_KEY",
        use_case="Fastest paid-ish expansion path for search-driven job discovery.",
        h1b_relevance="High, but expensive to scale without filtering.",
        priority=3,
        sync_limit_note="Current app cap: 1 search/query because the free monthly budget is small.",
    ),
    "jooble": SourceMetadata(
        platform="jooble",
        display_name="Jooble",
        free_tier="Key required; account-specific limits, so treat as capped until observed.",
        auth="JOOBLE_API_KEY",
        use_case="Broad job aggregation with keyword/location search.",
        h1b_relevance="High, but needs dedupe and sponsorship filtering.",
        priority=3,
        sync_limit_note="Current app cap: 3 pages x 50 results = up to 150 jobs/query until we observe your account quota safely.",
    ),
    "remotive": SourceMetadata(
        platform="remotive",
        display_name="Remotive",
        free_tier="Public API, no key, delayed 24h; fetch only a few times/day.",
        auth="None",
        use_case="Remote-only supplement.",
        h1b_relevance="Medium; remote is useful but not sponsorship-aware.",
        priority=4,
        sync_limit_note="Current app cap: 1 feed request/query; public feed is uncapped in-app but kept simple.",
    ),
    "public_web": SourceMetadata(
        platform="public_web",
        display_name="Public Job Page Parser",
        free_tier="No key required.",
        auth="None",
        use_case="Parse employer/ATS public pages directly.",
        h1b_relevance="High when combined with sponsorship scoring later.",
        priority=2,
        sync_limit_note="Manual one-page parse only.",
    ),
}
