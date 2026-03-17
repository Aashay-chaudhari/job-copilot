# Improvements and Technical Debt

Observations from a full codebase audit on 2026-03-15.
This file captures what's working, what needs attention, and what to prioritize next.

---

## Workflow Analysis

### Ingestion Pipeline
**Status:** Working well for 7 sources.

**What's solid:**
- Clean normalization to `JobRecord` shape across all source types
- Deduplication via `normalized_key` prevents double-counting
- Quota-limited sources are intentionally manual — good design choice
- Partner-source enrichment (Adzuna/Jooble) from public pages is a smart fallback

**What to improve:**
- No incremental ingestion — you must reset and resync to clean stale data
- No source health tracking — a broken provider is invisible until you manually check
- No analytics on new vs duplicate vs updated per sync run
- Google discovery is blocked (403) — needs a fresh API key or project setup
- `web_jobs.py` enrichment silently swallows all exceptions — consider logging failures

### Scoring Pipeline
**Status:** Hybrid heuristic + semantic similarity is working and explainable.

**What's solid:**
- Title-family equivalents reduce brittleness
- Score ceilings prevent inflated scores when risks accumulate
- Semantic similarity adds a second signal beyond exact keyword matching
- Sponsorship-aware penalties and bonuses are reasonable first-pass

**What to improve:**
- Clearance/defense roles still leak into high scores when title looks good but description is red-flagged
- No learning from user feedback (mark-as-bad → adjust weights)
- Sponsorship detection is purely keyword-based — "unable to sponsor" catches obvious cases but misses indirect phrasing
- `compute_fit_score` is a single 180-line function — could benefit from extracting sub-scorers for testability
- No unit tests for scoring logic

### AI Analysis Pipeline
**Status:** Working for manual per-job fit analysis and resume tailoring.

**What's solid:**
- Two-pass flow (generator + reviewer) is a good quality gate
- Grounded prompts forbid fabrication — correct approach
- Local duplicate backstop after AI output is a useful safety net

**What to improve:**
- No retry/error handling — a single API failure blocks the entire flow
- No "last run" indicator in the UI
- No evidence traceability — AI output can't be traced back to which context file line it drew from
- Reviewer pass quality depends heavily on prompt — no structured validation beyond text matching
- No side-by-side view of heuristic vs AI analysis

### Resume Artifact Pipeline
**Status:** Markdown and HTML work. PDF is fragile.

**What's solid:**
- Clean separation: tailoring → artifacts is a good two-step model
- Artifact paths stored in DB for retrieval

**What to improve:**
- PDF export depends on finding a local headless browser — fails silently on most machines
- Resume structure reads like a review packet, not a polished final resume
- No template system — the layout is hardcoded in `resume_artifacts.py`
- Artifact links in the UI are raw file paths, not clickable

### Dashboard (UI)
**Status:** Functional Streamlit app with all major controls.

**What's solid:**
- Freshness and posted-date filters are useful
- Applied jobs separated from active pool
- Collapsible job description prevents noise
- Source summary gives good at-a-glance coverage

**What to improve:**
- Sidebar is overloaded — too many expanders stacked vertically
- No pagination beyond top 20
- No bulk actions (mark multiple as archived, etc.)
- Score explanation is text-only — a simple bar or badge would improve scan speed
- Job detail view mixes metadata, AI analysis, and prep artifacts in one long scroll

---

## Code Quality Observations

### Good patterns already in place
- Dataclass models with slots for performance
- Modular service architecture (ingestion, scoring, AI, artifacts, UI all separate)
- SQLite with migrations for schema evolution
- Environment variable isolation via `.env`

### Things to address
- `__pycache__` exists in repo root — already in `.gitignore` but should be cleaned
- `Aashay Resume.pdf` in repo root — should move to `data/` or be excluded from version control
- `todouser.md` is empty and unused — delete it
- `tasks.md` in root overlaps with `docs/MILESTONES.md` and `docs/STATUS.md` — consolidate
- `.gitignore` is minimal — should add `.venv/`, `data/job_copilot.db`, `artifacts/`, `*.pdf` patterns
- No `requirements-dev.txt` or `pyproject.toml` — dependencies beyond streamlit/pydantic are installed manually
- No tests anywhere in the project
- `scripts/` utilities have no error handling for missing env vars

---

## Priority Recommendations

### Do now (high impact, low effort)
1. Update `.gitignore` to cover `.venv/`, `*.db`, `artifacts/`, `*.pdf`
2. Delete `todouser.md` (empty, unused)
3. Move or exclude `Aashay Resume.pdf` from version control
4. Consolidate task tracking into one clear system (this file + MILESTONES.md)
5. Add `CLAUDE.md` so Claude Code understands the project going forward

### Do soon (medium effort, important for daily use)
1. Add basic error logging to ingestion and AI pipelines
2. Add a "last synced" timestamp per source in the UI
3. Make artifact links clickable in the dashboard
4. Add a `--dry-run` flag to sync scripts for testing
5. Add at least smoke tests for scoring and storage

### Do later (significant effort, strategic)
1. Replace hardcoded resume layout with a template system
2. Add cross-machine PDF export (wkhtmltopdf or weasyprint)
3. Add user feedback loop for scoring calibration
4. Add structured logging instead of silent exception swallowing
5. Consider migrating to `pyproject.toml` for proper packaging
