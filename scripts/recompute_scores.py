from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from job_copilot.env import load_dotenv
from job_copilot.services.profile import load_profile
from job_copilot.services.scoring import compute_fit_score
from job_copilot.storage import get_connection, get_job, init_db, update_job_analysis


def main() -> int:
    load_dotenv()
    init_db()
    profile = load_profile()
    updated = 0
    with get_connection() as conn:
        rows = conn.execute("SELECT id FROM jobs").fetchall()
    for row in rows:
        job_id = int(row["id"])
        job = get_job(job_id)
        if not job:
            continue
        job_data = dict(job)
        score, fit_summary, risks_summary = compute_fit_score(job_data, profile)
        update_job_analysis(job_id, score, fit_summary, risks_summary)
        updated += 1
    print(f"recomputed_jobs={updated}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
