# AI Job Application Copilot

## What this project is

A personal job search tool that aggregates jobs from public sources, ranks them against a candidate profile, and generates AI-tailored resume artifacts. Built for manual application workflows — it does NOT submit applications automatically.

## Tech stack

- **Python 3.11+** with Streamlit for the UI
- **SQLite** for local storage (no external database)
- **Claude API** (Anthropic) for AI fit analysis and resume tailoring
- **No frameworks** beyond Streamlit and Pydantic — intentionally lightweight

## How to run

```bash
source .venv/Scripts/activate  # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Project structure

```
app.py                          # Entry point
job_copilot/
  models.py                     # JobRecord, PrepArtifacts dataclasses
  storage.py                    # SQLite schema, migrations, all queries
  config.py                     # Path constants
  env.py                        # Environment variable loader
  bootstrap.py                  # Demo data initialization
  services/
    live_sources.py             # 7 source fetchers (Greenhouse, Lever, Ashby, etc.)
    scoring.py                  # Heuristic + semantic ranking
    semantic.py                 # Local cosine similarity (no LLM)
    ai_analysis.py              # Claude-based fit analysis
    ai_resume_tailoring.py      # Two-pass resume generation
    resume_artifacts.py         # MD/HTML/PDF generation
    web_jobs.py                 # Public page parsing and enrichment
    ingestion.py                # CSV import, URL parsing
    connectors.py               # Connector registry
    prep.py                     # Placeholder prep generation
    profile.py                  # Profile loader
    source_catalog.py           # Source config persistence
    source_metadata.py          # Source metadata and limits
    discovery_catalog.py        # Google Custom Search config
  ui/
    dashboard.py                # Streamlit frontend (~900 lines)
data/
  profile.json                  # Structured candidate profile
  profile_context.md            # Rich background context
  experience_projects.md        # Work history
  contact_links.md              # Resume contact info
  sources.json                  # Source catalog (65 entries)
  discovery_queries.json        # Google Custom Search queries
  job_copilot.db                # SQLite database (not in git)
scripts/
  sync_source.py                # CLI: sync a single source
  db_report.py                  # CLI: show job counts
  recompute_scores.py           # CLI: bulk rescore
  run_discovery.py              # CLI: run a discovery query
docs/
  ARCHITECTURE.md               # System design and layer docs
  MILESTONES.md                 # Delivery tracker
  STATUS.md                     # Current project state
  WORKLOG.md                    # What shipped, chronological
  IMPROVEMENTS.md               # Technical debt and improvement notes
  TASKS.md                      # Active task backlog
```

## Key conventions

- **No fabrication in AI prompts.** All AI outputs must be grounded in the candidate context files.
- **Manual sync for quota-limited sources.** Adzuna, Jooble, SerpApi have free-tier caps and require explicit triggers.
- **Heuristic ranking is non-AI.** The scoring layer uses keyword matching and local cosine similarity, not LLMs.
- **Two-pass AI resume tailoring.** Generator drafts, reviewer validates. Unsupported claims get removed.
- **Score ceilings.** Accumulated risks cap the maximum score a job can reach.

## Environment variables

Required in `.env`:
- `ANTHROPIC_API_KEY` — for AI fit analysis and resume tailoring
- `GOOGLE_API_KEY` + `GOOGLE_SEARCH_ENGINE_ID` — for discovery (currently blocked)
- `ADZUNA_API_ID` + `ADZUNA_API_KEY` — for Adzuna source
- `JOOBLE_API_KEY` — for Jooble source
- `SERPAPI_API_KEY` — for SerpApi source

## Important constraints

- **H-1B sponsorship** is a hard constraint for the candidate. Ranking penalizes sponsorship-unfriendly roles.
- **Target roles** (priority order): Data Engineer, AI Engineer, Gen AI Engineer, ML Engineer
- **Avoid roles:** BI analyst, reporting analyst, front-end engineer
- **Quality over volume.** The system is designed to surface fewer, better-fit jobs.

## When editing code

- `storage.py` has a migration system — add new columns via `MIGRATIONS` list, not by editing the `SCHEMA` string directly
- `scoring.py` is the ranking brain — changes here affect every job's score; test on real data before deploying
- `dashboard.py` is the largest file (~900 lines) — the UI entry point is `main()`
- Profile changes go in `data/profile.json` and the markdown context files, then run "Recompute heuristic scores" in the UI
