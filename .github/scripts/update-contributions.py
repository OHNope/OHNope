import json
import subprocess
from pathlib import Path
from string import punctuation
from urllib.parse import urlencode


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
START = "<!-- contributions:start -->"
END = "<!-- contributions:end -->"
MARKDOWN_ESCAPES = str.maketrans({char: f"\\{char}" for char in punctuation})


def render_source(name, qualifier):
    query = f"{qualifier} is:pr is:merged is:public author:{AUTHOR}"
    response = subprocess.check_output(
        [
            "gh", "api", "--method", "GET", "search/issues",
            "-f", f"q={query}", "-f", "sort=created", "-f", "order=desc",
            "-F", f"per_page={EXAMPLES_PER_SOURCE}",
        ],
        text=True,
    )
    result = json.loads(response)
    count = result["total_count"]
    pulls = result["items"]
    if result["incomplete_results"] or len(pulls) != min(count, EXAMPLES_PER_SOURCE):
        raise RuntimeError(f"Incomplete search results for {qualifier}")
    if not count:
        return []

    search = urlencode({"q": query, "type": "pullrequests"})
    search_url = f"https://github.com/search?{search}"
    label = "merged PR" if count == 1 else "merged PRs"
    lines = [f"- **{name}** · [{count} {label}]({search_url})"]
    for pull in pulls:
        title = " ".join(pull["title"].split())
        title = title.translate(MARKDOWN_ESCAPES)
        lines.append(f"  - [{title}]({pull['html_url']})")
    return lines


def main():
    readme = Path(__file__).resolve().parents[2] / "README.md"
    current = readme.read_text(encoding="utf-8")
    before, _, section = current.partition(START)
    _, _, after = section.partition(END)
    if current.count(START) != 1 or section.count(END) != 1:
        raise RuntimeError("Expected one contributions section in README.md")

    lines = []
    for name, qualifier in SOURCES:
        lines.extend(render_source(name, qualifier))
    if not lines:
        raise RuntimeError("No merged contributions found for the selected sources")

    updated = f"{before}{START}\n" + "\n".join(lines) + f"\n{END}{after}"
    if updated != current:
        readme.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
