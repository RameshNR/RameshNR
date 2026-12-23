"""Refresh the saved stats cards in assets/stats.

A card is replaced only when its source returns complete, valid data. If a
service is down, the last good copy stays, so the profile never shows a broken image.
"""
import json
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date

USER = "RameshNR"
OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "stats"
NAVY, LINE, CYAN, TEXT, MUTED = "0A1628", "1E3A56", "22D3EE", "F0F9FF", "9FB3C8"
FONT = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
DAYS = 31

STREAK = (f"https://streak-stats.demolab.com/?user={USER}&disable_animations=true&background={NAVY}"
          f"&border={LINE}&stroke={LINE}&ring={CYAN}&fire={CYAN}&currStreakLabel={CYAN}"
          f"&currStreakNum={TEXT}&sideNums={TEXT}&sideLabels={MUTED}&dates={MUTED}")
LANGUAGES = (f"https://github-readme-stats.vercel.app/api/top-langs/?username={USER}&layout=compact"
             f"&langs_count=6&card_width=495&disable_animations=true&bg_color={NAVY}&border_color={LINE}"
             f"&title_color={CYAN}&text_color={TEXT}")
CALENDAR = f"https://github.com/users/{USER}/contributions"
PROFILE = f"https://api.github.com/users/{USER}"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "profile-stats-refresh"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def service_card(url, marker):
    body = fetch(url)
    if not ET.fromstring(body).tag.endswith("svg") or marker not in body:
        raise ValueError("not a complete stats card")
    return body


def daily_counts(html):
    """Read (date, count) pairs from GitHub's public contribution calendar."""
    counts = {}
    for target, text in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)<', html):
        found = re.match(r"\s*(No|[\d,]+) contributions?\b", text)
        if found:
            counts[target] = 0 if found[1] == "No" else int(found[1].replace(",", ""))
    days = []
    for cell in re.findall(r"<td[^>]*data-date=[^>]*>", html):
        target = re.search(r'\bid="([^"]+)"', cell)[1]
        days.append((date.fromisoformat(re.search(r'data-date="([^"]+)"', cell)[1]), counts[target]))
    if len(days) < 350:
        raise ValueError("contribution calendar is incomplete")
    return sorted(days)


def activity_card():
    days = daily_counts(fetch(CALENDAR))
    repos = int(json.loads(fetch(PROFILE))["public_repos"])
    year, recent = sum(count for _, count in days), days[-DAYS:]
    step = max(1, -(-max(count for _, count in recent) // 4))
    left, top, width, height = 52, 78, 764, 170
    points = [(left + width * i / (DAYS - 1), top + height * (1 - count / (4 * step)))
              for i, (_, count) in enumerate(recent)]
    path = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        middle = (x1 + x2) / 2
        path += f"C{middle:.1f},{y1:.1f} {middle:.1f},{y2:.1f} {x2:.1f},{y2:.1f}"
    grid = "".join(
        f'<path d="M{left},{top + height * (4 - i) / 4}H{left + width}" stroke="#{LINE}" stroke-width=".7"/>'
        f'<text x="{left - 10}" y="{top + height * (4 - i) / 4 + 4}" text-anchor="end">{i * step}</text>'
        for i in range(5))
    labels = "".join(f'<text x="{points[i][0]:.1f}" y="{top + height + 22}" text-anchor="middle">'
                     f'{recent[i][0].strftime("%b")} {recent[i][0].day}</text>' for i in range(0, DAYS, 5))
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3"/>' for x, y in points)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 285" width="840" height="285" role="img" aria-label="{year} contributions in the last year, {repos} public repositories">
<g font-family="{FONT}" font-size="12" fill="#{MUTED}"><rect x=".5" y=".5" width="839" height="284" rx="8" fill="#{NAVY}" stroke="#{LINE}"/>
<text x="24" y="38" font-size="18" font-weight="600" fill="#{CYAN}">Contributions, last {DAYS} days</text>
<text x="816" y="38" font-size="15" text-anchor="end"><tspan fill="#{TEXT}" font-weight="700">{year}</tspan> in the last year · <tspan fill="#{TEXT}" font-weight="700">{repos}</tspan> public repositories</text>
{grid}{labels}
<path d="{path}V{top + height}H{left}Z" fill="#{CYAN}" fill-opacity=".1"/><path d="{path}" fill="none" stroke="#{CYAN}" stroke-width="2.5"/><g fill="#{TEXT}">{dots}</g></g></svg>
"""


CARDS = {
    "streak.svg": lambda: service_card(STREAK, "Longest Streak"),
    "languages.svg": lambda: service_card(LANGUAGES, "lang-name"),
    "activity.svg": activity_card,
}


def refresh(item):
    name, build = item
    try:
        (OUT / name).write_text(build(), encoding="utf-8", newline="\n")
        return True, f"updated {name}"
    except Exception as error:  # keep the last good copy
        return False, f"kept    {name}: {error}"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(refresh, CARDS.items()))
    print("\n".join(message for _, message in results))
    # Fail visibly only when nothing could be refreshed.
    sys.exit(0 if any(ok for ok, _ in results) else 1)
