from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ARTIFACTS_DIR = BASE_DIR / "artifacts"
DB_PATH = DATA_DIR / "job_copilot.db"
PROFILE_PATH = DATA_DIR / "profile.json"
PROFILE_CONTEXT_PATH = DATA_DIR / "profile_context.md"
EXPERIENCE_PROJECTS_PATH = DATA_DIR / "experience_projects.md"
CONTACT_LINKS_PATH = DATA_DIR / "contact_links.md"
SOURCES_PATH = DATA_DIR / "sources.json"
