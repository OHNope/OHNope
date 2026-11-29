import json
import subprocess
from pathlib import Path
from string import punctuation
from urllib.parse import quote, urlencode
from urllib.request import urlopen


# List public contribution sources to include on the profile.
SOURCES = (
    ("LLVM", "repo:llvm/llvm-project"),
    ("Wry", "repo:tauri-apps/wry"),
    ("KiBot", "repo:INTI-CMNB/KiBot"),
    ("KiCad MCP Server", "repo:mixelpixx/KiCAD-MCP-Server"),
    ("WAVM", "repo:trcrsired/WAVM"),
    ("isctCompanion", "org:isct-companion"),
)
AUTHOR = "OHNope"
EXAMPLES_PER_SOURCE = 3
ISSUE_EXAMPLES_PER_PLATFORM = 3
ISSUE_SEARCH_LIMIT = 30
GITHUB_ISSUE_REPOS = ("thliebig/openEMS", "INTI-CMNB/KiBot", "antmicro/gerber2ems")
GITLAB_ISSUE_PROJECT = "kicad/code/kicad"
MARKDOWN_ESCAPES = str.maketrans({char: f"\\{char}" for char in punctuation})


def search_github(query, limit):
    response = subprocess.check_output(
        [
            "gh", "api", "--method", "GET", "search/issues",
            "-f", f"q={query}", "-f", "sort=created", "-f", "order=desc",
            "-F", f"per_page={limit}",
        ],
        text=True,
    )
    result = json.loads(response)
    count = result["total_count"]
    items = result["items"]
    if result["incomplete_results"] or len(items) != min(count, limit):
        raise RuntimeError(f"Incomplete GitHub search results for {query}")
    return count, items


def markdown_link(title, url):
    title = " ".join(title.split()).translate(MARKDOWN_ESCAPES)
    return f"[{title}]({url})"


def render_source(name, qualifier):
    query = f"{qualifier} is:pr is:merged is:public author:{AUTHOR}"
    count, pulls = search_github(query, EXAMPLES_PER_SOURCE)
    if not count:
        return []

    search = urlencode({"q": query, "type": "pullrequests"})
    search_url = f"https://github.com/search?{search}"
    label = "merged PR" if count == 1 else "merged PRs"
    lines = [f"- **{name}** · [{count} {label}]({search_url})"]
    for pull in pulls:
        lines.append(f"  - {markdown_link(pull['title'], pull['html_url'])}")
    return lines


def render_github_issues():
    repositories = " ".join(f"repo:{repository}" for repository in GITHUB_ISSUE_REPOS)
    query = f"{repositories} is:issue is:public author:{AUTHOR}"
    _, issues = search_github(query, ISSUE_SEARCH_LIMIT)
    issues = [
        issue for issue in issues
        if issue["state"] == "open" or issue["state_reason"] == "completed"
    ]
    issues.sort(key=lambda issue: issue["state"] != "closed")

    lines = []
    for issue in issues[:ISSUE_EXAMPLES_PER_PLATFORM]:
        name = issue["repository_url"].rsplit("/", 1)[1]
        link = markdown_link(issue["title"], issue["html_url"])
        status = "Completed" if issue["state"] == "closed" else "Open"
        lines.append(f"- **{name}** · {link} · {status}")
    return lines


def render_gitlab_issues():
    project = quote(GITLAB_ISSUE_PROJECT, safe="")
    query = urlencode({
        "author_username": AUTHOR,
        "confidential": "false",
        "issue_type": "issue",
        "order_by": "created_at",
        "sort": "desc",
        "per_page": ISSUE_SEARCH_LIMIT,
    })
    url = f"https://gitlab.com/api/v4/projects/{project}/issues?{query}"
    with urlopen(url, timeout=30) as response:
        issues = json.load(response)

    ranked = []
    for issue in issues:
        labels = issue["labels"]
        if issue["confidential"]:
            continue
        if "status::fix-committed" in labels:
            ranked.append((0, "Fix committed", issue))
        elif issue["state"] == "opened":
            if "status::confirmed" in labels:
                ranked.append((1, "Confirmed", issue))
            else:
                ranked.append((2, "Open", issue))
    ranked.sort(key=lambda report: report[0])
    return [
        f"- **KiCad (GitLab)** · {markdown_link(issue['title'], issue['web_url'])} · {status}"
        for _, status, issue in ranked[:ISSUE_EXAMPLES_PER_PLATFORM]
    ]


def replace_section(text, name, lines):
    start = f"<!-- {name}:start -->"
    end = f"<!-- {name}:end -->"
    before, _, section = text.partition(start)
    _, _, after = section.partition(end)
    if text.count(start) != 1 or text.count(end) != 1 or end not in section:
        raise RuntimeError(f"Expected one {name} section in README.md")
    return f"{before}{start}\n" + "\n".join(lines) + f"\n{end}{after}"


def main():
    readme = Path(__file__).resolve().parents[2] / "README.md"
    current = readme.read_text(encoding="utf-8")

    lines = []
    for name, qualifier in SOURCES:
        lines.extend(render_source(name, qualifier))
    if not lines:
        raise RuntimeError("No merged contributions found for the selected sources")

    reports = render_gitlab_issues() + render_github_issues()
    updated = replace_section(current, "contributions", lines)
    updated = replace_section(updated, "issue-reports", reports)
    if updated != current:
        readme.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
