# Project Status

Last updated: 2026-03-15

## Where things stand

The first end-to-end path is **working**: ingest → rank → AI analysis → resume tailoring → artifact generation.

| Area | State | Notes |
|------|-------|-------|
| Source ingestion | Working | 7 sources, ~1,858 jobs verified |
| Heuristic ranking | Done (M1) | Hybrid keyword + semantic, profile-aware |
| Query expansion | In progress (M2) | Role families deployed, tuning ongoing |
| AI fit analysis | In progress (M5) | Manual per-job, grounded, no fabrication |
| AI resume tailoring | In progress (M6) | Generator + reviewer pass, working |
| Resume artifacts | In progress (M7) | MD/HTML work, PDF fragile |
| Google discovery | Blocked | 403 on current API key/project |

## Working sources

| Source | Type | Status |
|--------|------|--------|
| Greenhouse | Public ATS feed | Working |
| Lever | Public ATS feed | Working |
| Ashby | Public ATS feed | Working |
| Remotive | Public API (no key) | Working |
| Adzuna | Quota-limited API | Working (manual sync) |
| Jooble | Quota-limited API | Working (manual sync) |
| SerpApi | Quota-limited API | Working (manual sync) |
| Google discovery | Conditional | Blocked by 403 |

## Current focus

1. Stabilize the AI analysis → tailoring → artifact pipeline
2. Tune M2 queries to reduce defense/clearance noise
3. Improve resume artifact formatting to feel like a real resume
4. Make artifact links clickable in the dashboard

## Known blockers

- **Google API:** Returns 403 — needs a new project or key setup
- **PDF export:** Requires a local headless browser path, fails silently otherwise
- **API keys:** All keys in `.env` need to be populated for full functionality

## Profile state

- `data/profile.json` — up to date with latest candidate context
- `data/profile_context.md` — populated with skills, domains, constraints
- `data/experience_projects.md` — detailed work history with impact bullets
- Latest signals include: SQL migration work, governed AI/data workflows (Medpace)
