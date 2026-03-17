from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st

from job_copilot.models import VALID_STATUSES
from job_copilot.services.connectors import SUPPORTED_SOURCES
from job_copilot.services.discovery_catalog import add_discovery_query, load_discovery_queries
from job_copilot.services.ingestion import import_csv_jobs, parse_manual_job_url
from job_copilot.services.ai_analysis import AIAnalysisError, run_ai_fit_analysis
from job_copilot.services.ai_resume_tailoring import ResumeTailoringError, run_ai_resume_tailoring
from job_copilot.services.resume_artifacts import ResumeArtifactError, generate_resume_artifacts
from job_copilot.services.live_sources import SourceFetchError, sync_source
from job_copilot.services.prep import generate_prep
from job_copilot.services.profile import load_profile
from job_copilot.services.scoring import compute_fit_score
from job_copilot.services.source_catalog import SourceSpec, load_source_specs, upsert_source_spec
from job_copilot.services.source_metadata import SOURCE_METADATA
from job_copilot.services.web_jobs import discover_and_parse_jobs, parse_public_job_page
from job_copilot.storage import (
    clear_all_jobs,
    get_job,
    list_jobs,
    update_ai_artifacts,
    update_job_analysis,
    update_job_ingestion_fields,
    update_job_status,
    update_resume_artifacts,
    update_resume_tailoring,
    upsert_job,
    upsert_prep_artifacts,
)


def _format_source_label(row: dict) -> str:
    return f"{row['source_platform']} via {row['ingestion_method']}"


def _source_summary_rows(jobs: list) -> list[tuple[str, int]]:
    source_counts: dict[str, int] = {}
    for row in jobs:
        source_key = _format_source_label(row)
        source_counts[source_key] = source_counts.get(source_key, 0) + 1
    return sorted(source_counts.items(), key=lambda item: (-item[1], item[0]))


def _score_band(score: int | None) -> str:
    value = int(score or 0)
    if value >= 90:
        return "Strong"
    if value >= 75:
        return "Promising"
    if value >= 60:
        return "Mixed"
    return "Weak"


def _parse_seen_at(row: dict) -> datetime | None:
    raw = str(row.get("last_seen_at", "")).strip()
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def _to_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _parse_posted_at(row: dict) -> datetime | None:
    raw = str(row.get("posting_date", "")).strip()
    if not raw:
        return None
    normalized = raw.replace("Z", "+00:00")
    try:
        return _to_utc_naive(datetime.fromisoformat(normalized))
    except ValueError:
        pass
    for fmt in (
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%a, %d %b %Y %H:%M:%S %z",
    ):
        try:
            return _to_utc_naive(datetime.strptime(raw, fmt))
        except ValueError:
            continue
    return None


def _filter_jobs_by_freshness(jobs: list, freshness: str) -> list:
    if freshness == "All time":
        return jobs
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    thresholds = {
        "Last 24 hours": now - timedelta(days=1),
        "Last 3 days": now - timedelta(days=3),
        "Last 7 days": now - timedelta(days=7),
        "Last 14 days": now - timedelta(days=14),
        "Last 30 days": now - timedelta(days=30),
    }
    threshold = thresholds.get(freshness)
    if not threshold:
        return jobs
    filtered = []
    for row in jobs:
        seen_at = _parse_seen_at(dict(row))
        if seen_at and seen_at >= threshold:
            filtered.append(row)
    return filtered


def _filter_jobs_by_posted_date(jobs: list, posted_filter: str) -> list:
    if posted_filter == "Any posted date":
        return jobs
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    thresholds = {
        "Posted in last 24 hours": now - timedelta(days=1),
        "Posted in last 3 days": now - timedelta(days=3),
        "Posted in last 7 days": now - timedelta(days=7),
        "Posted in last 14 days": now - timedelta(days=14),
        "Posted in last 30 days": now - timedelta(days=30),
    }
    threshold = thresholds.get(posted_filter)
    if not threshold:
        return jobs
    filtered = []
    for row in jobs:
        posted_at = _parse_posted_at(dict(row))
        if posted_at and posted_at >= threshold:
            filtered.append(row)
    return filtered


def _sort_jobs(jobs: list, sort_mode: str) -> list:
    if sort_mode == "Posted date + score":
        return sorted(
            jobs,
            key=lambda row: (
                _parse_posted_at(dict(row)) or datetime.min,
                int(row["fit_score"] or 0),
            ),
            reverse=True,
        )
    if sort_mode == "Latest first":
        return sorted(jobs, key=lambda row: (_parse_seen_at(dict(row)) or datetime.min), reverse=True)
    if sort_mode == "Freshness + score":
        return sorted(
            jobs,
            key=lambda row: (
                _parse_seen_at(dict(row)) or datetime.min,
                int(row["fit_score"] or 0),
            ),
            reverse=True,
        )
    return sorted(
        jobs,
        key=lambda row: (
            int(row["fit_score"] or 0),
            _parse_seen_at(dict(row)) or datetime.min,
        ),
        reverse=True,
    )


def _should_enrich_partner_job(job: dict) -> bool:
    if str(job.get("source_platform", "")) not in {"adzuna", "jooble"}:
        return False
    if "[manual_description_override]" in str(job.get("notes", "") or ""):
        return False
    if "[public_page_enriched]" in str(job.get("notes", "") or ""):
        return False
    if not str(job.get("application_url", "")).strip():
        return False
    description = str(job.get("description", "") or "")
    posting_date = str(job.get("posting_date", "") or "")
    return len(description) < 1800 or not posting_date


def _try_enrich_partner_job(job_id: int, job: dict) -> dict:
    if not _should_enrich_partner_job(job):
        return job
    try:
        enriched = parse_public_job_page(
            str(job.get("application_url", "")).strip(),
            source_hint=str(job.get("source_platform", "")),
            discovered_from_url=str(job.get("application_url", "")).strip(),
        )
    except Exception:
        return job

    current_description = str(job.get("description", "") or "")
    current_notes = str(job.get("notes", "") or "").strip()
    update_job_ingestion_fields(
        job_id,
        description=enriched.description if len(enriched.description) > len(current_description) else current_description,
        posting_date=enriched.posting_date or str(job.get("posting_date", "") or ""),
        application_url=enriched.application_url or str(job.get("application_url", "") or ""),
        location=enriched.location or str(job.get("location", "") or ""),
        work_arrangement=enriched.work_arrangement or str(job.get("work_arrangement", "") or ""),
        notes=f"{current_notes} [public_page_enriched]".strip(),
        source_confidence=max(float(job.get("source_confidence", 0.0) or 0.0), enriched.source_confidence),
    )
    refreshed = get_job(job_id)
    return dict(refreshed) if refreshed else job


def _split_summary(value: str) -> list[str]:
    parts = [part.strip() for part in str(value or "").split("|")]
    return [part for part in parts if part]


def _render_summary_list(title: str, summary: str, empty_message: str) -> None:
    st.write(title)
    parts = _split_summary(summary)
    if parts:
        for part in parts:
            st.write(f"- {part}")
    else:
        st.caption(empty_message)


def _render_profile_summary(profile: dict) -> None:
    role_priority = profile.get("role_priority", [])
    visa_requirements = profile.get("visa_requirements", [])
    st.markdown("### Target profile")
    st.caption("This is the current candidate context the ranking layer uses.")
    st.write(f"Priority roles: {', '.join(role_priority[:4]) or 'Not set'}")
    st.write(f"Visa constraint: {', '.join(visa_requirements) or 'Not set'}")
    st.write(
        "Ranking emphasis: stack overlap, title alignment, sponsorship friendliness, and penalties for low-value role drift."
    )


def _render_selected_source_context(selected: dict) -> None:
    metadata = SOURCE_METADATA.get(str(selected["source_platform"]))
    st.markdown("### Selected source")
    st.caption("Where this job came from and what that source means.")
    st.write(f"Current job source: {_format_source_label(selected)}")
    if metadata:
        st.write(f"Source type: {metadata.display_name}")
        st.write(f"Access: {metadata.free_tier}")
        st.write(f"Current app cap: {metadata.sync_limit_note}")
        st.write(f"H-1B relevance: {metadata.h1b_relevance}")
    else:
        st.write("Source metadata is not available for this source.")


def _render_score_explainer() -> None:
    st.markdown("### Score guide")
    st.caption("How to interpret the current non-AI ranking output.")
    st.write("Strong (90+): close title fit, good stack overlap, fewer obvious risks.")
    st.write("Promising (75-89): worth reviewing, but some constraints or uncertainty remain.")
    st.write("Mixed (60-74): partial fit or meaningful risk.")
    st.write("Weak (<60): likely low payoff without a special reason to pursue.")
    st.write("Current logic is heuristic + local semantic similarity, not LLM reasoning.")


def _resume_tailoring_ready(row: dict) -> bool:
    review_status = str(row.get("tailoring_review_status", "") or "").strip().lower()
    has_content = bool(
        str(row.get("tailored_summary", "") or "").strip()
        or str(row.get("tailored_bullets", "") or "").strip()
    )
    return review_status in {"approved", "revised"} and has_content


def sync_jobs_into_db(source: SourceSpec) -> int:
    jobs = sync_source(source)
    synced_count = 0
    for job in jobs:
        job_id = upsert_job(job)
        refresh_job(job_id)
        synced_count += 1
    return synced_count


def refresh_job(job_id: int) -> None:
    profile = load_profile()
    row = get_job(job_id)
    if not row:
        return
    job = _try_enrich_partner_job(job_id, dict(row))
    score, fit_summary, risks_summary = compute_fit_score(job, profile)
    update_job_analysis(job_id, score, fit_summary, risks_summary)
    upsert_prep_artifacts(generate_prep(job_id, job, profile))


def sidebar_ingestion() -> None:
    st.sidebar.header("Development")
    if st.sidebar.button("Reset ingested data", use_container_width=True):
        clear_all_jobs()
        st.sidebar.success("All ingested jobs and prep artifacts were cleared. Refresh the page to resync sources.")
    if st.sidebar.button(
        "Recompute heuristic scores",
        use_container_width=True,
        help="Reruns the current non-AI ranking logic for all jobs already in the local database.",
    ):
        from job_copilot.services.profile import load_profile

        profile = load_profile()
        updated = 0
        for row in list_jobs():
            job_id = int(row["id"])
            job_data = dict(row)
            score, fit_summary, risks_summary = compute_fit_score(job_data, profile)
            update_job_analysis(job_id, score, fit_summary, risks_summary)
            updated += 1
        st.sidebar.success(f"Recomputed heuristic scores for {updated} jobs.")

    st.sidebar.header("Ingestion")
    manual_url = st.sidebar.text_input("Paste LinkedIn / Indeed / company URL")
    if st.sidebar.button("Add URL", use_container_width=True) and manual_url:
        job_id = upsert_job(parse_manual_job_url(manual_url))
        refresh_job(job_id)
        st.sidebar.success("Job added.")

    uploaded = st.sidebar.file_uploader("Import CSV", type=["csv"])
    if uploaded and st.sidebar.button("Load CSV", use_container_width=True):
        temp_path = Path("data") / uploaded.name
        temp_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path.write_bytes(uploaded.getbuffer())
        for job in import_csv_jobs(temp_path):
            job_id = upsert_job(job)
            refresh_job(job_id)
        st.sidebar.success("CSV imported.")

    live_col, live_info_col = st.sidebar.columns([5, 1])
    live_col.markdown("### Live sources")
    live_info_col.button(
        "i",
        key="live_sources_info",
        help=(
            "Live sources are the default-safe sync sources. "
            "They use public or official feeds/APIs, are generally free to access, "
            "and are lower-risk than capped aggregator/search providers."
        ),
        use_container_width=True,
    )
    source_specs = load_source_specs()
    quota_limited_platforms = {"adzuna", "jooble", "serpapi", "google_discovery"}
    free_enabled_sources = [
        source for source in source_specs if source.enabled and source.platform not in quota_limited_platforms
    ]
    quota_limited_sources = [source for source in source_specs if source.platform in {"adzuna", "jooble", "serpapi"}]

    if st.sidebar.button("Sync enabled live sources", use_container_width=True):
        if not free_enabled_sources:
            st.sidebar.warning("No live sources are enabled.")
        results: list[str] = []
        progress_box = st.sidebar.empty()
        detail_box = st.sidebar.container()
        for index, source in enumerate(free_enabled_sources, start=1):
            progress_box.info(
                f"Syncing source {index}/{len(free_enabled_sources)}: {source.name} ({source.platform})"
            )
            if not source.enabled:
                continue
            try:
                jobs = sync_source(source)
                synced_count = 0
                for job in jobs:
                    job_id = upsert_job(job)
                    refresh_job(job_id)
                    synced_count += 1
                results.append(f"{source.name}: synced {synced_count} jobs from {source.platform}")
                detail_box.caption(
                    f"{source.name} completed. Platform={source.platform}, identifier={source.identifier}, jobs={synced_count}"
                )
            except SourceFetchError as exc:
                results.append(f"{source.name}: error - {exc}")
                detail_box.caption(
                    f"{source.name} failed. Platform={source.platform}, identifier={source.identifier}, reason={exc}"
                )
        if results:
            progress_box.empty()
            st.sidebar.success(" | ".join(results))

    with st.sidebar.expander("Quota-limited sync"):
        quota_col, quota_info_col = st.columns([5, 1])
        quota_col.caption("Manual triggers for capped/key-based providers.")
        quota_info_col.button(
            "i",
            key="quota_sync_info",
            help=(
                "Quota-limited sync is for providers with free-tier caps or paid-style usage. "
                "The app intentionally limits pages/results per run and requires manual triggering."
            ),
            use_container_width=True,
        )
        if st.button(
            "Sync all quota-limited once",
            use_container_width=True,
            help="Runs each capped source once using the current app-side safety caps shown below.",
        ):
            status_box = st.sidebar.empty()
            detail_box = st.sidebar.container()
            results: list[str] = []
            for index, source in enumerate(quota_limited_sources, start=1):
                try:
                    status_box.info(f"Syncing capped source {index}/{len(quota_limited_sources)}: {source.name}")
                    synced_count = sync_jobs_into_db(source)
                    results.append(f"{source.name}: {synced_count}")
                    detail_box.caption(f"{source.name} completed with {synced_count} synced jobs.")
                except SourceFetchError as exc:
                    results.append(f"{source.name}: error")
                    detail_box.caption(f"{source.name} failed: {exc}")
            status_box.success(" | ".join(results))
        for source in quota_limited_sources:
            label = f"Sync {source.name}"
            metadata = SOURCE_METADATA.get(source.platform)
            help_text = source.notes
            if metadata:
                help_text = f"{metadata.sync_limit_note} {source.notes}".strip()
            if st.button(
                label,
                use_container_width=True,
                key=f"sync_{source.platform}_{source.identifier}",
                help=help_text,
            ):
                status_box = st.sidebar.empty()
                try:
                    status_box.info(f"Syncing {source.name} ({source.platform})")
                    synced_count = sync_jobs_into_db(source)
                    status_box.success(f"{source.name}: synced {synced_count} jobs")
                except SourceFetchError as exc:
                    status_box.error(f"{source.name}: {exc}")

    with st.sidebar.expander("Google discovery"):
        discovery_help = SOURCE_METADATA["google_discovery"].sync_limit_note
        if st.button("Run enabled discovery queries", use_container_width=True, help=discovery_help):
            enabled_queries = [item for item in load_discovery_queries() if item.enabled]
            if not enabled_queries:
                st.sidebar.warning("No discovery queries are enabled.")
            results: list[str] = []
            progress_box = st.sidebar.empty()
            detail_box = st.sidebar.container()
            for index, item in enumerate(enabled_queries, start=1):
                progress_box.info(
                    f"Running discovery query {index}/{len(enabled_queries)}: {item.query[:80]}"
                )
                if not item.enabled:
                    continue
                try:
                    jobs = discover_and_parse_jobs(item.query, max_results=10)
                    parsed_count = 0
                    for job in jobs:
                        job_id = upsert_job(job)
                        refresh_job(job_id)
                        parsed_count += 1
                    results.append(f"{item.query[:30]}...: parsed {parsed_count} jobs")
                    detail_box.caption(
                        f"Query completed. Query={item.query[:120]}, parsed_jobs={parsed_count}"
                    )
                except SourceFetchError as exc:
                    results.append(f"{item.query[:30]}...: error - {exc}")
                    detail_box.caption(
                        f"Query failed. Query={item.query[:120]}, reason={exc}"
                    )
            if results:
                progress_box.empty()
                st.sidebar.success(" | ".join(results))

        new_query = st.text_input("Add discovery query", key="discovery_query")
        if st.button("Save discovery query", use_container_width=True):
            if new_query:
                add_discovery_query(new_query)
                st.sidebar.success("Discovery query saved.")

            for item in load_discovery_queries():
                state = "Enabled" if item.enabled else "Disabled"
                st.caption(f"{state}: {item.query}")

    with st.sidebar.expander("Parse public job page"):
        public_job_url = st.text_input("Public job page URL", key="public_job_page_url")
        if st.button("Parse job page", use_container_width=True):
            if public_job_url:
                try:
                    job_id = upsert_job(parse_public_job_page(public_job_url))
                    refresh_job(job_id)
                    st.sidebar.success("Public job page parsed.")
                except SourceFetchError as exc:
                    st.sidebar.error(str(exc))

    with st.sidebar.expander("Add live source"):
        source_name = st.text_input("Company label", key="source_name")
        source_platform = st.selectbox(
            "Platform",
            ["greenhouse", "lever", "ashby", "adzuna", "remotive", "jooble", "serpapi"],
            key="source_platform",
        )
        source_identifier = st.text_input("Board token / site / board / keyword", key="source_identifier")
        enabled = st.checkbox("Enabled", value=True, key="source_enabled")
        if st.button("Save source", use_container_width=True):
            if source_name and source_identifier:
                upsert_source_spec(
                    SourceSpec(
                        name=source_name,
                        platform=source_platform,
                        identifier=source_identifier,
                        enabled=enabled,
                        notes="Added from dashboard.",
                    )
                )
                st.sidebar.success("Source saved.")

    with st.sidebar.expander("Configured live sources"):
        for source in source_specs:
            status = "Enabled" if source.enabled else "Disabled"
            st.write(f"{source.name} | {source.platform} | {source.identifier} | {status}")

    st.sidebar.header("Sources")
    for source in SUPPORTED_SOURCES:
        st.sidebar.caption(f"{source.name}: {'Enabled' if source.enabled else 'Disabled'}")
        st.sidebar.caption(source.compliance_notes)
    with st.sidebar.expander("Coverage and limits"):
        for platform in sorted(SOURCE_METADATA.values(), key=lambda item: (item.priority, item.display_name)):
            st.write(f"{platform.display_name} | {platform.auth}")
            st.caption(f"Free tier: {platform.free_tier}")
            st.caption(f"H-1B relevance: {platform.h1b_relevance}")
            st.caption(f"Current app cap: {platform.sync_limit_note}")


def render_job_detail(job_id: int) -> None:
    row = get_job(job_id)
    if not row:
        st.warning("Select a job to inspect.")
        return

    st.subheader(f"{row['title']} - {row['company']}")
    st.caption("Job detail view. This is the single-record cockpit for review, notes, and next action.")

    meta_col1, meta_col2, meta_col3 = st.columns(3)
    meta_col1.metric("Fit score", int(row["fit_score"] or 0), help="Current non-AI ranking score from 0-100.")
    meta_col1.caption(f"Band: {_score_band(row['fit_score'])}")
    meta_col2.metric("Status", str(row["status"]).replace("_", " ").title())
    meta_col2.caption("Workflow stage for this job.")
    meta_col3.metric("Source", str(row["source_platform"]))
    meta_col3.caption(str(row["ingestion_method"]))

    with st.expander("Why this surfaced", expanded=True):
        _render_summary_list(
            "What matched",
            row["fit_summary"],
            "No strong positive signals were captured.",
        )
        st.caption("Strongest positive signals found by the current heuristic layer.")
        _render_summary_list(
            "What may make this a waste",
            row["risks_summary"],
            "No major risks were captured.",
        )
        st.caption("Biggest current concerns or missing signals.")

    with st.expander("Job metadata"):
        st.write(f"Apply URL: {row['application_url'] or 'Not set'}")
        if row["discovered_from_url"]:
            st.write(f"Discovered from: {row['discovered_from_url']}")
        st.write(f"Location: {row['location'] or 'Not set'}")
        st.write(f"Work arrangement: {row['work_arrangement'] or 'Not set'}")
        st.write(f"Posted: {row['posting_date'] or 'Not set'}")
        st.write(f"Salary: {row['salary_text'] or 'Not disclosed'}")
        st.write(f"Employment type: {row['employment_type'] or 'Not set'}")

    with st.expander("Job description", expanded=False):
        st.caption("Raw description text as ingested, shown so you can manually confirm what the system saw.")
        description_value = st.text_area(
            "Description",
            value=row["description"] or "",
            height=260,
            key=f"job_description_{job_id}",
            label_visibility="collapsed",
        )
        st.caption(
            "You can paste a fuller public job description here before running AI analysis or resume tailoring."
        )
        if st.button(
            "Update description",
            use_container_width=True,
            key=f"update_description_{job_id}",
            help="Saves the pasted description locally and re-runs scoring/prep on this job.",
        ):
            current_notes = str(row["notes"] or "").strip()
            notes_parts = [part for part in [current_notes, "[manual_description_override]"] if part]
            update_job_ingestion_fields(
                job_id,
                description=description_value.strip(),
                notes=" ".join(dict.fromkeys(notes_parts)),
            )
            refresh_job(job_id)
            st.success("Description updated locally.")
            row = get_job(job_id)

    st.markdown("### AI fit analysis")
    st.caption("This is the first grounded AI layer. It is separate from the heuristic rank and should stay evidence-based.")
    if st.button("Run AI fit analysis", use_container_width=True, key=f"run_ai_fit_{job_id}"):
        try:
            ai_fields = run_ai_fit_analysis(dict(row), load_profile())
            update_ai_artifacts(job_id, ai_fields)
            st.success("AI fit analysis generated.")
            row = get_job(job_id)
        except AIAnalysisError as exc:
            st.error(str(exc))

    if row["ai_provider"]:
        st.caption(f"Last AI provider: {row['ai_provider']}")
    st.text_area(
        "AI fit summary",
        value=row["ai_fit_summary"] or "",
        height=120,
        help="Grounded AI summary of overall fit using your profile context plus the job description.",
    )
    st.text_area(
        "AI matching evidence",
        value=row["ai_matching_evidence"] or "",
        height=140,
        help="Specific parts of your background the AI believes are most relevant to this job.",
    )
    st.text_area(
        "AI red flags",
        value=row["ai_red_flags"] or "",
        height=120,
        help="Practical concerns the AI sees, such as missing experience or sponsorship uncertainty.",
    )
    st.text_area(
        "AI missing requirements",
        value=row["ai_missing_requirements"] or "",
        height=120,
        help="Requirements from the posting that are missing or only weakly supported by your current context.",
    )

    col1, col2 = st.columns(2)
    with col1:
        status = st.selectbox(
            "Update status",
            VALID_STATUSES,
            index=VALID_STATUSES.index(row["status"]),
            help="Choose the current pipeline stage for this job.",
        )
        next_action = st.text_input(
            "Next action",
            value=row["next_action"] or "",
            help="Short instruction for the next thing you should do on this job.",
        )
    with col2:
        notes = st.text_area(
            "Notes",
            value=row["notes"] or "",
            height=120,
            help="Free-form notes about recruiter context, concerns, deadlines, or custom observations.",
        )
        if st.button("Save status", use_container_width=True):
            update_job_status(job_id, status, notes, next_action)
            st.success("Status updated.")

    st.markdown("### Application prep")
    st.caption("These are prep artifacts only. The app does not submit applications for you.")
    if st.button("Run AI resume tailoring", use_container_width=True, key=f"run_ai_resume_tailoring_{job_id}"):
        try:
            tailoring_fields = run_ai_resume_tailoring(dict(row), load_profile())
            update_resume_tailoring(job_id, tailoring_fields)
            if str(tailoring_fields.get("tailoring_review_status", "")).strip().lower() not in {"approved", "revised"}:
                update_resume_artifacts(
                    job_id,
                    {
                        "resume_markdown_path": "",
                        "resume_html_path": "",
                        "resume_pdf_path": "",
                    },
                )
            st.success("AI resume tailoring generated and reviewed.")
            row = get_job(job_id)
        except ResumeTailoringError as exc:
            st.error(str(exc))
    tailoring_ready = _resume_tailoring_ready(dict(row))
    if not tailoring_ready:
        st.caption("Resume artifacts stay disabled until reviewed AI resume tailoring has run.")
    if st.button(
        "Generate resume artifacts",
        use_container_width=True,
        key=f"generate_resume_artifacts_{job_id}",
        disabled=not tailoring_ready,
        help="Requires AI resume tailoring with review status approved or revised.",
    ):
        try:
            artifact_fields = generate_resume_artifacts(dict(row), load_profile())
            update_resume_artifacts(job_id, artifact_fields)
            st.success("Resume artifacts generated.")
            row = get_job(job_id)
        except ResumeArtifactError as exc:
            st.error(str(exc))
    artifact_markdown_path = row["resume_markdown_path"] if tailoring_ready else ""
    artifact_html_path = row["resume_html_path"] if tailoring_ready else ""
    artifact_pdf_path = row["resume_pdf_path"] if tailoring_ready else ""
    st.text_input(
        "Resume markdown artifact",
        value=artifact_markdown_path or "",
        help="Local path to the generated markdown resume artifact for this job.",
    )
    st.text_input(
        "Resume HTML artifact",
        value=artifact_html_path or "",
        help="Local path to the generated HTML resume artifact for this job.",
    )
    st.text_input(
        "Resume PDF artifact",
        value=artifact_pdf_path or "",
        help="Local path to the generated PDF resume artifact. This is blank if no local headless browser was available.",
    )
    st.text_area(
        "Tailored summary",
        value=row["tailored_summary"] or "",
        height=120,
        help="Targeted resume summary generated from grounded context and then reviewed for supportability.",
    )
    st.text_area(
        "Selected experience evidence",
        value=row["selected_experience_evidence"] or "",
        height=140,
        help="The most relevant experiences/projects the tailoring flow selected and why they match this job.",
    )
    st.text_area(
        "Tailored resume notes",
        value=row["tailored_resume_notes"] or "",
        height=100,
        help="High-level guidance for what to emphasize or reorder in your resume for this job.",
    )
    st.text_area(
        "Tailored bullet rewrites",
        value=row["tailored_bullets"] or "",
        height=120,
        help="Reviewed bullet rewrites for a targeted resume version.",
    )
    st.text_area(
        "Tailoring review notes",
        value=row["tailoring_review_notes"] or "",
        height=100,
        help="Reviewer pass notes describing whether the generated resume content was approved, revised, or blocked.",
    )
    if row["tailoring_review_status"]:
        st.caption(f"Tailoring review status: {row['tailoring_review_status']}")
    st.text_area(
        "Screening answer drafts",
        value=row["screening_answers"] or "",
        height=160,
        help="Draft responses for common application or recruiter screening prompts.",
    )
    st.text_area(
        "Cover letter draft",
        value=row["cover_letter_draft"] or "",
        height=120,
        help="Optional short draft for cover-letter-style fields.",
    )
    st.text_area(
        "Recruiter outreach draft",
        value=row["recruiter_outreach"] or "",
        height=100,
        help="Short draft message for contacting a recruiter manually.",
    )
    st.text_area(
        "Referral request draft",
        value=row["referral_request"] or "",
        height=100,
        help="Short draft message for asking a contact for a referral.",
    )
    st.text_area(
        "Interview prep",
        value=row["interview_prep"] or "",
        height=120,
        help="Quick interview prep prompts tied to this specific role.",
    )


def main() -> None:
    st.title("AI Job Application Copilot")
    title_col, info_col = st.columns([8, 1])
    title_col.caption("Compliant, free-first tracker. Manual submission remains with you.")
    info_col.button(
        "i",
        key="page_overview_info",
        help=(
            "This dashboard shows one local queue built from public/free sources. "
            "Scores are currently heuristic and explainable, not yet LLM-generated."
        ),
        use_container_width=True,
    )
    with st.expander("What am I looking at?"):
        st.write("Top-ranked jobs: highest current fit scores in the local database.")
        st.write("Source summary: how many jobs came from each platform and ingestion method.")
        st.write("Queue: the top jobs currently surfaced for review.")
        st.write("Job detail view: metadata, status, notes, and preparation artifacts for one job.")

    sidebar_ingestion()
    profile = load_profile()

    jobs = list_jobs()
    freshness_col, posted_col, sort_col = st.columns(3)
    freshness_filter = freshness_col.selectbox(
        "Ingested freshness",
        ["Last 24 hours", "Last 3 days", "Last 7 days", "Last 14 days", "Last 30 days", "All time"],
        index=2,
        help="Filter by when the job was last ingested/seen locally.",
    )
    posted_filter = posted_col.selectbox(
        "Posted date filter",
        [
            "Posted in last 24 hours",
            "Posted in last 3 days",
            "Posted in last 7 days",
            "Posted in last 14 days",
            "Posted in last 30 days",
            "Any posted date",
        ],
        index=5,
        help="Filter by the job's actual posted date when the source or enriched public page provides it.",
    )
    sort_mode = sort_col.selectbox(
        "Sort active queue by",
        ["Score first", "Posted date + score", "Freshness + score", "Latest first"],
        help="Change how the active review queue is ordered.",
    )

    active_jobs = [row for row in jobs if row["status"] != "applied"]
    applied_jobs = [row for row in jobs if row["status"] == "applied"]
    filtered_active_jobs = _filter_jobs_by_freshness(active_jobs, freshness_filter)
    filtered_active_jobs = _filter_jobs_by_posted_date(filtered_active_jobs, posted_filter)
    sorted_active_jobs = _sort_jobs(filtered_active_jobs, sort_mode)
    total = len(jobs)
    top_20 = sorted_active_jobs[:20]

    a, b, c, d, e = st.columns(5)
    a.metric("Total jobs", total)
    a.caption("All jobs currently stored in the local SQLite database.")
    b.metric("Active queue", len(filtered_active_jobs))
    b.caption("Jobs in the current active pool after freshness filtering.")
    c.metric("Top-ranked shown", min(len(sorted_active_jobs), 20))
    c.caption("How many filtered active jobs are shown in the visible review queue.")
    d.metric("Applied", len(applied_jobs))
    d.caption("Jobs already marked applied and removed from the active pool.")
    e.metric("Ready to apply", sum(1 for row in filtered_active_jobs if row["status"] == "ready_to_apply"))
    e.caption("Filtered active jobs you have marked as prepared enough to manually apply.")

    st.markdown("### Top-ranked jobs")
    st.caption(f"Current view: ingested={freshness_filter}, posted={posted_filter}, sorted by {sort_mode}.")
    if not sorted_active_jobs:
        st.info("No jobs yet. Add a manual URL or import a CSV.")
        return

    labels = [
        f"#{row['id']} | {row['fit_score']} | {row['company']} | {row['title']}"
        for row in top_20
    ]
    selected_label = st.selectbox("Select a job", labels)
    selected_id = int(selected_label.split("|", 1)[0].replace("#", "").strip())

    selected = get_job(selected_id)
    if selected:
        left, right = st.columns([1.2, 1.8])
        with left:
            _render_profile_summary(profile)
            _render_score_explainer()
            st.markdown("### Source summary")
            st.caption("Counts grouped by source platform and ingestion method.")
            for source_name, count in _source_summary_rows(filtered_active_jobs):
                st.write(f"{count} | {source_name}")

            _render_selected_source_context(dict(selected))

            st.markdown("### Queue")
            st.caption("Top 20 jobs in the current filtered/sorted review mode. Score band helps you scan faster.")
            for row in top_20:
                st.write(
                    f"**{row['fit_score']}** ({_score_band(row['fit_score'])}) | {row['company']} | {row['title']} | {row['status']}"
                )
            with st.expander("Applied section"):
                st.caption("Jobs marked applied are stored here and kept out of the active pool.")
                if applied_jobs:
                    for row in applied_jobs[:20]:
                        st.write(
                            f"**{row['fit_score']}** ({_score_band(row['fit_score'])}) | {row['company']} | {row['title']} | {row['status']}"
                        )
                else:
                    st.caption("No applied jobs yet.")
        with right:
            render_job_detail(selected_id)
