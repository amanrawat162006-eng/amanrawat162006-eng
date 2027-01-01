"""Render the profile card from public, non-fork repositories on GitHub."""
import json
import subprocess
from collections import Counter
from html import escape
from pathlib import Path

OWNER = "amanrawat162006-eng"


def query(source, **variables):
    args = ["gh", "api", "graphql", "-f", "query=" + source, "-f", "login=" + OWNER]
    for key, value in variables.items():
        args.extend(["-f", key + "=" + value])
    return json.loads(subprocess.check_output(args))["data"]["user"]


def collect():
    owner_id = query("query($login:String!){user(login:$login){id}}")["id"]
    page = {}
    counts = Counter()
    langs = Counter()
    while True:
        data = query("""
        query($login:String!, $author:ID!, $after:String) {
          user(login:$login) {
            repositories(first:50, after:$after, ownerAffiliations:[OWNER],
                         privacy:PUBLIC, isFork:false) {
              pageInfo { hasNextPage endCursor }
              nodes {
                defaultBranchRef { target { ... on Commit {
                  history(author:{id:$author}) { totalCount }
                } } }
                languages(first:100, orderBy:{field:SIZE,direction:DESC}) {
                  edges { size node { name } }
                }
              }
            }
          }
        }
        """, author=owner_id, **page)["repositories"]
        for repo in data["nodes"]:
            counts["repos"] += 1
            branch = repo["defaultBranchRef"]
            if branch:
                counts["commits"] += branch["target"]["history"]["totalCount"]
            for edge in repo["languages"]["edges"]:
                langs[edge["node"]["name"]] += edge["size"]
        if not data["pageInfo"]["hasNextPage"]:
            return counts, langs
        page["after"] = data["pageInfo"]["endCursor"]


def render(counts, languages):
    colors = ["#bf9aff", "#ffad88", "#64dfc8", "#89aeff"]
    labels = [("Public repos", counts["repos"]), ("Commits", counts["commits"]),
              ("Languages", len(languages))]
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 284" width="1000" height="284" role="img">
<title>Public GitHub repositories, authored commits and language breakdown by bytes</title>
<rect width="1000" height="284" rx="22" fill="#141326"/>
<g font-family="Arial, Helvetica, sans-serif" fill="#f7f5ff">
<path d="M343 34v80m314-80v80M40 144h920" stroke="#37344c" stroke-width="2"/>''']
    for i, (label, number) in enumerate(labels):
        x = 186 + i * 314
        svg.append(f'<text x="{x}" y="76" text-anchor="middle" font-size="54" font-weight="bold" fill="{colors[i]}">{number:,}</text>')
        svg.append(f'<text x="{x}" y="111" text-anchor="middle" font-size="23">{label}</text>')
    parts = languages.most_common(3)
    total = sum(languages.values())
    remainder = total - sum(size for name, size in parts)
    if remainder:
        parts.append(("Other", remainder))
    start = 40
    for i, (language, size) in enumerate(parts):
        share = size / total
        width = 920 * share
        x = 44 + i * (920 // len(parts))
        label = escape(language if len(language) <= 12 else language[:11] + "…")
        svg.append(f'<rect x="{start:.2f}" y="172" rx="5" width="{max(width-4,1):.2f}" height="20" fill="{colors[i]}"/>')
        svg.append(f'<circle cx="{x+4}" cy="231" r="7" fill="{colors[i]}"/>')
        svg.append(f'<text x="{x+21}" y="238" font-size="20">{label} <tspan fill="#c4c0db">{share:.1%}</tspan></text>')
        start += width
    svg.append("</g></svg>\n")
    return "\n".join(svg)


if __name__ == "__main__":
    Path("assets/stats.svg").write_text(render(*collect()), encoding="utf-8")
