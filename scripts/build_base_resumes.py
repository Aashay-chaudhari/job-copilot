"""Build PDF versions of the three base resumes via headless Edge.

Usage: python scripts/build_base_resumes.py
"""

import subprocess
import sys
from pathlib import Path

RESUME_DIR = Path(__file__).resolve().parent.parent / "artifacts" / "resumes" / "base_resumes"

# Check for pdflatex first
import shutil
pdflatex = shutil.which("pdflatex")

RESUMES = ["data_engineer", "ai_engineer", "analyst"]


def build_with_latex(tex_path: Path) -> bool:
    if not pdflatex:
        return False
    try:
        result = subprocess.run(
            [pdflatex, "-interaction=nonstopmode", "-halt-on-error",
             f"-output-directory={tex_path.parent}", str(tex_path)],
            check=True, capture_output=True, text=True, timeout=60,
            cwd=str(tex_path.parent),
        )
        pdf = tex_path.with_suffix(".pdf")
        if pdf.exists():
            print(f"  [LaTeX] {pdf.name} ({pdf.stat().st_size:,} bytes)")
            return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        print(f"  [LaTeX] Failed: {e}")
    return False


def tex_to_html(tex_path: Path) -> Path:
    """Convert LaTeX to simple HTML for browser-based PDF generation."""
    tex = tex_path.read_text(encoding="utf-8")

    # Extract content between \begin{document} and \end{document}
    start = tex.find(r"\begin{document}")
    end = tex.find(r"\end{document}")
    if start < 0 or end < 0:
        raise ValueError("Could not find document body")
    body = tex[start + len(r"\begin{document}"):end].strip()

    import html as html_mod
    import re

    def escape(s):
        return html_mod.escape(s)

    # Process LaTeX to HTML
    lines = body.split("\n")
    html_lines = []
    in_itemize = False
    in_center = False

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("%"):
            continue

        # Centers
        if stripped == r"\begin{center}":
            in_center = True
            html_lines.append('<div style="text-align:center">')
            continue
        if stripped == r"\end{center}":
            in_center = False
            html_lines.append("</div>")
            continue

        # Itemize
        if stripped == r"\begin{itemize}":
            in_itemize = True
            html_lines.append("<ul>")
            continue
        if stripped == r"\end{itemize}":
            in_itemize = False
            html_lines.append("</ul>")
            continue

        # Section
        m = re.match(r"\\section\{(.+?)\}", stripped)
        if m:
            title = m.group(1)
            html_lines.append(f'<h2>{escape(title)}</h2>')
            continue

        # Process inline LaTeX commands
        processed = stripped
        # Remove \hfill and replace with right-aligned span
        if r"\hfill" in processed:
            parts = processed.split(r"\hfill", 1)
            left = parts[0].strip()
            right = parts[1].strip()
            # Process both parts
            left = _process_inline(left)
            right = _process_inline(right)
            if in_itemize:
                html_lines.append(f"<li>{left} <span style='float:right'>{right}</span></li>")
            else:
                html_lines.append(f"<div style='display:flex;justify-content:space-between'><span>{left}</span><span>{right}</span></div>")
            continue

        processed = _process_inline(processed)

        if in_itemize and stripped.startswith(r"\item"):
            item_text = processed.replace("\\item", "").strip()
            html_lines.append(f"<li>{item_text}</li>")
        elif processed.strip():
            tag = "p" if not in_center else "div"
            html_lines.append(f"<{tag}>{processed}</{tag}>")

    body_html = "\n".join(html_lines)

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Resume</title>
<style>
  @page {{ margin: 0.45in; size: letter; }}
  body {{
    font-family: "Segoe UI", Arial, Helvetica, sans-serif;
    font-size: 10pt;
    line-height: 1.35;
    color: #111;
    margin: 0;
    padding: 0.45in;
    max-width: 8.5in;
  }}
  h1 {{
    font-size: 22pt;
    margin: 0 0 4px;
    text-align: center;
  }}
  h2 {{
    font-size: 11pt;
    text-transform: uppercase;
    border-bottom: 1px solid #222;
    padding-bottom: 3px;
    margin: 10px 0 5px;
    letter-spacing: 0.08em;
  }}
  p, li {{ font-size: 10pt; margin: 1px 0; }}
  ul {{ margin: 3px 0 3px 18px; padding: 0; }}
  li {{ margin-bottom: 1px; }}
  a {{ color: #111; text-decoration: none; }}
  .contact {{ font-size: 9pt; color: #333; text-align: center; }}
  strong {{ font-weight: 700; }}
  em {{ font-style: italic; }}
</style>
</head>
<body>
{body_html}
</body>
</html>"""

    html_path = tex_path.with_suffix(".html")
    html_path.write_text(html_content, encoding="utf-8")
    return html_path


def _process_inline(text):
    """Convert inline LaTeX commands to HTML."""
    import re
    import html as html_mod

    # Handle href
    text = re.sub(r"\\href\{(.+?)\}\{(.+?)\}", r'<a href="\1">\2</a>', text)
    # Bold
    text = re.sub(r"\\textbf\{(.+?)\}", r"<strong>\1</strong>", text)
    # Italic
    text = re.sub(r"\\textit\{(.+?)\}", r"<em>\1</em>", text)
    text = re.sub(r"\\emph\{(.+?)\}", r"<em>\1</em>", text)
    # Size commands
    text = re.sub(r"\{\\LARGE\\textbf\{(.+?)\}\}", r"<h1>\1</h1>", text)
    text = re.sub(r"\{\\LARGE (.+?)\}", r"<h1>\1</h1>", text)
    text = re.sub(r"\{\\small\s*", "", text)
    # Remove remaining LaTeX noise
    text = text.replace(r"\\", "<br>")
    text = text.replace("$|$", " | ")
    text = text.replace(r"\%", "%")
    text = text.replace(r"\&", "&amp;")
    text = text.replace(r"\#", "#")
    text = text.replace(r"\_", "_")
    text = text.replace(r"\$", "$")
    text = re.sub(r"\\[a-zA-Z]+\{(.+?)\}", r"\1", text)  # Catch remaining commands
    text = re.sub(r"\\[a-zA-Z]+", "", text)  # Remove bare commands
    text = text.replace("{", "").replace("}", "")
    # Clean up
    text = re.sub(r"\s+", " ", text).strip()
    return text


def build_with_browser(html_path: Path) -> bool:
    browser_paths = [
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    browser = None
    for p in browser_paths:
        if Path(p).exists():
            browser = p
            break
    if not browser:
        return False

    pdf_path = html_path.with_suffix(".pdf")
    file_url = html_path.resolve().as_uri()
    cmd = [
        browser, "--headless=new", "--disable-gpu",
        "--allow-file-access-from-files",
        f"--print-to-pdf={pdf_path}",
        file_url,
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=30)
    except Exception as e:
        print(f"  [Browser] PDF failed: {e}")
        return False

    if pdf_path.exists():
        print(f"  [Browser] {pdf_path.name} ({pdf_path.stat().st_size:,} bytes)")
        return True
    return False


def main():
    print(f"Building resumes in: {RESUME_DIR}")
    print(f"LaTeX engine: {pdflatex or 'not found'}")
    print()

    for name in RESUMES:
        tex_path = RESUME_DIR / f"{name}.tex"
        if not tex_path.exists():
            print(f"SKIP: {tex_path.name} not found")
            continue

        print(f"Building: {name}")

        # Try LaTeX first
        if build_with_latex(tex_path):
            continue

        # Fallback: convert to HTML and use browser
        try:
            html_path = tex_to_html(tex_path)
            print(f"  [HTML] {html_path.name}")
            if build_with_browser(html_path):
                continue
            print(f"  [WARN] PDF generation failed for {name}")
        except Exception as e:
            print(f"  [ERROR] {e}")

    print()
    print("Done. Files in:", RESUME_DIR)
    for f in sorted(RESUME_DIR.iterdir()):
        print(f"  {f.name} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
