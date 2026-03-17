from __future__ import annotations

import json

from job_copilot.config import PROFILE_PATH


DEFAULT_PROFILE = {
    "headline": "Software engineer targeting backend, data, and ML-adjacent roles",
    "skills": ["Python", "SQL", "APIs", "FastAPI", "Data Pipelines"],
    "target_roles": ["software engineer", "backend", "data scientist", "machine learning engineer"],
    "preferred_locations": ["new york", "remote"],
    "preferred_work_arrangements": ["remote", "hybrid"],
}


def load_profile() -> dict:
    if PROFILE_PATH.exists():
        return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROFILE_PATH.write_text(json.dumps(DEFAULT_PROFILE, indent=2), encoding="utf-8")
    return DEFAULT_PROFILE.copy()
