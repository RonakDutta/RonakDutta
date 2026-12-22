"""Draws the eclipses in the README.

The big one is a year of GitHub activity: one ray per day, longer on busier days.
Start at the bright point on the right, go clockwise, and you arrive back at today.
The small ones do the same with a single repo: one ray per commit, longer for bigger ones.

    GITHUB_TOKEN=... python3 eclipse/draw.py      fetch from GitHub and draw
    python3 eclipse/draw.py data.json             draw from a saved file

Standard library only. .github/workflows/eclipse.yml runs it every night.
"""

import json
import math
import os
import sys
import urllib.request
from pathlib import Path

USER = os.environ.get("GITHUB_REPOSITORY_OWNER", "RonakDutta")
REPOS = ["boost-your-startup", "ats-workplace", "safarsaathi", "business"]
HERE = Path(__file__).parent

THEMES = {
    "dark": {
        "rays": [(0, "#fffaf0", 1), (0.12, "#f8e3b0", 1), (0.45, "#d3a04a", 0.95), (1, "#8a5a1c", 0.35)],
        "glow": "#e8bd6a", "glow_strength": 0.5,
        "rim": "#fff3d6", "moon": None,
        "spark": "#ffffff", "flare": "#fff1d0",
        "name": [(0, "#fffdf7"), (0.4, "#fbf0d8"), (1, "#c08f42")],
    },
    "light": {
        "rays": [(0, "#2a1c08", 1), (0.12, "#6b4711", 1), (0.45, "#b27a1f", 0.95), (1, "#d9a441", 0.35)],
        "glow": "#e0a035", "glow_strength": 0.42,
        "rim": "#c98a24", "moon": "#0c0a0e",
        "spark": "#fff6e0", "flare": "#d08f25",
        "name": [(0, "#0c0a0e"), (0.4, "#1d150c"), (1, "#94661c")],
    },
}


# ---------------------------------------------------------------- data

def graphql(query, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": USER},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub said no: {body['errors']}")
    return body["data"]


def fetch_days():
    data = graphql(
        """query($login: String!) { user(login: $login) { contributionsCollection {
             contributionCalendar { weeks { contributionDays { contributionCount } } } } } }""",
        login=USER,
    )
    weeks = data["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [day["contributionCount"] for week in weeks for day in week["contributionDays"]]


def fetch_commits(repo):
    """Lines touched by each commit on the default branch, oldest first, merges skipped."""
    sizes, cursor = [], None
    while True:
        data = graphql(
            """query($owner: String!, $name: String!, $after: String) {
                 repository(owner: $owner, name: $name) { defaultBranchRef { target { ... on Commit {
                   history(first: 100, after: $after) {
                     pageInfo { hasNextPage endCursor }
                     nodes { additions deletions parents(first: 2) { totalCount } } } } } } } }""",
            owner=USER, name=repo, after=cursor,
        )
        history = data["repository"]["defaultBranchRef"]["target"]["history"]
        sizes += [n["additions"] + n["deletions"] for n in history["nodes"] if n["parents"]["totalCount"] < 2]
        if not history["pageInfo"]["hasNextPage"]:
            return sizes[::-1]
        cursor = history["pageInfo"]["endCursor"]


# ---------------------------------------------------------------- drawing

def n(value):
    return f"{value:.1f}".rstrip("0").rstrip(".")


def ray(cx, cy, r0, r1, angle, half):
    """A thin spike from the rim outwards. `half` is half its width in radians."""
    points = [
        (cx + r0 * math.cos(angle - half), cy + r0 * math.sin(angle - half)),
        (cx + r1 * math.cos(angle), cy + r1 * math.sin(angle)),
        (cx + r0 * math.cos(angle + half), cy + r0 * math.sin(angle + half)),
    ]
    return "M" + "L".join(f"{n(x)} {n(y)}" for x, y in points) + "Z"


def stops(items):
    return "".join(f'<stop offset="{o:g}" stop-color="{c}" stop-opacity="{a:g}"/>' for o, c, a in items)


def eclipse(lengths, theme, cx, cy, radius, reach, groups=1):
    """lengths: 0 to 1 per ray. Returns (defs, corona, spark) as SVG strings."""
    t = THEMES[theme]
    count = len(lengths)
    step = 2 * math.pi / count
    half = min(step * 0.62, 0.075)
    outer = radius + reach

    per_group = math.ceil(count / groups)
    corona = []
    for g in range(groups):
        sharp, soft = [], []
        for i in range(g * per_group, min((g + 1) * per_group, count)):
            angle = (i + 1) * step
            size = lengths[i]
            sharp.append(ray(cx, cy, radius - 1, radius + reach * (0.035 + 0.965 * size), angle, half))
            if size > 0:
                soft.append(ray(cx, cy, radius - 1, radius + reach * size * 1.02, angle, max(half * 2.4, 0.05)))
        style = f' style="animation-delay:{2 + g * 0.032:.2f}s"' if groups > 1 else ""
        corona.append(f'<g class="r"{style}><path d="{"".join(soft)}" opacity=".1"/><path d="{"".join(sharp)}"/></g>')

    # glow starts exactly at the rim, so the disc stays a clean hole in the page
    edge = radius / outer
    fade = [(edge + (1 - edge) * p, t["glow"], t["glow_strength"] * (1 - p) ** 2.6) for p in (0, .08, .18, .32, .5, .72, 1)]
    defs = (
        f'<radialGradient id="rays" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{outer}">'
        + stops([(edge + (1 - edge) * o, c, a) for o, c, a in t["rays"]]) + "</radialGradient>"
        f'<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{outer}">'
        + stops([(edge - 0.002, t["glow"], 0)] + fade) + "</radialGradient>"
        f'<radialGradient id="spark">' + stops([(0, t["spark"], 1), (.12, t["spark"], .95), (.3, t["flare"], .42), (.6, t["flare"], .1), (1, t["flare"], 0)]) + "</radialGradient>"
        f'<linearGradient id="flare">' + stops([(0, t["flare"], 0), (.44, t["flare"], .9), (.5, t["spark"], 1), (.56, t["flare"], .9), (1, t["flare"], 0)]) + "</linearGradient>"
    )
    moon = f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{t["moon"]}"/>' if t["moon"] else ""
    body = (
        f'<circle class="g" cx="{cx}" cy="{cy}" r="{outer}" fill="url(#glow)"/>'
        f'<g fill="url(#rays)">{"".join(corona)}</g>{moon}'
        f'<circle class="g" cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{t["rim"]}" stroke-width="{n(max(radius * .012, 1.1))}"/>'
    )
    x, size = cx + radius, radius * 0.46
    spark = (
        f'<g class="s" style="transform-origin:{n(x)}px {cy}px">'
        f'<rect x="{n(x - radius * 1.55)}" y="{n(cy - radius * .007)}" width="{n(radius * 3.1)}" height="{n(radius * .014)}" fill="url(#flare)"/>'
        f'<circle cx="{n(x)}" cy="{cy}" r="{n(size)}" fill="url(#spark)"/></g>'
    )
    return defs, body, spark


def hero(days, theme):
    t = THEMES[theme]
    days = days[-365:]
    busiest = max(max(days), 1)
    cx, cy, radius, reach = 640, 396, 150, 238
    defs, corona, spark = eclipse([math.sqrt(d / busiest) for d in days], theme, cx, cy, radius, reach, groups=53)
    name = (HERE / "name.txt").read_text().strip()
    # Plays once: the moon slides across, the last sliver of sun flashes, the year fans out.
    # Without animation (or with reduced motion) you get the finished picture.
    css = f"""
@media (prefers-reduced-motion:no-preference){{
.m{{animation:slide 2s cubic-bezier(.3,.1,.5,1) both}}
.r{{transform-origin:{cx}px {cy}px;animation:burst .9s cubic-bezier(.15,.8,.25,1) both}}
.g{{animation:show 1.6s 1.8s ease-out both}}
.n{{animation:lit 1.5s 1.9s ease-out both}}
.s{{animation:flash 1.9s 1.5s ease-out both,pulse 6s 3.6s ease-in-out infinite}}
}}
@keyframes slide{{from{{transform:translateX(-205px)}}}}
@keyframes burst{{from{{transform:scale(.6);opacity:0}}}}
@keyframes show{{from{{opacity:0}}}}
@keyframes lit{{from{{opacity:.1}}}}
@keyframes flash{{0%{{transform:scale(.2);opacity:0}}30%{{transform:scale(2.5);opacity:1}}}}
@keyframes pulse{{50%{{transform:scale(.78);opacity:.8}}}}
"""
    if t["moon"]:  # light page: a real black disc slides over the sun
        disc = (f'<circle cx="{cx}" cy="{cy}" r="{radius - 1}" fill="#eab04a"/>'
                f'<g class="m"><circle cx="{cx}" cy="{cy}" r="{radius}" fill="{t["moon"]}"/></g>')
        corona = corona.replace(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{t["moon"]}"/>', disc)
        mask = clip = ""
    else:  # dark page: the moon is the page itself, so cut it out of the sun
        mask = (f'<mask id="moon" maskUnits="userSpaceOnUse" x="0" y="0" width="1280" height="760"><rect width="1280" height="760" fill="#fff"/>'
                f'<g class="m"><circle cx="{cx}" cy="{cy}" r="{radius + .5}"/></g></mask>')
        hole = f"M0 0H1280V760H0ZM{cx - radius} {cy}a{radius} {radius} 0 1 0 {radius * 2} 0a{radius} {radius} 0 1 0 -{radius * 2} 0Z"
        mask += f'<clipPath id="outside"><path clip-rule="evenodd" d="{hole}"/></clipPath>'
        corona = f'<g clip-path="url(#outside)">{corona}</g>'
        corona += f'<g mask="url(#moon)"><circle cx="{cx}" cy="{cy}" r="{radius}" fill="#fff6df"/></g>'
    lit = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in t["name"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 776" role="img" aria-label="Ronak Dutta">'
        f"<style>{css}</style><defs>{defs}{mask}"
        f'<radialGradient id="lit" gradientUnits="userSpaceOnUse" cx="{cx}" cy="-160" r="640">{lit}</radialGradient></defs>'
        f'{corona}<path class="n" transform="translate(0 738)" fill="url(#lit)" d="{name}"/>{spark}</svg>\n'
    )


def small(sizes, theme, repo):
    biggest = math.log1p(max(sizes))
    lengths = [math.log1p(s) / biggest for s in sizes]
    lengths = [max(0, (v - 0.15) / 0.85) for v in lengths]
    defs, corona, spark = eclipse(lengths, theme, 150, 150, 54, 92)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 372" role="img" aria-label="{repo}: {len(sizes)} commits">'
        f"<defs>{defs}</defs>{corona}{spark}</svg>\n"
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        data = json.loads(Path(sys.argv[1]).read_text())
    else:
        data = {"days": fetch_days(), "repos": {repo: fetch_commits(repo) for repo in REPOS}}
    for theme in THEMES:
        (HERE / f"{theme}.svg").write_text(hero(data["days"], theme))
        for repo, sizes in data["repos"].items():
            (HERE / f"{repo}-{theme}.svg").write_text(small(sizes, theme, repo))
    print(f"{sum(data['days'])} contributions, {sum(map(len, data['repos'].values()))} commits")
