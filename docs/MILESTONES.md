# Milestones

Project delivery tracker. Updated as work completes.

## Status legend

| Symbol | Meaning |
|--------|---------|
| done | Shipped and working |
| active | Currently being built or refined |
| planned | Scoped but not started |

---

## M1. Heuristic Ranking — done

Hybrid non-AI ranking using keyword matching, semantic similarity, and profile-aware scoring.

**What shipped:**
- Profile-driven scoring from `data/profile.json`
- Title-family equivalents (ML Engineer = Machine Learning Engineer, etc.)
- Role priority weighting (Data Engineer > AI Engineer > Gen AI > ML)
- Stack overlap, domain matching, sponsorship signals
- Penalty system for clearance, defense, consulting, BI, over-senior roles
- Score ceilings that cap inflated scores when risks accumulate
- Lightweight cosine similarity as a second signal

**Definition of done:** Low-fit jobs pushed down aggressively, risk summaries mention real concerns.

---

## M2. Query Expansion — active

Profile-driven query families instead of generic software engineer terms.

**What shipped:**
- Role families for data/AI/ML/platform searches across all sources
- Expanded source catalog: Adzuna (16 queries), Jooble (10), SerpApi (8), Remotive (8)
- Discovery queries targeting ATS-hosted roles on Greenhouse, Lever, Ashby

**Still needs:**
- Tuning to reduce defense/clearance noise in data engineer queries
- Better per-source query priority so capped APIs hit highest-value terms first

**Definition of done:** More relevant jobs per sync, better source diversity, less noise.

---

## M3. Sponsorship-Aware Filtering — planned

Improve ranking for H-1B realism beyond current keyword matching.

**Scope:** Company scale/maturity signals, sponsorship wording detection, "likely/unknown/unlikely sponsor" hints.

---

## M4. Structured Profile Parser — planned

Auto-generate `profile.json` from markdown context files to reduce manual drift.

---

## M5. AI Fit Analysis — active

Manual per-job AI analysis using Claude with grounded context.

**What shipped:**
- Grounded prompt using profile.json + profile_context.md + experience_projects.md
- Structured output: fit summary, matching evidence, red flags, missing requirements
- Strict no-fabrication constraints
- Results stored in `prep_artifacts` table

**Still needs:**
- Retry/error handling for API failures
- "Last run" indicator in UI
- Evidence traceability back to source context

**Definition of done:** AI output is noticeably better than heuristic summaries, stays grounded.

---

## M6. AI Resume Tailoring — active

Two-pass resume generation: generator drafts, reviewer validates.

**What shipped:**
- Generator pass: selects evidence, drafts bullets, drafts summary
- Reviewer pass: removes unsupported claims, revises overstated language
- Local duplicate cleanup before storage
- Structured output normalization (fixed raw list/dict string issue)

**Still needs:**
- Stronger evidence citations in reviewer pass
- Side-by-side view of heuristic vs AI output

**Definition of done:** Tailored content is job-specific, factual, clearly better than generic text.

---

## M7. Resume Artifact Generation — active

Turn tailored content into downloadable resume files.

**What shipped:**
- Markdown and HTML generation from reviewed tailoring + base experience
- PDF export via local headless browser (when available)
- Artifact paths stored in database
- Contact metadata from `data/contact_links.md`

**Still needs:**
- Resume structure should feel like a final resume, not a review packet
- Clickable artifact links in UI (currently raw paths)
- Cross-machine PDF reliability

**Definition of done:** User can open/download a tailored PDF for a specific job.

---

## M8. Quality Review Loop — planned

Second-pass review for unsupported claims, vague bullets, poor keyword coverage.

---

## M9. Application Cockpit — planned

Full manual-application workspace: tailored resume + recruiter drafts + screening answers + interview prep + clear next action per job.

---

## Execution order

1. Finish M2 (query tuning)
2. Stabilize M5/M6/M7 (AI analysis → tailoring → artifacts)
3. M8 (review loop)
4. M3 (sponsorship awareness)
5. M9 (cockpit completion)
6. M4 (profile parser)

## Refinement tracks (ongoing)

| Track | Focus |
|-------|-------|
| R1. Artifact quality | Resume formatting, section structure, typography |
| R2. Retrieval quality | Query tuning, noise reduction, sponsor realism |
| R3. Review and trust | Evidence traceability, unsupported claim detection |
| R4. Cockpit | Artifact preview, action flow, outreach usability |
