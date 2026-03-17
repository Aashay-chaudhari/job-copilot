from __future__ import annotations

from job_copilot.services.ingestion import load_seed_jobs
from job_copilot.services.prep import generate_prep
from job_copilot.services.profile import load_profile
from job_copilot.services.scoring import compute_fit_score
from job_copilot.storage import (
    get_job,
    init_db,
    list_jobs,
    seed_jobs,
    update_job_analysis,
    upsert_prep_artifacts,
)


def bootstrap_demo_data() -> None:
    init_db()
    if list_jobs():
        return

    seed_jobs(load_seed_jobs())
    profile = load_profile()
    for row in list_jobs():
        score, fit_summary, risks_summary = compute_fit_score(dict(row), profile)
        job_id = int(row["id"])
        update_job_analysis(job_id, score, fit_summary, risks_summary)
        job = get_job(job_id)
        if job:
            upsert_prep_artifacts(generate_prep(job_id, dict(job), profile))
