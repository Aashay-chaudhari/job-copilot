"""ATS-friendly one-page LaTeX resume generator.

Produces a .tex file and compiles to PDF via pdflatex (or xelatex/lualatex).
Falls back to headless-browser HTML→PDF if no LaTeX engine is found.
"""

from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from job_copilot.config import ARTIFACTS_DIR, CONTACT_LINKS_PATH, EXPERIENCE_PROJECTS_PATH
from job_copilot.services.resume_artifacts import (
    ResumeArtifactError,
    _build_resume_experience_entries,
    _build_resume_projects,
    _clean_text,
    _find_browser,
    _parse_contact_links,
    _skill_categories,
    _template_certifications,
    _template_education,
    _template_publications,
)


def _escape_latex(text: str) -> str:
    """Escape special LaTeX characters."""
    cleaned = _clean_text(text)
    replacements = [
        ("\\", "\\textbackslash{}"),
        ("&", "\\&"),
        ("%", "\\%"),
        ("$", "\\$"),
        ("#", "\\#"),
        ("_", "\\_"),
        ("{", "\\{"),
        ("}", "\\}"),
        ("~", "\\textasciitilde{}"),
        ("^", "\\textasciicircum{}"),
    ]
    for old, new in replacements:
        cleaned = cleaned.replace(old, new)
    return cleaned


def _slugify(value: str) -> str:
    lowered = value.lower().strip()
    lowered = re.sub(r"[^a-z0-9]+", "-", lowered)
    return lowered.strip("-") or "job"


def _build_latex(job: dict, profile: dict) -> str:
    """Build a complete ATS-friendly LaTeX resume document."""
    contact = _parse_contact_links()
    summary = _escape_latex(str(job.get("tailored_summary", "")).strip() or "Summary not generated yet.")
    experience_entries = _build_resume_experience_entries(job)
    project_entries = _build_resume_projects(job)
    education_entries = _template_education()
    skill_categories = _skill_categories(profile)
    certifications = _template_certifications()
    publications = _template_publications()

    # Contact line
    name = _escape_latex(contact.get("full_name", "") or "Aashay Chaudhari")
    email = contact.get("email", "")
    phone = contact.get("phone", "")
    linkedin = contact.get("linkedin", "")
    github = contact.get("github", "")

    contact_parts: list[str] = []
    if email:
        contact_parts.append(f"\\href{{mailto:{email}}}{{{_escape_latex(email)}}}")
    if phone:
        contact_parts.append(_escape_latex(phone))
    if linkedin:
        # Extract display name from URL
        display = linkedin.rstrip("/").rsplit("/", 1)[-1]
        contact_parts.append(f"\\href{{{linkedin}}}{{LinkedIn/{_escape_latex(display)}}}")
    if github:
        display = github.rstrip("/").rsplit("/", 1)[-1]
        contact_parts.append(f"\\href{{{github}}}{{GitHub/{_escape_latex(display)}}}")

    contact_line = " $|$ ".join(contact_parts)

    # Education
    edu_lines: list[str] = []
    for entry in education_entries:
        edu_lines.append(
            f"\\textbf{{{_escape_latex(entry['degree'])}}} -- {_escape_latex(entry['school'])} "
            f"\\hfill {_escape_latex(entry['dates'])}\\\\\n"
            f"\\textit{{{_escape_latex(entry['details'])}}}"
        )

    # Experience
    exp_lines: list[str] = []
    for entry in experience_entries:
        bullets = "\n".join(f"  \\item {_escape_latex(b)}" for b in entry["bullets"])
        location_part = f" -- {_escape_latex(entry['location'])}" if entry.get("location") else ""
        exp_lines.append(
            f"\\textbf{{{_escape_latex(entry['title'])}}} -- "
            f"{_escape_latex(entry['company'])}{location_part} "
            f"\\hfill {_escape_latex(entry['dates'])}\n"
            f"\\begin{{itemize}}\n{bullets}\n\\end{{itemize}}"
        )

    # Projects
    proj_lines: list[str] = []
    for project in project_entries:
        details = "\n".join(f"  \\item {_escape_latex(d)}" for d in project.get("details", []))
        tools = project.get("tools", [])
        tool_line = ""
        if tools:
            tool_line = f"\n  \\item \\textit{{Tech: {_escape_latex(', '.join(tools))}}}"
        proj_lines.append(
            f"\\textbf{{{_escape_latex(project['name'])}}}\n"
            f"\\begin{{itemize}}\n{details}{tool_line}\n\\end{{itemize}}"
        )

    # Skills
    skill_lines: list[str] = []
    for label, items in skill_categories.items():
        if items:
            skill_lines.append(f"\\textbf{{{_escape_latex(label)}:}} {_escape_latex(', '.join(items))}")

    # Certifications and publications
    cert_text = " $|$ ".join(_escape_latex(c) for c in certifications)
    pub_items = "\n".join(f"  \\item {_escape_latex(p)}" for p in publications)

    return rf"""\documentclass[10pt,letterpaper]{{article}}

% ATS-friendly: no columns, no tables for content, standard fonts, simple structure
\usepackage[utf8]{{inputenc}}
\usepackage[T1]{{fontenc}}
\usepackage{{lmodern}}
\usepackage[margin=0.5in]{{geometry}}
\usepackage{{enumitem}}
\usepackage{{titlesec}}
\usepackage[hidelinks]{{hyperref}}
\usepackage{{xcolor}}

% Tight spacing for one-page fit
\pagestyle{{empty}}
\setlength{{\parindent}}{{0pt}}
\setlength{{\parskip}}{{0pt}}
\setlist[itemize]{{nosep, left=0pt .. 1.5em, topsep=2pt, parsep=0pt, itemsep=1pt}}

% Section formatting
\titleformat{{\section}}{{\large\bfseries\uppercase}}{{}}{{0pt}}{{}}[\titlerule]
\titlespacing*{{\section}}{{0pt}}{{8pt}}{{4pt}}

\begin{{document}}

% ---------- HEADER ----------
\begin{{center}}
  {{\LARGE\textbf{{{name}}}}}\\[4pt]
  {{\small {contact_line}}}
\end{{center}}

% ---------- SUMMARY ----------
\section{{Professional Summary}}
{summary}

% ---------- EDUCATION ----------
\section{{Education}}
{chr(10).join(f"{e}\\\\[4pt]" for e in edu_lines)}

% ---------- EXPERIENCE ----------
\section{{Work Experience}}
{chr(10).join(exp_lines)}

% ---------- PROJECTS ----------
\section{{Selected Projects}}
{chr(10).join(proj_lines)}

% ---------- SKILLS ----------
\section{{Technical Skills}}
{chr(10).join(f"{s}\\\\" for s in skill_lines)}

% ---------- CERTIFICATIONS ----------
\section{{Certifications}}
{cert_text}

% ---------- PUBLICATIONS ----------
\section{{Publications}}
\begin{{itemize}}
{pub_items}
\end{{itemize}}

\end{{document}}
"""


def _find_latex_engine() -> str | None:
    """Find an available LaTeX engine on the system."""
    for engine in ("pdflatex", "xelatex", "lualatex", "tectonic"):
        path = shutil.which(engine)
        if path:
            return path
    # Check common Windows install locations
    common_paths = [
        r"C:\texlive\2024\bin\windows\pdflatex.exe",
        r"C:\texlive\2025\bin\windows\pdflatex.exe",
        r"C:\texlive\2026\bin\windows\pdflatex.exe",
        r"C:\Program Files\MiKTeX\miktex\bin\x64\pdflatex.exe",
        r"C:\Users\{}\AppData\Local\Programs\MiKTeX\miktex\bin\x64\pdflatex.exe".format(
            os.getenv("USERNAME", "")
        ),
    ]
    for candidate in common_paths:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def _compile_latex(tex_path: Path, output_dir: Path) -> Path | None:
    """Compile .tex to .pdf using available LaTeX engine."""
    engine = _find_latex_engine()
    if not engine:
        return None

    engine_name = Path(engine).stem.lower()
    if engine_name == "tectonic":
        cmd = [engine, str(tex_path), "--outdir", str(output_dir)]
    else:
        cmd = [
            engine,
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-output-directory={output_dir}",
            str(tex_path),
        ]

    try:
        subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
            cwd=str(output_dir),
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        return None

    pdf_path = output_dir / tex_path.with_suffix(".pdf").name
    return pdf_path if pdf_path.exists() else None


def _fallback_html_to_pdf(job: dict, profile: dict, output_dir: Path) -> Path | None:
    """Fall back to headless browser HTML→PDF if no LaTeX engine."""
    from job_copilot.services.resume_artifacts import _render_html

    browser = _find_browser()
    if not browser:
        return None

    html_path = output_dir / "tailored_resume.html"
    pdf_path = output_dir / "tailored_resume.pdf"
    html_path.write_text(_render_html(job, profile), encoding="utf-8")

    file_url = html_path.resolve().as_uri()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--allow-file-access-from-files",
        f"--print-to-pdf={pdf_path}",
        file_url,
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120)
    except Exception:
        return None

    return pdf_path if pdf_path.exists() else None


def generate_latex_resume(job: dict, profile: dict, artifact_tag: str = "") -> dict[str, str]:
    """Generate an ATS-friendly LaTeX resume and compile to PDF.

    Returns dict with keys: resume_tex_path, resume_pdf_path, resume_method.
    """
    if not str(job.get("tailored_summary", "")).strip() and not str(job.get("tailored_bullets", "")).strip():
        raise ResumeArtifactError("Run AI resume tailoring first so the artifact has real content.")

    company_slug = _slugify(str(job.get("company", "") or "adhoc"))
    title_slug = _slugify(str(job.get("title", "") or "resume"))
    tag = f"_{artifact_tag}" if artifact_tag else ""
    dir_name = f"job_{job.get('id', 'adhoc')}_{company_slug}_{title_slug}{tag}"
    artifact_dir = ARTIFACTS_DIR / "resumes" / dir_name
    artifact_dir.mkdir(parents=True, exist_ok=True)

    # Generate LaTeX source
    tex_content = _build_latex(job, profile)
    tex_path = artifact_dir / "tailored_resume.tex"
    tex_path.write_text(tex_content, encoding="utf-8")

    # Try to compile with LaTeX engine
    pdf_path = _compile_latex(tex_path, artifact_dir)
    method = "latex"

    if not pdf_path:
        # Fallback: headless browser from HTML
        pdf_path = _fallback_html_to_pdf(job, profile, artifact_dir)
        method = "browser" if pdf_path else "none"

    return {
        "resume_tex_path": str(tex_path),
        "resume_pdf_path": str(pdf_path) if pdf_path else "",
        "resume_method": method,
    }
