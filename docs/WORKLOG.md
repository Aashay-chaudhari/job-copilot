# Work Log

Chronological record of what shipped. Most recent first.

---

## 2026-03-15 — Repository cleanup and Claude Code migration

- Full codebase audit and documentation rewrite
- Consolidated docs: MILESTONES, STATUS, WORKLOG, IMPROVEMENTS
- Removed redundant files (todouser.md, root tasks.md)
- Created CLAUDE.md for Claude Code workflow
- Created TASKS.md with backlog populated from completed work
- Rewrote README.md to be human-centric
- Updated .gitignore for proper exclusions
- Initialized git repository

## 2026-03-12 to 2026-03-14 — End-to-end AI pipeline

- Fixed artifact formatting: structured AI outputs now render as readable bullets instead of raw Python list/dict strings
- Added posted-date filter and "Posted date + score" queue sort
- Improved aggregator quality: Jooble now prefers `jobDescription` over `snippet`
- Added best-effort public-page enrichment for short Adzuna/Jooble records
- Implemented applied jobs section (separated from active pool)
- Added heuristic explanations as readable matched/risk lists
- Added collapsible raw job description in UI
- Added refinement roadmap to MILESTONES.md
- Created tasks.md with working agreement for next steps

## 2026-03-12 — AI resume tailoring and artifacts (M6, M7)

- Added AI resume tailoring with generator + reviewer two-pass flow
- Added markdown and HTML resume artifact generation
- Added conditional PDF export via local headless browser
- Added local duplicate cleanup between AI bullets and base experience
- Stored artifact paths in database for retrieval

## 2026-03-12 — AI fit analysis (M5)

- Added manual per-job AI fit analysis using Claude API
- Grounded prompts using profile.json + context files
- Structured output: fit summary, evidence, red flags, missing requirements
- Tightened to stronger default model and stricter no-speculation instructions
- Added dashboard explainability: score bands, profile summary, source context

## 2026-03-12 — Query expansion (M2 start)

- Replaced generic software-engineer queries with profile-driven role families
- Expanded source catalogs for Adzuna (16), Jooble (10), SerpApi (8), Remotive (8)
- Expanded discovery queries for ATS-hosted data/AI/ML/platform roles
- Validated on real sources: Adzuna 250 jobs, Jooble 150 with heavy dedup
- Simplified role priority: Data Engineer → AI Engineer → Gen AI → ML Engineer

## 2026-03-12 — Heuristic ranking (M1 complete)

- Replaced generic scorer with candidate-aware heuristic ranking
- Added lightweight local semantic similarity (cosine, token-weighted)
- Added title-family equivalents for related role matching
- Added score ceilings and risk-based caps
- Added role-priority weighting and sponsorship/defense/consulting suppression
- Rescored entire local database

## 2026-03-12 — Multi-source coverage

- Added 7 working sources: Greenhouse, Lever, Ashby, Adzuna, Jooble, SerpApi, Remotive
- Added source-limit explanations in UI
- Added reset flow for replaying sync behavior
- Added profile input files (profile_context.md, experience_projects.md)
- Updated profile.json from latest candidate context
- Added richer role coverage for data/ML/platform searches

## Pre-2026-03-12 — Foundation

- Project scaffolding with Streamlit + SQLite
- Initial job ingestion from Greenhouse/Lever/Ashby
- Basic scoring and job queue
- Data models (JobRecord, PrepArtifacts)
- Source catalog configuration system
- Bootstrap and demo data support
