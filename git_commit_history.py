#!/usr/bin/env python3
"""
Git Commit History Collector

Collects git commit history from all git repositories in the given scan path
(defaults to the current directory) and its subdirectories, filtered by date
and optionally by author.

Usage:
    python git_commit_history.py --start-date 2026-01-01
    python git_commit_history.py --start-date 2026-01-01 --author racz --output-path ./reports
    python git_commit_history.py --start-date 2026-01-01 --scan-path C:/projects
"""

import argparse
import html
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Collect git commit history from repositories and produce TXT + HTML reports."
    )
    parser.add_argument(
        "--start-date",
        required=True,
        type=lambda s: datetime.strptime(s, "%Y-%m-%d"),
        metavar="YYYY-MM-DD",
        help="Start date for commit history (required)",
    )
    parser.add_argument(
        "--output-path",
        default=".",
        metavar="PATH",
        help="Directory to write the output files (default: current directory)",
    )
    parser.add_argument(
        "--author",
        default="racz",
        metavar="AUTHOR",
        help='Author filter for git log (default: "racz")',
    )
    parser.add_argument(
        "--scan-path",
        default=None,
        metavar="PATH",
        help="Root directory to scan for git repositories (default: current working directory)",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------

def is_git_repository(path: Path) -> bool:
    return (path / ".git").exists()


def scan_git_repos(root: Path) -> list[Path]:
    """Return all git repository root paths under (and including) root."""
    repos = []
    if is_git_repository(root):
        repos.append(root)
    for dirpath, dirnames, _ in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for d in dirnames:
            candidate = Path(dirpath) / d
            if is_git_repository(candidate):
                repos.append(candidate)
    return repos


def get_git_commits(repo_path: Path, since: datetime, author: str) -> dict:
    """
    Run git log and return:
      - txt_lines  : list[str]  plain-text formatted lines
      - html_rows  : list[dict] raw commit fields for HTML rendering
      - commit_count: int
    """
    since_str = since.strftime("%Y-%m-%d")
    git_args = [
        "git", "log",
        f"--since={since_str}",
        "--pretty=format:%h|%an|%ae|%ad|%s",
        "--date=short",
    ]
    if author:
        git_args.append(f"--author={author}")

    try:
        result = subprocess.run(
            git_args,
            cwd=repo_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        raw = result.stdout.strip()
    except Exception as exc:
        print(f"  Warning: Error processing {repo_path}: {exc}", file=sys.stderr)
        return {"txt_lines": [], "html_rows": [], "commit_count": 0}

    if not raw:
        return {"txt_lines": [], "html_rows": [], "commit_count": 0}

    repo_name = repo_path.name
    txt_lines = [
        "=" * 80,
        f"Repository: {repo_name}",
        f"Path: {repo_path}",
        "=" * 80,
    ]
    html_rows = []
    commit_count = 0

    for commit_line in raw.splitlines():
        commit_line = commit_line.strip()
        if not commit_line:
            continue
        parts = commit_line.split("|", 4)
        if len(parts) == 5:
            sha, name, email, date, message = parts
            txt_lines += [
                f"Commit:  {sha}",
                f"Author:  {name} <{email}>",
                f"Date:    {date}",
                f"Message: {message}",
                "-" * 40,
            ]
            html_rows.append({
                "sha": sha,
                "author": name,
                "email": email,
                "date": date,
                "message": message,
            })
            commit_count += 1

    txt_lines.append("")
    return {"txt_lines": txt_lines, "html_rows": html_rows, "commit_count": commit_count}


# ---------------------------------------------------------------------------
# HTML report
# ---------------------------------------------------------------------------

HTML_CSS = """
    :root {
      --bg: #0f1117;
      --surface: #1a1d27;
      --surface2: #22263a;
      --border: #2e3250;
      --accent: #6c8ef5;
      --accent2: #a78bfa;
      --text: #e2e8f0;
      --muted: #8892b0;
      --green: #4ade80;
      --sha: #f97316;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Segoe UI', system-ui, sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 2rem;
      line-height: 1.6;
    }
    header {
      border-bottom: 1px solid var(--border);
      padding-bottom: 1.5rem;
      margin-bottom: 2rem;
    }
    header h1 {
      font-size: 1.8rem;
      font-weight: 700;
      color: var(--accent);
      margin-bottom: .4rem;
    }
    header .meta { color: var(--muted); font-size: .9rem; }
    header .meta span { color: var(--text); }

    .summary-cards {
      display: flex;
      gap: 1rem;
      margin-bottom: 2.5rem;
      flex-wrap: wrap;
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1rem 1.5rem;
      min-width: 160px;
      flex: 1;
    }
    .card .label { font-size: .75rem; color: var(--muted); text-transform: uppercase; letter-spacing: .05em; }
    .card .value { font-size: 1.8rem; font-weight: 700; color: var(--accent); margin-top: .2rem; }

    .toc {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1.2rem 1.5rem;
      margin-bottom: 2.5rem;
    }
    .toc h2 { font-size: 1rem; color: var(--muted); margin-bottom: .8rem; text-transform: uppercase; letter-spacing: .05em; }
    .toc ul { list-style: none; display: flex; flex-wrap: wrap; gap: .4rem .8rem; }
    .toc a { color: var(--accent2); text-decoration: none; font-size: .9rem; }
    .toc a:hover { text-decoration: underline; }

    .repo-section { margin-bottom: 3rem; }
    .repo-header {
      display: flex;
      align-items: baseline;
      gap: 1rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px 10px 0 0;
      padding: 1rem 1.5rem;
      border-bottom: none;
    }
    .repo-header h2 {
      font-size: 1.15rem;
      color: var(--accent2);
    }
    .repo-header .repo-path {
      font-size: .8rem;
      color: var(--muted);
      font-family: 'Cascadia Code', 'Consolas', monospace;
      word-break: break-all;
    }
    .repo-header .badge {
      margin-left: auto;
      background: var(--surface2);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: .2rem .75rem;
      font-size: .8rem;
      color: var(--green);
      white-space: nowrap;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 0 0 10px 10px;
      overflow: hidden;
      font-size: .88rem;
    }
    thead th {
      background: var(--surface2);
      color: var(--muted);
      font-weight: 600;
      text-align: left;
      padding: .6rem 1rem;
      font-size: .78rem;
      text-transform: uppercase;
      letter-spacing: .05em;
      border-bottom: 1px solid var(--border);
    }
    tbody tr { border-bottom: 1px solid var(--border); }
    tbody tr:last-child { border-bottom: none; }
    tbody tr:hover { background: var(--surface2); }
    tbody td { padding: .65rem 1rem; vertical-align: top; }
    .sha {
      font-family: 'Cascadia Code', 'Consolas', monospace;
      color: var(--sha);
      font-size: .82rem;
      white-space: nowrap;
    }
    .date { color: var(--muted); white-space: nowrap; font-size: .85rem; }
    .author { white-space: nowrap; }
    .author .email { display: block; font-size: .75rem; color: var(--muted); }
    .message { color: var(--text); }

    footer {
      margin-top: 3rem;
      padding-top: 1.5rem;
      border-top: 1px solid var(--border);
      color: var(--muted);
      font-size: .82rem;
      text-align: center;
    }
"""

def h(value: str) -> str:
    """HTML-escape a string."""
    return html.escape(str(value))


def build_html_report(
    now: datetime,
    start_date: datetime,
    author: str,
    scan_path: Path,
    repos_data: list[dict],   # [{repo_path, html_rows, commit_count}, ...]
    total_commits: int,
) -> str:
    total_repos = len(repos_data)
    repos_with_commits = [r for r in repos_data if r["commit_count"] > 0]

    # --- TOC entries ---
    toc_items = "".join(
        f'<li><a href="#{h(r["repo_path"].name)}-{i}">'
        f'{h(r["repo_path"].name)}</a> '
        f'<span style="color:var(--muted)">({r["commit_count"]})</span></li>'
        for i, r in enumerate(repos_with_commits)
    )

    # --- Repo sections ---
    sections = []
    for i, r in enumerate(repos_with_commits):
        repo_id = f'{h(r["repo_path"].name)}-{i}'
        rows_html = "".join(
            f"""<tr>
              <td class="sha">{h(c["sha"])}</td>
              <td class="date">{h(c["date"])}</td>
              <td class="author">{h(c["author"])}<span class="email">{h(c["email"])}</span></td>
              <td class="message">{h(c["message"])}</td>
            </tr>"""
            for c in r["html_rows"]
        )
        sections.append(f"""
        <div class="repo-section" id="{repo_id}">
          <div class="repo-header">
            <h2>{h(r["repo_path"].name)}</h2>
            <span class="repo-path">{h(str(r["repo_path"]))}</span>
            <span class="badge">{r["commit_count"]} commit{"s" if r["commit_count"] != 1 else ""}</span>
          </div>
          <table>
            <thead>
              <tr>
                <th>SHA</th>
                <th>Date</th>
                <th>Author</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>{rows_html}</tbody>
          </table>
        </div>""")

    sections_html = "\n".join(sections) if sections else "<p style='color:var(--muted)'>No commits found.</p>"
    author_row = f'<p class="meta">Author filter: <span>{h(author)}</span></p>' if author else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Git Commit History &mdash; {h(now.strftime("%Y-%m"))}</title>
  <style>{HTML_CSS}</style>
</head>
<body>
  <header>
    <h1>Git Commit History Report</h1>
    <p class="meta">Generated: <span>{h(str(now.strftime("%Y-%m-%d %H:%M:%S")))}</span></p>
    <p class="meta">Date range: <span>{h(str(start_date.date()))}</span> &rarr; <span>{h(str(now.date()))}</span></p>
    <p class="meta">Scan path: <span>{h(str(scan_path))}</span></p>
    {author_row}
  </header>

  <div class="summary-cards">
    <div class="card">
      <div class="label">Repositories scanned</div>
      <div class="value">{total_repos}</div>
    </div>
    <div class="card">
      <div class="label">Repos with commits</div>
      <div class="value">{len(repos_with_commits)}</div>
    </div>
    <div class="card">
      <div class="label">Total commits</div>
      <div class="value">{total_commits}</div>
    </div>
  </div>

  {"" if not repos_with_commits else f'''
  <div class="toc">
    <h2>Repositories</h2>
    <ul>{toc_items}</ul>
  </div>'''}

  {sections_html}

  <footer>
    Generated by git_commit_history.py &mdash; {h(str(now))}
  </footer>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = parse_args()

    start_date: datetime = args.start_date
    output_path = Path(args.output_path).resolve()
    author: str = args.author
    scan_path = Path(args.scan_path).resolve() if args.scan_path else Path.cwd()

    now = datetime.now()
    current_month = now.strftime("%Y-%m")
    txt_file  = output_path / f"commit_history_{current_month}.txt"
    html_file = output_path / f"commit_history_{current_month}.html"

    print(f"Collecting git commit history from {start_date.date()} to {now.date()}")
    print(f"Scan path:   {scan_path}")
    print(f"TXT output:  {txt_file}")
    print(f"HTML output: {html_file}")

    if not scan_path.is_dir():
        print(f"Error: scan path does not exist or is not a directory: {scan_path}", file=sys.stderr)
        sys.exit(1)

    # --- Write TXT header ---
    output_path.mkdir(parents=True, exist_ok=True)
    with open(txt_file, "w", encoding="utf-8") as f:
        f.write("Git Commit History Report\n")
        f.write(f"Generated: {now}\n")
        f.write(f"Date Range: {start_date.date()} to {now.date()}\n")
        if author:
            f.write(f"Author Filter: {author}\n")
        f.write("=" * 80 + "\n\n")

    # --- Scan ---
    print("Scanning directories for git repositories...")
    git_repos = scan_git_repos(scan_path)

    if not git_repos:
        print(f"Warning: No git repositories found under: {scan_path}")
        with open(txt_file, "a", encoding="utf-8") as f:
            f.write("No git repositories found.\n")
        sys.exit(0)

    for repo in git_repos:
        print(f"  Found git repository: {repo}")

    total = len(git_repos)
    print(f"\nFound {total} git repositories. Processing commits...")

    total_commits = 0
    repos_data = []   # accumulated for HTML

    for idx, repo in enumerate(git_repos, start=1):
        pct = int((idx / total) * 100)
        print(f"[{pct:3d}%] Processing ({idx}/{total}): {repo}")

        result = get_git_commits(repo, start_date, author)

        repos_data.append({
            "repo_path": repo,
            "html_rows": result["html_rows"],
            "commit_count": result["commit_count"],
        })

        if result["commit_count"] > 0:
            with open(txt_file, "a", encoding="utf-8") as f:
                f.write("\n".join(result["txt_lines"]) + "\n")
            print(f"       Added {result['commit_count']} commits")
            total_commits += result["commit_count"]
        else:
            print("       No commits found in date range")

    # --- TXT summary ---
    with open(txt_file, "a", encoding="utf-8") as f:
        f.write("\n" + "=" * 80 + "\n")
        f.write("SUMMARY\n")
        f.write("=" * 80 + "\n")
        f.write(f"Total repositories scanned: {total}\n")
        f.write(f"Total commits found: {total_commits}\n")
        f.write(f"Report generated: {now}\n")
        f.write(f"Output file: {txt_file}\n")

    # --- HTML report ---
    html_content = build_html_report(
        now=now,
        start_date=start_date,
        author=author,
        scan_path=scan_path,
        repos_data=repos_data,
        total_commits=total_commits,
    )
    with open(html_file, "w", encoding="utf-8") as f:
        f.write(html_content)

    # --- Done ---
    print("\nCommit history collection completed!")
    print(f"TXT  saved to: {txt_file}")
    print(f"HTML saved to: {html_file}")
    print(f"Total repositories processed: {total}")
    print(f"Total commits collected: {total_commits}")

    answer = input("\nWould you like to open the HTML report? (y/N): ").strip().lower()
    if answer == "y":
        if sys.platform == "win32":
            os.startfile(html_file)
        elif sys.platform == "darwin":
            subprocess.run(["open", str(html_file)])
        else:
            subprocess.run(["xdg-open", str(html_file)])


if __name__ == "__main__":
    main()
