# Job Copilot

A personal AI-powered job search tool. Aggregates jobs from 7 public sources, ranks them against your profile, and generates tailored resume artifacts — all locally, all under your control.

**You review everything. You submit manually. The tool does the heavy lifting of finding, ranking, and preparing.**

---

## Quick Start

```bash
# 1. Set up Python environment
python -m venv .venv
source .venv/Scripts/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Add your API keys to .env
#    At minimum, set ANTHROPIC_API_KEY for AI features

# 4. Launch
streamlit run app.py
```

The dashboard opens in your browser. From there you can sync sources, review ranked jobs, run AI analysis, and generate tailored resumes.

---

## What It Does

### 1. Finds jobs from 7 sources
Pulls from Greenhouse, Lever, Ashby, Remotive (free), plus Adzuna, Jooble, SerpApi (quota-limited). All jobs are normalized, deduplicated, and stored locally in SQLite.

### 2. Ranks them against your profile
A hybrid scoring system (keyword matching + semantic similarity) ranks every job based on your target roles, skills, domains, and constraints. No AI needed for this step — it's fast, cheap, and explainable.

**Score bands:** Strong (90+) · Promising (75-89) · Mixed (60-74) · Weak (<60)

### 3. AI fit analysis (manual, per job)
Select a job and run AI analysis powered by Claude. Gets you a grounded assessment: what matches your background, what's a red flag, what's missing. No fabrication — the AI only uses your actual experience.

### 4. AI resume tailoring (manual, per job)
Two-pass generation: an AI generator drafts tailored bullets and summary, then an AI reviewer removes unsupported claims and tightens language. Your base experience is merged in for completeness.

### 5. Resume artifacts
Generates markdown and HTML resumes. PDF export works when a local headless browser is available.

---

## Your Profile

The system ranks jobs against **your** profile. Edit these files to match your background:

| File | What it controls |
|------|-----------------|
| `data/profile.json` | Target roles, skills, domains, visa constraints, avoid-roles |
| `data/profile_context.md` | Rich background narrative for AI prompts |
| `data/experience_projects.md` | Detailed work history with impact bullets |
| `data/contact_links.md` | Name, email, phone, LinkedIn for resume headers |

After editing, click "Recompute heuristic scores" in the dashboard sidebar to re-rank all jobs.

---

## Sources

### Always-on (free, no key needed)
- **Greenhouse** — public ATS feeds from configured companies
- **Lever** — public ATS feeds from configured companies
- **Ashby** — public ATS feeds from configured companies
- **Remotive** — public remote job API

### Manual sync (quota-limited, needs API keys)
- **Adzuna** — up to 250 jobs/query
- **Jooble** — up to 150 jobs/query
- **SerpApi** — 1 search/query

### Blocked
- **Google discovery** — implemented but returns 403 (needs new API project/key)

Configure sources in `data/sources.json` (65 entries pre-configured) or add them through the dashboard sidebar.

---

## API Keys

Add to `.env` in the project root:

```env
# Required for AI features
ANTHROPIC_API_KEY=your-key-here

# Optional — for quota-limited sources
ADZUNA_API_ID=
ADZUNA_API_KEY=
JOOBLE_API_KEY=
SERPAPI_API_KEY=

# Optional — for Google discovery (currently blocked)
GOOGLE_API_KEY=
GOOGLE_SEARCH_ENGINE_ID=
```

---

## CLI Scripts

For testing or one-off operations without the dashboard:

```bash
# Sync a single source
python scripts/sync_source.py --platform adzuna --identifier "data engineer" --name Adzuna-DE

# Show job counts by source
python scripts/db_report.py --platform adzuna --limit 5

# Rescore all jobs
python scripts/recompute_scores.py

# Run a single discovery query
python scripts/run_discovery.py --query "site:boards.greenhouse.io data engineer" --max-results 10
```

---

## Project Status

| Milestone | Status |
|-----------|--------|
| M1. Heuristic ranking | Done |
| M2. Query expansion | Active — tuning |
| M5. AI fit analysis | Active — working |
| M6. AI resume tailoring | Active — working |
| M7. Resume artifacts | Active — MD/HTML work, PDF fragile |
| M3. Sponsorship filtering | Planned |
| M8. Quality review loop | Planned |
| M9. Application cockpit | Planned |

See [docs/MILESTONES.md](docs/MILESTONES.md) for details, [docs/TASKS.md](docs/TASKS.md) for the active backlog, and [docs/STATUS.md](docs/STATUS.md) for current state.

---

## Docs

| Document | Purpose |
|----------|---------|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design, layers, key files |
| [MILESTONES.md](docs/MILESTONES.md) | Delivery tracker with scope and status |
| [TASKS.md](docs/TASKS.md) | Active task backlog (checked = done) |
| [STATUS.md](docs/STATUS.md) | Current project state snapshot |
| [WORKLOG.md](docs/WORKLOG.md) | What shipped, chronological |
| [IMPROVEMENTS.md](docs/IMPROVEMENTS.md) | Technical debt and improvement notes |
| [CLAUDE.md](CLAUDE.md) | Claude Code project context |

---

## Design Principles

- **Quality over volume.** Surface fewer, better-fit jobs instead of a firehose.
- **No auto-submission.** You review everything. You click apply.
- **No fabrication.** AI outputs are grounded in your actual experience. No invented metrics, no hallucinated skills.
- **Explainable ranking.** The heuristic layer tells you *why* a job scored the way it did.
- **Free-first.** Core functionality works with free/public sources. Paid APIs are optional extras.
- **Local-first.** All data stays on your machine. SQLite, local files, no cloud dependency.
