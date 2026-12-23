"""Redraw the two statistics panels in assets/stats from public GitHub data.

Everything comes from GitHub itself. If a request fails or returns incomplete
data, the last good panel stays, so the profile never shows a broken image.
"""
import json
import math
import os
import pathlib
import re
import sys
import urllib.request
from collections import Counter
from datetime import date, timedelta

USER = "RameshNR"
OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "stats"
TEXT, MUTED, CYAN, GREEN = "#f0f9ff", "#9fb8d4", "#38bdf8", "#34d399"
FONT = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
WIDTH, HEIGHT = 415, 400
LANGUAGE_COLORS = {"Java": "#f59e0b", "TypeScript": "#3b82f6", "JavaScript": "#fde047", "CSS": "#a78bfa",
                   "HTML": "#f97316", "Python": "#34d399", "Kotlin": "#e879f9"}
LEVELS = ["#0f2740", "#14532d", "#15803d", "#22c55e", "#4ade80"]


def fetch(url):
    headers = {"User-Agent": "profile-stats-refresh"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return response.read().decode("utf-8")


def calendar():
    """Return sorted (date, count, level) entries from the public contribution calendar."""
    html = fetch(f"https://github.com/users/{USER}/contributions")
    counts = {}
    for target, text in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)<', html):
        found = re.match(r"\s*(No|[\d,]+) contributions?\b", text)
        if found:
            counts[target] = 0 if found[1] == "No" else int(found[1].replace(",", ""))
    days = []
    for cell in re.findall(r"<td[^>]*data-date=[^>]*>", html):
        value = dict(re.findall(r'([\w-]+)="([^"]*)"', cell))
        days.append((date.fromisoformat(value["data-date"]), counts[value["id"]], int(value["data-level"])))
    if len(days) < 350:
        raise ValueError("contribution calendar is incomplete")
    return sorted(days)


def streaks(days):
    longest = run = 0
    for _, count, _ in days:
        run = run + 1 if count else 0
        longest = max(longest, run)
    # Today may still be empty without ending the current streak.
    recent = days[:-1] if days[-1][1] == 0 else days
    current = 0
    for _, count, _ in reversed(recent):
        if not count:
            break
        current += 1
    return current, longest


def text(x, y, size, value, fill=TEXT, weight=400, anchor="start"):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{value}</text>')


def tile(x, y, width, height):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="10" fill="#0a1c33" stroke="#1b4070"/>'


def panel(title, subtitle, icon, body, label):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{label}">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#071426"/><stop offset="1" stop-color="#040b17"/></linearGradient><linearGradient id="bd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#38bdf8"/><stop offset=".5" stop-color="#1b4f8f"/><stop offset="1" stop-color="#2f81f7"/></linearGradient></defs>
<g font-family="{FONT}"><rect x="1" y="1" width="{WIDTH - 2}" height="{HEIGHT - 2}" rx="14" fill="url(#bg)" stroke="url(#bd)" stroke-width="1.5"/>
<g transform="translate(22 20) scale(1.35)" fill="none" stroke="{CYAN}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{icon}</g>
{text(66, 36, 20, title, weight=700)}{text(66, 56, 12.5, subtitle, MUTED)}
{body}</g></svg>
"""


def statistics_panel(days):
    listed = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100"))
    if not listed:
        raise ValueError("no public repositories returned")
    sizes = Counter()
    for repo in listed:
        if not repo["fork"]:
            sizes.update(json.loads(fetch(repo["languages_url"])))
    total, (current, longest) = sum(sizes.values()), streaks(days)
    tiles = [(len(listed), "Public repos", CYAN), (sum(count for _, count, _ in days), "Contributions", GREEN),
             (current, "Day streak", "#f59e0b"), (longest, "Best streak", "#a78bfa")]
    body = ""
    for i, (value, name, color) in enumerate(tiles):
        x = 14 + i * 98
        body += tile(x, 74, 92, 76) + text(x + 46, 110, 25, value, color, 700, "middle")
        body += text(x + 46, 134, 11.5, name, anchor="middle")
    body += tile(14, 160, 387, 226) + text(30, 186, 14, "Top languages", weight=600)
    body += text(385, 186, 11.5, "by code size", MUTED, anchor="end")
    top = sizes.most_common(5)
    shares = [(name, size / total) for name, size in top]
    radius, offset = 58, 0
    around = 2 * math.pi * radius
    for name, share in shares:
        body += (f'<circle cx="112" cy="286" r="{radius}" fill="none" stroke="{LANGUAGE_COLORS.get(name, "#64748b")}" '
                 f'stroke-width="22" stroke-dasharray="{share * around:.2f} {around:.2f}" '
                 f'stroke-dashoffset="{-offset * around:.2f}" transform="rotate(-90 112 286)"/>')
        offset += share
    for i, (name, share) in enumerate(shares):
        y = 232 + i * 30
        body += f'<circle cx="216" cy="{y - 4.5}" r="5.5" fill="{LANGUAGE_COLORS.get(name, "#64748b")}"/>'
        body += text(231, y, 13.5, name) + text(385, y, 13.5, f"{share:.1%}", weight=600, anchor="end")
    label = "GitHub statistics: " + ", ".join(f"{value} {name.lower()}" for value, name, _ in tiles)
    icon = '<path d="M4 20V11M10 20V4M16 20V8M22 20V14"/>'
    return panel("GitHub Statistics", "Public activity, streaks over the last year", icon, body, label)


def activity_panel(days):
    year = sum(count for _, count, _ in days)
    body = tile(14, 74, 387, 104)
    # Columns are weeks starting on Sunday, as on GitHub.
    first = days[0][0] - timedelta(days=(days[0][0].weekday() + 1) % 7)
    last_label = -9
    for day, _, level in days:
        column, row = divmod((day - first).days, 7)
        x = 21 + column * 7.05
        body += f'<rect x="{x:.2f}" y="{106 + row * 9.2:.1f}" width="5.7" height="7.6" rx="1.5" fill="{LEVELS[level]}"/>'
        if day.day <= 7 and row == 0 and column - last_label > 3 and column < 51:
            body += text(round(x, 1), 97, 10.5, day.strftime("%b"), MUTED)
            last_label = column
    months = Counter()
    for day, count, _ in days:
        months[(day.year, day.month)] += count
    recent = sorted(months.items())
    highest = max(count for _, count in recent) or 1
    body += tile(14, 188, 387, 198) + text(30, 214, 14, "Contributions by month", weight=600)
    body += text(385, 214, 13, f'<tspan fill="{GREEN}" font-weight="700" font-size="17">{year}</tspan> this past year', MUTED, anchor="end")
    for i, ((y, month), count) in enumerate(recent):
        x, bar = 28 + i * 355 / len(recent), max(2, 104 * count / highest)
        body += f'<rect x="{x:.1f}" y="{356 - bar:.1f}" width="21" height="{bar:.1f}" rx="3" fill="{CYAN if count else "#17324f"}"/>'
        if count:
            body += text(x + 10.5, 351 - bar, 11, count, anchor="middle", weight=600)
        body += text(x + 10.5, 374, 10.5, date(y, month, 1).strftime("%b"), MUTED, anchor="middle")
    icon = '<path d="M3 5h18v16H3zM3 10h18M8 2v5M16 2v5M8 14h.01M12 14h.01M16 14h.01M8 17.500h.01M12 17.500h.01"/>'
    return panel("Contribution Activity", "My GitHub contributions over the past year", icon, body,
                 f"Contribution activity: {year} contributions over the past year")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    updated = 0
    for name, draw in (("statistics.svg", statistics_panel), ("activity.svg", activity_panel)):
        try:
            svg = draw(calendar())
            (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
            updated += 1
            print(f"updated {name}")
        except Exception as error:  # keep the last good panel
            print(f"kept    {name}: {error}")
    # Fail visibly only when nothing could be refreshed.
    sys.exit(0 if updated else 1)
