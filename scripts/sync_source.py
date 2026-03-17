from __future__ import annotations

import argparse
from dataclasses import asdict
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from job_copilot.env import load_dotenv
from job_copilot.services.live_sources import SourceFetchError, sync_source
from job_copilot.services.profile import load_profile
from job_copilot.services.prep import generate_prep
from job_copilot.services.scoring import compute_fit_score
from job_copilot.services.source_catalog import SourceSpec
from job_copilot.storage import get_connection, init_db, update_job_analysis, upsert_job, upsert_prep_artifacts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sync one job source into the local SQLite database.")
    parser.add_argument("--platform", required=True, help="Source platform, e.g. adzuna, greenhouse, lever, ashby")
    parser.add_argument("--identifier", required=True, help="Platform-specific identifier or query")
    parser.add_argument("--name", help="Display name for the source")
    return parser.parse_args()


def count_by_platform(platform: str) -> int:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) FROM jobs WHERE source_platform = ?", (platform,)).fetchone()
        return int(row[0])


def main() -> int:
    args = parse_args()
    load_dotenv()
    init_db()

    before_count = count_by_platform(args.platform)
    source = SourceSpec(
        name=args.name or args.identifier,
        platform=args.platform,
        identifier=args.identifier,
        enabled=True,
        notes="Ad hoc CLI sync.",
    )

    print(f"[sync] platform={source.platform} identifier={source.identifier} before_count={before_count}")

    try:
        jobs = sync_source(source)
    except SourceFetchError as exc:
        print(f"[sync] failed: {exc}")
        return 1

    profile = load_profile()
    inserted = 0
    for job in jobs:
        job_id = upsert_job(job)
        job_data = asdict(job)
        score, fit_summary, risks_summary = compute_fit_score(job_data, profile)
        update_job_analysis(job_id, score, fit_summary, risks_summary)
        upsert_prep_artifacts(generate_prep(job_id, job_data, profile))
        inserted += 1

    after_count = count_by_platform(args.platform)
    print(
        f"[sync] completed platform={source.platform} fetched={len(jobs)} "
        f"processed={inserted} before_count={before_count} after_count={after_count}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
