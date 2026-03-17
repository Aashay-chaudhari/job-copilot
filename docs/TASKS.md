# Tasks

Active backlog for the project. Checked items are done.

---

## Completed

- [x] Scaffold project with Streamlit + SQLite
- [x] Add Greenhouse, Lever, Ashby source fetchers
- [x] Add Adzuna, Jooble, SerpApi, Remotive source fetchers
- [x] Build JobRecord and PrepArtifacts data models
- [x] Implement SQLite storage with upsert and deduplication
- [x] Add source catalog configuration system (sources.json)
- [x] Add profile input files (profile.json, profile_context.md, experience_projects.md)
- [x] Implement heuristic scoring with keyword matching (M1)
- [x] Add local semantic similarity scoring (M1)
- [x] Add title-family equivalents for flexible role matching (M1)
- [x] Add score ceilings and risk-based caps (M1)
- [x] Add sponsorship-aware penalties and bonuses (M1)
- [x] Add defense/clearance/consulting suppression (M1)
- [x] Replace generic queries with profile-driven role families (M2 start)
- [x] Expand source catalogs for Adzuna, Jooble, SerpApi, Remotive (M2)
- [x] Add discovery queries for ATS-hosted roles (M2)
- [x] Implement manual AI fit analysis with Claude API (M5)
- [x] Implement two-pass AI resume tailoring: generator + reviewer (M6)
- [x] Implement markdown and HTML resume artifact generation (M7)
- [x] Add conditional PDF export via local headless browser (M7)
- [x] Fix artifact formatting (raw list/dict strings → readable bullets)
- [x] Add posted-date filter and queue sorting options
- [x] Add aggregator enrichment (Adzuna/Jooble from public pages)
- [x] Separate applied jobs from active pool
- [x] Add heuristic explanation as readable matched/risk lists
- [x] Add collapsible raw job description in UI
- [x] Add source summary and coverage display
- [x] Add quota-limited manual sync controls
- [x] Add Google discovery integration (blocked by API access)
- [x] Add manual URL ingestion and CSV import
- [x] Add public job page parser
- [x] Repository cleanup and documentation rewrite (2026-03-15)
- [x] Create CLAUDE.md for Claude Code workflow
- [x] Consolidate docs (ARCHITECTURE, IMPROVEMENTS, TASKS)

---

## Active — high priority

- [ ] Make artifact links clickable in the dashboard (currently raw file paths)
- [ ] Tighten resume artifact structure to read like a real resume
- [ ] Test and validate PDF export reliability on current machine
- [ ] Add retry/error handling to AI analysis and tailoring pipelines
- [ ] Add "last run" timestamp for AI operations in the UI
- [ ] Tune M2 queries to reduce defense/clearance noise in results

## Active — medium priority

- [ ] Add incremental ingestion / DB hygiene (avoid full reset to clean stale data)
- [ ] Add source health tracking (surface broken providers in UI)
- [ ] Add sync analytics: new vs duplicate vs updated per run
- [ ] Improve sponsorship-aware filtering beyond keyword matching
- [ ] Add stronger evidence citation in AI resume tailoring
- [ ] Add review loop for exported resumes before final use
- [ ] Decide: auto-enrichment during sync vs on-demand refresh

## Planned — lower priority

- [ ] Build resume template system with reusable sections
- [ ] Add cross-machine PDF export (weasyprint or wkhtmltopdf)
- [ ] Complete application cockpit (outreach drafts, screening answers, interview prep)
- [ ] Add target-company discovery / ATS detection at scale
- [ ] Add richer queue controls (time windows, freshness, source slicing, pagination)
- [ ] Add bulk actions (archive multiple jobs, etc.)
- [ ] Add user feedback loop for scoring calibration
- [ ] Fix Google discovery API access (new project/key)
- [ ] Add unit tests for scoring and storage
- [ ] Consider migration to pyproject.toml for packaging

---

## Questions to resolve

1. Should "latest heuristic" default to newest-first or hybrid freshness+score?
2. Should partner-source enrichment run automatically during sync?
3. Is the AI-generated summary strong enough to upload as-is, or does it need a human pass?
4. Should heuristic and AI summaries be shown side by side or merged?
