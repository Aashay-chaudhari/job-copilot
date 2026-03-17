from __future__ import annotations

import ast
import difflib
import html
import os
import re
import subprocess
from pathlib import Path

from job_copilot.config import ARTIFACTS_DIR, CONTACT_LINKS_PATH, EXPERIENCE_PROJECTS_PATH


class ResumeArtifactError(RuntimeError):
    pass


def _slugify(value: str) -> str:
    lowered = value.lower().strip()
    lowered = re.sub(r"[^a-z0-9]+", "-", lowered)
    return lowered.strip("-") or "job"


def _clean_text(value: str) -> str:
    replacements = {
        "\u00c3\u00a2\u00e2\u20ac\u201d": "-",
        "\u00c3\u00a2\u00e2\u20ac\u201c": "-",
        "\u00c3\u00a2\u00e2\u20ac\u2122": "'",
        "\u00c3\u00a2\u00e2\u20ac\u0153": '"',
        "\u00c3\u00a2\u00e2\u20ac\u00c2\u009d": '"',
        "\u00e2\u20ac\u201c": "-",
        "\u00e2\u20ac\u201d": "-",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
    }
    cleaned = value or ""
    for bad, good in replacements.items():
        cleaned = cleaned.replace(bad, good)
    return cleaned.strip()


def _clean_lines(value: str) -> list[str]:
    return [line.strip() for line in _clean_text(value).splitlines() if line.strip()]


def _lines_to_bullets(value: str) -> list[str]:
    raw = _clean_text(value).strip()
    if raw.startswith("[") and raw.endswith("]"):
        try:
            parsed = ast.literal_eval(raw)
        except Exception:
            parsed = None
        if isinstance(parsed, list):
            bullets = []
            for item in parsed:
                text = _clean_text(str(item))
                if text:
                    bullets.append(text)
            if bullets:
                return bullets
    bullets: list[str] = []
    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("-"):
            line = line[1:].strip()
        bullets.append(_clean_text(line))
    return bullets


def _read_optional_text(path: Path) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def _parse_contact_links() -> dict[str, str]:
    text = _read_optional_text(CONTACT_LINKS_PATH)
    fields: dict[str, str] = {}
    for raw_line in text.splitlines():
        if ":" not in raw_line:
            continue
        key, value = raw_line.split(":", 1)
        normalized_key = key.strip().lstrip("-").strip().lower().replace(" ", "_").replace("-", "_")
        fields[normalized_key] = value.strip()
    return fields


def _parse_experience_projects() -> tuple[list[dict], list[dict]]:
    text = _read_optional_text(EXPERIENCE_PROJECTS_PATH)
    experiences: list[dict] = []
    projects: list[dict] = []
    current_section = ""
    current_entry: dict | None = None
    current_subsection = ""

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if stripped == "## Experience":
            current_section = "experience"
            current_entry = None
            current_subsection = ""
            continue
        if stripped == "## Projects":
            current_section = "projects"
            current_entry = None
            current_subsection = ""
            continue
        if stripped.startswith("## "):
            current_section = ""
            current_entry = None
            current_subsection = ""
            continue
        if stripped.startswith("### "):
            current_entry = {
                "name": _clean_text(stripped.replace("### ", "", 1)),
                "title": "",
                "dates": "",
                "location": "",
                "description": "",
                "bullets": [],
                "tools": [],
                "extra": [],
            }
            current_subsection = ""
            if current_section == "experience":
                experiences.append(current_entry)
            elif current_section == "projects":
                projects.append(current_entry)
            continue
        if not current_entry or not stripped:
            continue

        if stripped.startswith("- **Title:**"):
            current_entry["title"] = _clean_text(stripped.split("**Title:**", 1)[1])
            continue
        if stripped.startswith("- **Dates:**"):
            current_entry["dates"] = _clean_text(stripped.split("**Dates:**", 1)[1])
            continue
        if stripped.startswith("- **Location:**"):
            current_entry["location"] = _clean_text(stripped.split("**Location:**", 1)[1])
            continue
        if stripped.startswith("- **Short description:**") or stripped.startswith("- **What it does:**") or stripped.startswith("- **Your role:**"):
            parts = stripped.split(":", 1)
            if len(parts) == 2:
                current_entry["description"] = f"{current_entry['description']} {_clean_text(parts[1])}".strip()
            current_subsection = "description"
            continue
        if stripped.startswith("- **Strongest impact bullets**"):
            current_subsection = "bullets"
            continue
        if stripped.startswith("- **Technical stack**") or stripped.startswith("- **Tools / stack**"):
            current_subsection = "tools"
            continue
        if stripped.startswith("- **Measurable outcome if any**"):
            current_subsection = "extra"
            continue
        if stripped.startswith("**Tech stack:**"):
            tool_text = stripped.split(":", 1)[1].replace("**", "")
            current_entry["tools"].extend(_clean_text(part) for part in tool_text.split(",") if part.strip())
            continue
        if stripped.startswith("- "):
            content = _clean_text(stripped[2:])
            if not content:
                continue
            if current_subsection == "tools":
                current_entry["tools"].append(content)
            elif current_subsection == "extra":
                current_entry["extra"].append(content)
            elif current_subsection == "bullets":
                current_entry["bullets"].append(content)
            elif current_section == "projects":
                current_entry["bullets"].append(content)
            else:
                current_entry["extra"].append(content)
            continue
        if current_subsection == "description":
            current_entry["description"] = f"{current_entry['description']} {_clean_text(stripped)}".strip()

    return experiences, projects


def _template_contact_line() -> str:
    contact = _parse_contact_links()
    parts: list[str] = []
    parts.append(contact.get("email", "") or "Email")
    parts.append(contact.get("phone", "") or "Phone")
    if contact.get("linkedin", ""):
        parts.append("LinkedIn")
    if contact.get("github", ""):
        parts.append("GitHub")
    if contact.get("huggingface", ""):
        parts.append("HuggingFace")
    if contact.get("portfolio", ""):
        parts.append(contact.get("website_label_override", "") or "Portfolio")
    return " | ".join(parts)


def _template_contact_links_html() -> str:
    contact = _parse_contact_links()
    items: list[str] = []
    email = contact.get("email", "")
    phone = contact.get("phone", "")
    items.append(f'<a href="mailto:{html.escape(email)}">{html.escape(email)}</a>' if email else "Email")
    items.append(html.escape(phone) if phone else "Phone")
    for label, key in (("LinkedIn", "linkedin"), ("GitHub", "github"), ("HuggingFace", "huggingface")):
        url = contact.get(key, "")
        if url:
            items.append(f'<a href="{html.escape(url)}">{label}</a>')
    portfolio = contact.get("portfolio", "")
    if portfolio:
        label = contact.get("website_label_override", "") or "Portfolio"
        items.append(f'<a href="{html.escape(portfolio)}">{html.escape(label)}</a>')
    return " | ".join(items)


def _template_education() -> list[dict]:
    return [
        {
            "degree": "Master of Engineering in Machine Learning",
            "school": "University of Cincinnati",
            "dates": "Aug 2022 - Aug 2023",
            "details": "Relevant Courses: Advanced Machine Learning, Distributed Computing, Intelligent Systems, Artificial Intelligence",
        },
        {
            "degree": "Bachelor of Engineering in Information Technology",
            "school": "University of Pune",
            "dates": "Jun 2017 - Jun 2021",
            "details": "Relevant Courses: Big Data Technologies, Database Management, Distributed Computing, Artificial Intelligence",
        },
    ]


def _template_certifications() -> list[str]:
    return [
        "Azure ML AI-900",
        "AWS Certified Machine Learning",
    ]


def _template_publications() -> list[str]:
    return [
        "Springer Professional - Stock Price Prediction using LSTMs",
        "EasyChair - Stock Price Prediction using Attention and Convolution Layers",
    ]


def _extract_focus_names(job: dict) -> list[str]:
    text = " ".join(
        [
            str(job.get("selected_experience_evidence", "") or ""),
            str(job.get("tailored_resume_notes", "") or ""),
            str(job.get("fit_summary", "") or ""),
        ]
    ).lower()
    candidates = [
        "medpace",
        "fantail consulting and technologies",
        "krushiark naturals",
        "t-sql to snowflake migration accelerator",
        "governed chatbot / retrieval with controlled data exposure",
        "open-source llm performance optimization",
        "distributed etl / elt pipeline acceleration",
        "document tagging and search retrieval system",
    ]
    return [candidate for candidate in candidates if candidate in text]


def _prioritize_experiences(experiences: list[dict], focus_names: list[str]) -> list[dict]:
    def _date_score(raw: str) -> tuple[int, int]:
        cleaned = _clean_resume_date(raw).lower()
        months = {
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
            "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
        }
        end_score = (0, 0)
        parts = [part.strip() for part in cleaned.split("-") if part.strip()]
        tail = parts[-1] if parts else cleaned
        if "present" in tail:
            return (9999, 12)
        month_value = 0
        year_value = 0
        year_match = re.search(r"(20\d{2}|19\d{2})", tail)
        if year_match:
            year_value = int(year_match.group(1))
        for prefix, month in months.items():
            if prefix in tail[:3].lower() or prefix in tail.lower():
                month_value = month
                break
        return (year_value, month_value)

    def rank(item: dict) -> tuple[tuple[int, int], int, str]:
        name = str(item.get("name", "")).lower()
        title = str(item.get("title", "")).lower()
        score = 0
        for index, focus in enumerate(focus_names):
            if focus in name:
                score += 30 - index
        if "data engineer" in title or "data platform" in title or "ai-enabled" in title:
            score += 20
        if "machine learning engineer" in title:
            score += 10
        return (_date_score(str(item.get("dates", ""))), score, name)

    return sorted(experiences, key=rank, reverse=True)


def _prioritize_projects(projects: list[dict], focus_names: list[str]) -> list[dict]:
    def rank(item: dict) -> tuple[int, str]:
        name = str(item.get("name", "")).lower()
        score = 0
        for index, focus in enumerate(focus_names):
            if focus in name:
                score += 30 - index
        if "snowflake" in name or "retrieval" in name or "etl" in name:
            score += 8
        return (score, name)

    return sorted(projects, key=rank, reverse=True)


def _split_tailored_bullets(job: dict) -> list[str]:
    return _lines_to_bullets(str(job.get("tailored_bullets", "") or ""))


def _clean_resume_date(value: str) -> str:
    cleaned = _clean_text(value)
    if "Present in original resume; likely ended before joining Medpace" in cleaned:
        return "May 2023 - 2025"
    cleaned = cleaned.replace("Not explicitly confirmed", "").strip()
    return cleaned


def _clean_resume_location(value: str) -> str:
    cleaned = _clean_text(value)
    replacements = {
        "United States / remote not explicitly confirmed": "United States",
        "Not explicitly confirmed": "",
    }
    for bad, good in replacements.items():
        cleaned = cleaned.replace(bad, good).strip()
    return cleaned


def _canonical_bullet(value: str) -> str:
    cleaned = _clean_text(value).lower().replace("/", " ")
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned)
    return " ".join(cleaned.split())


def _is_near_duplicate_bullet(value: str, seen: list[str]) -> bool:
    canonical = _canonical_bullet(value)
    canonical_words = canonical.split()
    for prior in seen:
        prior_canonical = _canonical_bullet(prior)
        if canonical == prior_canonical:
            return True
        if canonical in prior_canonical or prior_canonical in canonical:
            return True
        prior_words = prior_canonical.split()
        if canonical_words and prior_words:
            overlap = len(set(canonical_words) & set(prior_words))
            union = len(set(canonical_words) | set(prior_words))
            if union and (overlap / union) >= 0.8:
                return True
        if difflib.SequenceMatcher(None, canonical, prior_canonical).ratio() >= 0.88:
            return True
    return False


def _emphasize_keywords_html(value: str) -> str:
    cleaned = _clean_text(value)
    keywords = [
        "data quality",
        "T-SQL",
        "Snowflake",
        "dbt",
        "Python",
        "SQL",
        "Spark",
        "Databricks",
        "ETL",
        "ELT",
        "LLM",
        "metadata",
        "lineage",
        "Fivetran",
        "retrieval",
        "NLP",
    ]
    placeholders: dict[str, str] = {}
    marked = cleaned
    for index, keyword in enumerate(sorted(keywords, key=len, reverse=True)):
        token = f"@@KW{index}@@"
        pattern = re.compile(rf"(?<![A-Za-z0-9])({re.escape(keyword)})(?![A-Za-z0-9])", re.IGNORECASE)

        def replacer(match: re.Match[str]) -> str:
            placeholders[token] = match.group(1)
            return token

        marked = pattern.sub(replacer, marked)

    escaped = html.escape(marked)
    for token, original in placeholders.items():
        escaped = escaped.replace(token, f"<strong>{html.escape(original)}</strong>")
    return escaped


def _build_resume_experience_entries(job: dict) -> list[dict]:
    experiences, _ = _parse_experience_projects()
    focus_names = _extract_focus_names(job)
    prioritized = _prioritize_experiences(experiences, focus_names)
    entries: list[dict] = []

    for index, exp in enumerate(prioritized[:4]):
        bullets = list(exp.get("bullets", []))
        bullets = bullets[:4] if index == 0 else bullets[:3]
        deduped_bullets: list[str] = []
        for bullet in bullets:
            cleaned_bullet = _clean_text(bullet)
            if cleaned_bullet and not _is_near_duplicate_bullet(cleaned_bullet, deduped_bullets):
                deduped_bullets.append(cleaned_bullet)
        entries.append(
            {
                "company": _clean_text(str(exp.get("name", ""))),
                "title": _clean_text(str(exp.get("title", ""))),
                "dates": _clean_resume_date(str(exp.get("dates", ""))),
                "location": _clean_resume_location(str(exp.get("location", ""))),
                "bullets": deduped_bullets,
            }
        )
    return entries


def _build_resume_projects(job: dict) -> list[dict]:
    _, projects = _parse_experience_projects()
    focus_names = _extract_focus_names(job)
    prioritized = _prioritize_projects(projects, focus_names)
    selected: list[dict] = []
    for project in prioritized[:2]:
        bullets = [
            _clean_text(item)
            for item in project.get("bullets", [])
            if _clean_text(item) and not _clean_text(item).endswith(":")
        ]
        extra = [_clean_text(item) for item in project.get("extra", []) if _clean_text(item)]
        selected.append(
            {
                "name": _clean_text(str(project.get("name", ""))),
                "details": bullets[:3] + extra[:1],
                "tools": [_clean_text(item) for item in project.get("tools", []) if _clean_text(item)][:6],
            }
        )
    return selected


def _skill_categories(profile: dict) -> dict[str, list[str]]:
    skills = list(profile.get("skills", []))
    categories = {
        "Programming": ["Python", "SQL", "Node.js"],
        "Data & AI": [
            "Snowflake",
            "dbt",
            "dbt Cloud",
            "Spark",
            "Databricks",
            "ETL",
            "ELT",
            "Data Pipelines",
            "Data Modeling",
            "Machine Learning Systems",
            "LLM Integration",
            "Search",
            "Retrieval",
            "NLP",
            "Forecasting",
            "Recommender Systems",
        ],
        "Platforms & MLOps": [
            "Snowpark",
            "Prefect",
            "Fivetran",
            "Metadata",
            "Lineage",
            "Data Quality",
            "Governed Data Access",
            "T-SQL Migration",
            "Azure ML",
            "AWS SageMaker",
            "MLFlow",
            "TensorFlow",
            "PyTorch",
            "Hugging Face",
        ],
    }
    return {label: [item for item in items if item in skills] for label, items in categories.items()}


def _render_markdown(job: dict, profile: dict) -> str:
    summary = _clean_text(str(job.get("tailored_summary", "")).strip())
    experience_entries = _build_resume_experience_entries(job)
    project_entries = _build_resume_projects(job)
    education_entries = _template_education()
    skill_categories = _skill_categories(profile)
    certifications = _template_certifications()
    publications = _template_publications()

    markdown_lines = [
        "# Aashay Chaudhari",
        "",
        _template_contact_line(),
        "",
        "## Professional Summary",
        summary or "Tailored summary not generated yet.",
        "",
        "## Education",
    ]
    for entry in education_entries:
        markdown_lines.extend(
            [
                f"**{entry['degree']}** - {entry['school']} | {entry['dates']}",
                entry["details"],
                "",
            ]
        )
    markdown_lines.append("## Work Experience")
    for entry in experience_entries:
        markdown_lines.append(f"**{entry['title']}** - {entry['company']} | {entry['dates']}")
        if entry["location"]:
            markdown_lines.append(entry["location"])
        markdown_lines.extend(f"- {bullet}" for bullet in entry["bullets"])
        markdown_lines.append("")
    markdown_lines.append("## Selected Projects")
    for project in project_entries:
        markdown_lines.append(f"**{project['name']}**")
        markdown_lines.extend(f"- {detail}" for detail in project["details"])
        if project["tools"]:
            markdown_lines.append(f"Tech stack: {', '.join(project['tools'])}")
        markdown_lines.append("")
    markdown_lines.append("## Technical Skills")
    for label, items in skill_categories.items():
        markdown_lines.append(f"- **{label}:** {', '.join(items) or 'Not set'}")
    markdown_lines.extend(["", "## Certifications"])
    markdown_lines.extend(f"- {item}" for item in certifications)
    markdown_lines.extend(["", "## Publications"])
    markdown_lines.extend(f"- {item}" for item in publications)
    markdown_lines.extend([""])
    return "\n".join(markdown_lines)


def _render_html(job: dict, profile: dict) -> str:
    summary = html.escape(_clean_text(str(job.get("tailored_summary", "")).strip() or "Not generated yet."))
    experience_entries = _build_resume_experience_entries(job)
    project_entries = _build_resume_projects(job)
    education_entries = _template_education()
    skill_categories = _skill_categories(profile)
    certifications = _template_certifications()
    publications = _template_publications()

    def li_block(items: list[str]) -> str:
        if not items:
            return "<li>Not generated yet.</li>"
        return "".join(f"<li>{_emphasize_keywords_html(item)}</li>" for item in items)

    education_block = "".join(
        f"""
        <div class="edu-item">
          <div class="item-head">
            <div class="item-title">{html.escape(entry['degree'])}</div>
            <div class="item-dates">{html.escape(entry['dates'])}</div>
          </div>
          <div class="item-sub">{html.escape(entry['school'])}</div>
          <div class="item-detail">{html.escape(entry['details'])}</div>
        </div>
        """
        for entry in education_entries
    )
    experience_block = "".join(
        f"""
        <div class="exp-item">
          <div class="item-head">
            <div class="item-title">{html.escape(entry['title'])} - {html.escape(entry['company'])}</div>
            <div class="item-dates">{html.escape(entry['dates'])}</div>
          </div>
          {f'<div class="item-sub">{html.escape(entry["location"])}</div>' if entry.get("location") else ''}
          <ul>{li_block(entry.get('bullets', []))}</ul>
        </div>
        """
        for entry in experience_entries
    )
    project_block = "".join(
        f"""
        <div class="project-item">
          <div class="item-title">{html.escape(project['name'])}</div>
          <ul>{li_block(project.get('details', []))}</ul>
          {f'<div class="item-detail"><strong>Tech stack:</strong> {html.escape(", ".join(project["tools"]))}</div>' if project.get("tools") else ''}
        </div>
        """
        for project in project_entries
    )
    skills_block = "".join(
        f"<p><strong>{html.escape(label)}:</strong> {html.escape(', '.join(items) or 'Not set')}</p>"
        for label, items in skill_categories.items()
    )
    certification_block = "".join(f"<li>{html.escape(item)}</li>" for item in certifications)
    publication_block = "".join(f"<li>{html.escape(item)}</li>" for item in publications)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Aashay Chaudhari Resume</title>
  <style>
    body {{
      font-family: "Aptos", "Segoe UI", Arial, Helvetica, sans-serif;
      margin: 0;
      background: #ffffff;
      color: #111111;
    }}
    .page {{
      max-width: 860px;
      margin: 0 auto;
      background: #ffffff;
      padding: 28px 40px 34px;
    }}
    .header {{
      text-align: center;
      margin-bottom: 18px;
    }}
    h1 {{
      font-family: Georgia, "Times New Roman", serif;
      font-size: 28px;
      margin: 0 0 6px;
      letter-spacing: 0.01em;
    }}
    .contact {{
      font-size: 13px;
      color: #333333;
    }}
    .contact a {{
      color: #222222;
      text-decoration: none;
      font-weight: 600;
    }}
    .section {{
      margin-top: 18px;
    }}
    h2 {{
      margin-top: 0;
      margin-bottom: 10px;
      font-size: 14px;
      font-weight: 800;
      text-transform: uppercase;
      border-bottom: 1px solid #222222;
      padding-bottom: 5px;
      letter-spacing: 0.08em;
    }}
    p, li {{
      font-size: 13px;
      line-height: 1.45;
    }}
    ul {{
      margin: 6px 0 0 18px;
      padding: 0;
    }}
    .item-head {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: baseline;
    }}
    .item-title {{
      font-weight: 700;
      font-size: 13px;
    }}
    .item-dates {{
      font-size: 12px;
      white-space: nowrap;
    }}
    .item-sub, .item-detail {{
      font-size: 12px;
      color: #444444;
      margin-top: 2px;
    }}
    .exp-item, .edu-item, .project-item {{
      margin-bottom: 10px;
    }}
    .target-note {{
      display: none;
    }}
  </style>
</head>
<body>
  <div class="page">
    <header class="header">
      <h1>Aashay Chaudhari</h1>
      <div class="contact">{_template_contact_links_html()}</div>
    </header>

    <section class="section">
      <h2>Professional Summary</h2>
      <p>{_emphasize_keywords_html(summary)}</p>
    </section>

    <section class="section">
      <h2>Education</h2>
      {education_block}
    </section>

    <section class="section">
      <h2>Work Experience</h2>
      {experience_block}
    </section>

    <section class="section">
      <h2>Selected Projects</h2>
      {project_block}
    </section>

    <section class="section">
      <h2>Technical Skills</h2>
      {skills_block}
    </section>

    <section class="section">
      <h2>Certifications</h2>
      <ul>{certification_block}</ul>
    </section>

    <section class="section">
      <h2>Publications</h2>
      <ul>{publication_block}</ul>
    </section>
  </div>
</body>
</html>
"""


def _find_browser() -> str | None:
    env_path = os.getenv("JOB_COPILOT_PDF_BROWSER_PATH", "").strip()
    candidates = [env_path] if env_path else []
    candidates.extend(
        [
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
    )
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def _try_export_pdf(html_path: Path, pdf_path: Path) -> bool:
    browser = _find_browser()
    if not browser:
        return False
    file_url = html_path.resolve().as_uri()
    command = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--allow-file-access-from-files",
        f"--print-to-pdf={pdf_path}",
        file_url,
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=120)
    except Exception:
        return False
    return pdf_path.exists()


def generate_resume_artifacts(job: dict, profile: dict) -> dict[str, str]:
    if not str(job.get("tailored_summary", "")).strip() and not str(job.get("tailored_bullets", "")).strip():
        raise ResumeArtifactError("Run AI resume tailoring first so the artifact has real content.")

    company_slug = _slugify(str(job.get("company", "")))
    title_slug = _slugify(str(job.get("title", "")))
    artifact_dir = ARTIFACTS_DIR / "resumes" / f"job_{job.get('id', 'unknown')}_{company_slug}_{title_slug}"
    artifact_dir.mkdir(parents=True, exist_ok=True)

    markdown_path = artifact_dir / "tailored_resume.md"
    html_path = artifact_dir / "tailored_resume.html"
    pdf_path = artifact_dir / "tailored_resume.pdf"

    markdown_path.write_text(_render_markdown(job, profile), encoding="utf-8")
    html_path.write_text(_render_html(job, profile), encoding="utf-8")

    pdf_generated = _try_export_pdf(html_path, pdf_path)

    return {
        "resume_markdown_path": str(markdown_path),
        "resume_html_path": str(html_path),
        "resume_pdf_path": str(pdf_path) if pdf_generated else "",
    }
