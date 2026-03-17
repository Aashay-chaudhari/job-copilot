# Architecture

How the system works, layer by layer.

---

## Overview

```
Sources (7 APIs) → Ingestion → SQLite → Heuristic Ranking → Dashboard
                                              ↓
                                    AI Fit Analysis (manual)
                                              ↓
                                    AI Resume Tailoring (manual)
                                              ↓
                                    Resume Artifacts (MD/HTML/PDF)
```

## Layers

### 1. Ingestion

Pulls jobs from public and approved sources into local SQLite.

**No AI is used here.** This is pure data collection and normalization.

**Sources:**
| Source | Type | Auth | Limit |
|--------|------|------|-------|
| Greenhouse | Public ATS feed | None | No cap |
| Lever | Public ATS feed | None | No cap |
| Ashby | Public ATS feed | None | No cap |
| Remotive | Public API | None | 1 req/query |
| Adzuna | REST API | API key | 250 jobs/query |
| Jooble | REST API | API key | 150 jobs/query |
| SerpApi | Search wrapper | API key | 1 search/query |
| Google discovery | Custom Search | API key | 10 URLs/query |

**Flow:** Fetch → normalize to `JobRecord` → deduplicate via `normalized_key` → store → score.

**Why some sources are manual:** Free-tier quota caps. The app requires explicit triggers to prevent accidental quota burn.

**Query expansion:** Profile-driven role families (data engineer, AI engineer, ML engineer, etc.) instead of generic software engineering terms. Capped APIs are spent on highest-value queries first.

### 2. Heuristic Ranking

**No AI is used here.** This is a hybrid non-AI ranking layer: explicit rules + local semantic similarity.

**Why:** It's cheap, fast, explainable, and gives a reliable baseline before adding AI.

**Inputs:**
- `data/profile.json` (target roles, skills, domains, constraints)
- Job metadata and description

**Scoring rewards:**
- Role-title matches to target families
- Primary role priority: data engineer → AI engineer → gen AI → ML
- Stack overlap (Snowflake, dbt, Spark, etc.)
- Data engineering, applied AI, data platform signals
- Preferred domain matches (healthcare, AI infra, fintech, etc.)
- Sponsorship-friendly language and known sponsor companies

**Scoring penalizes:**
- BI/reporting, front-end, clearance, defense, consulting roles
- Over-senior management titles
- Sponsorship-unfriendly language
- Missing compensation

**Score bands:** Strong (90+), Promising (75-89), Mixed (60-74), Weak (<60)

**Semantic matching:** Local token-weighted cosine similarity. Not an LLM. Reduces brittleness from exact keyword matching by recognizing related role language.

### 3. AI Fit Analysis

**Uses AI.** Claude API with grounded context. Manual per-job, not batch.

**Inputs:**
- `data/profile.json`
- `data/profile_context.md`
- `data/experience_projects.md`
- Selected job metadata and description

**Outputs:** Fit summary, matching evidence, red flags, missing requirements.

**Quality rule:** Never fabricate experience. Never invent metrics. Stay grounded in context files.

### 4. AI Resume Tailoring

**Uses AI.** Two-pass flow for quality control.

1. **Generator pass:** Selects relevant evidence, drafts bullets, drafts summary
2. **Reviewer pass:** Removes unsupported claims, revises overstated language, can block output
3. **Local cleanup:** Normalizes structured output, removes duplicate bullets

**Important:** The final resume combines reviewed AI output WITH the base experience inventory. Duplicate-looking bullets can still occur if AI and source bullets say almost the same thing differently.

### 5. Resume Artifacts

Turns tailored content into downloadable files.

**Generates:** Markdown → HTML → PDF (conditional on local headless browser)

**Inputs:** Reviewed tailoring output + base experience from `data/experience_projects.md` + contact info from `data/contact_links.md`

**Storage:** `artifacts/resumes/job_${id}_${slug}/tailored_resume.{md,html,pdf}`

---

## Key Files

| File | Purpose |
|------|---------|
| `app.py` | Entry point — loads env, launches Streamlit |
| `job_copilot/models.py` | Data models (JobRecord, PrepArtifacts) |
| `job_copilot/storage.py` | SQLite schema, migrations, queries |
| `job_copilot/config.py` | Path constants |
| `job_copilot/services/live_sources.py` | All 7 source fetchers |
| `job_copilot/services/scoring.py` | Heuristic + semantic ranking |
| `job_copilot/services/semantic.py` | Local cosine similarity |
| `job_copilot/services/ai_analysis.py` | AI fit analysis (Claude) |
| `job_copilot/services/ai_resume_tailoring.py` | Two-pass resume tailoring |
| `job_copilot/services/resume_artifacts.py` | MD/HTML/PDF generation |
| `job_copilot/services/web_jobs.py` | Public page parsing, enrichment |
| `job_copilot/ui/dashboard.py` | Streamlit frontend |
| `data/profile.json` | Structured candidate profile |
| `data/profile_context.md` | Rich background context |
| `data/experience_projects.md` | Work history with impact bullets |
| `data/contact_links.md` | Resume contact metadata |
| `data/sources.json` | Source catalog (65 entries) |

---

## Database

SQLite at `data/job_copilot.db`.

**Tables:**
- `jobs` — All ingested jobs with scores, status, metadata. Unique on `normalized_key`.
- `prep_artifacts` — AI analysis, tailoring, and artifact paths. Foreign key to `jobs.id`.

**Statuses:** discovered → shortlisted → ready_to_apply → applied → recruiter_contacted → interview → rejected → archived
