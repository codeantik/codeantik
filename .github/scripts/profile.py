"""Keeps the numbers on the profile page current.

  stats  writes the current numbers into the character sheet
  test   checks that, and that every picture in README.md exists
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def write_numbers(svg, numbers):
    for key, value in numbers.items():
        svg, found = re.subn(rf'(<text id="{key}"[^>]*>)[^<]*', rf"\g<1>{value:,}", svg)
        if found != 1:
            raise ValueError(f"{key}: expected one place in the picture, found {found}")
    return svg


def get(url, body=None, headers=None):
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "profile-page", **(headers or {})})
    return urllib.request.urlopen(req, timeout=30).read().decode()


def github_numbers():
    query = """query($after: String) { user(login: "codeantik") { followers { totalCount }
      repositories(first: 100, after: $after, privacy: PUBLIC, ownerAffiliations: OWNER) {
        totalCount pageInfo { hasNextPage endCursor } nodes { stargazerCount } } } }"""
    stars, after = 0, None
    while True:
        body = json.dumps({"query": query, "variables": {"after": after}}).encode()
        user = json.loads(get("https://api.github.com/graphql", body, {"Authorization": f"bearer {os.environ['GH_TOKEN']}"}))["data"]["user"]
        repos = user["repositories"]
        stars += sum(r["stargazerCount"] for r in repos["nodes"])
        after = repos["pageInfo"]["endCursor"]
        if not repos["pageInfo"]["hasNextPage"]:
            return {"followers": user["followers"]["totalCount"], "repos": repos["totalCount"], "stars": stars}


def stats():
    numbers = github_numbers()
    try:  # the visitor counter is somebody else's free service: without it, keep the last number
        badge = get("https://komarev.com/ghpvc/?username=codeantik")
        numbers["views"] = max(int(n.replace(",", "")) for n in re.findall(r">([\d,]+)<", badge))
    except (OSError, ValueError) as error:
        print("visitor counter skipped:", error, file=sys.stderr)
    for folder in ("desktop", "phone"):
        path = ROOT / "assets" / folder / "sheet.svg"
        path.write_text(write_numbers(path.read_text(), numbers))
    print(numbers)


def test():
    assert write_numbers('<text id="views" x="1">7,829</text>', {"views": 12345}) == '<text id="views" x="1">12,345</text>'
    readme = (ROOT / "README.md").read_text()
    for folder in ("desktop", "phone"):
        write_numbers((ROOT / "assets" / folder / "sheet.svg").read_text(), dict(views=1, repos=1, stars=1, followers=1))
    missing = [p for p in re.findall(r'(?:src|srcset)="(assets/[^"]+)"', readme) if not (ROOT / p).exists()]
    assert not missing, missing
    print("ok")


if __name__ == "__main__":
    {"stats": stats, "test": test}[sys.argv[1]]()
