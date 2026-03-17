from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from job_copilot.config import DATA_DIR
from job_copilot.services.web_jobs import DEFAULT_DISCOVERY_QUERIES


DISCOVERY_PATH = DATA_DIR / "discovery_queries.json"


@dataclass(slots=True)
class DiscoveryQuery:
    query: str
    enabled: bool = True


def load_discovery_queries() -> list[DiscoveryQuery]:
    DISCOVERY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not DISCOVERY_PATH.exists():
        defaults = [DiscoveryQuery(query=item) for item in DEFAULT_DISCOVERY_QUERIES]
        save_discovery_queries(defaults)
        return defaults
    data = json.loads(DISCOVERY_PATH.read_text(encoding="utf-8"))
    return [DiscoveryQuery(**item) for item in data]


def save_discovery_queries(queries: list[DiscoveryQuery]) -> None:
    DISCOVERY_PATH.parent.mkdir(parents=True, exist_ok=True)
    DISCOVERY_PATH.write_text(json.dumps([asdict(item) for item in queries], indent=2), encoding="utf-8")


def add_discovery_query(query: str, enabled: bool = True) -> None:
    queries = load_discovery_queries()
    if any(item.query == query for item in queries):
        return
    queries.append(DiscoveryQuery(query=query, enabled=enabled))
    save_discovery_queries(queries)
