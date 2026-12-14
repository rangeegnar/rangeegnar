"""Refresh the PR list without modifying the hand-written profile."""
import json
import os
import re
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

README = Path(__file__).resolve().parents[1] / "README.md"
REPO = "bytedance/deer-flow"
AUTHOR = "rangeegnar"
START, END = "<!-- deerflow:start -->", "<!-- deerflow:end -->"

# Short descriptions for selected work. Future PRs use their titles by default.
SUMMARIES = {
    9216: "Fixed a race that could leave <code>/runs/wait</code> hanging.",
    9063: "Added chat and scheduled task status to the sidebar.",
    9256: "Editable follow-up suggestions in the chat composer.",
}


def search():
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "rangeegnar-profile"}
    if token := os.getenv("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    params = {"q": f"repo:{REPO} author:{AUTHOR} is:pr", "per_page": 100,
              "sort": "created", "order": "desc"}
    pulls = {}
    for page in range(1, 11):
        url = "https://api.github.com/search/issues?" + urlencode({**params, "page": page})
        with urlopen(Request(url, headers=headers), timeout=30) as response:
            data = json.load(response)
        if data["incomplete_results"] or not data["items"]:
            raise RuntimeError("Empty or incomplete response; keeping the current README")
        for pr in data["items"]:
            if pr["user"]["login"] != AUTHOR or pr["repository_url"] != f"https://api.github.com/repos/{REPO}":
                raise ValueError("Unexpected PR source")
            pulls[int(pr["number"])] = pr
        if len(pulls) == data["total_count"]:
            return pulls
    raise RuntimeError("Too many search results; keeping the current README")


def render(pulls):
    groups = {"merged": [], "open": []}
    for number, pr in sorted(pulls.items(), reverse=True):
        if pr["pull_request"]["merged_at"]:
            state = "merged"
        elif pr["state"] == "open":
            state = "open"
        else:
            continue
        title = re.sub(r"^[a-z]+(?:\([^)]+\))?!?:\s*", "", pr["title"])
        summary = SUMMARIES.get(number, escape(title))
        link = f"https://github.com/{REPO}/pull/{number}"
        groups[state].append(
            f'  <img src="assets/{state}.svg" alt="{state.title()}" width="70" align="absmiddle">'
            f'&nbsp; <a href="{link}">#{number}</a> &nbsp; {summary}'
        )
    for state, rows in groups.items():
        print(f"{state}: {len(rows)}")
    lines = groups["merged"] + groups["open"]
    return '<p align="center">\n' + "<br>\n".join(lines) + "\n</p>"


def update(original, block):
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) > original.index(END):
        raise ValueError("Check the DeerFlow section markers")
    return original.split(START)[0] + START + "\n" + block + "\n" + END + original.split(END)[1]


if __name__ == "__main__":
    before = README.read_text(encoding="utf-8")
    after = update(before, render(search()))
    if after != before:
        README.write_text(after, encoding="utf-8", newline="\n")
