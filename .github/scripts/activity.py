"""Render profile statistics from the contribution calendar visible to this repository."""

import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


def github_user(query, **variables):
    command = ["gh", "api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        command.extend(["-f", f"{key}={value}"])
    return json.loads(subprocess.check_output(command))["data"]["user"]


def contribution_days(login, now):
    user = github_user("query($login:String!){user(login:$login){createdAt}}", login=login)
    created = date.fromisoformat(user["createdAt"][:10])
    query = """
        query($login:String!, $start:DateTime!, $end:DateTime!) {
          user(login:$login) { contributionsCollection(from:$start, to:$end) {
            contributionCalendar { weeks { contributionDays { date contributionCount } } }
          } }
        }
    """
    counts = {}
    for year in range(created.year, now.year + 1):
        first = max(created, date(year, 1, 1))
        end = min(now, datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc))
        user = github_user(query, login=login, start=f"{first}T00:00:00Z", end=end.isoformat())
        weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
        for week in weeks:
            for entry in week["contributionDays"]:
                day = date.fromisoformat(entry["date"])
                if first <= day <= end.date():
                    counts[day] = entry["contributionCount"]
    return counts


def statistics(counts, today):
    active = sorted(day for day, count in counts.items() if count > 0)
    previous = None
    longest = current = 0
    for day in active:
        current = current + 1 if previous == day - timedelta(days=1) else 1
        longest = max(longest, current)
        previous = day
    if not active or active[-1] < today - timedelta(days=1):
        current = 0
    return sum(counts.values()), current, longest


def render(counts, today):
    recent = [today - timedelta(days=i) for i in reversed(range(31))]
    values = [counts.get(day, 0) for day in recent]
    top = max(2, 2 * ((max(values) + 1) // 2))
    xs = [54 + i * 22 for i in range(31)]
    points = " ".join(f"{x},{228 - value / top * 82:.1f}" for x, value in zip(xs, values))
    total, current, longest = statistics(counts, today)
    cards = []
    for x, label, value in [(38, "Beiträge insgesamt", total), (274, "Aktuelle Serie", current),
                            (510, "Längste Serie", longest)]:
        display = f"{value:,}".replace(",", ".")
        if label != "Beiträge insgesamt":
            display += " Tag" if value == 1 else " Tage"
        cards.append(f'<text x="{x}" y="38" class="label">{label}</text>'
                     f'<text x="{x}" y="80" class="value">{display}</text>')
    grid = []
    for y, value in [(146, top), (187, top // 2), (228, 0)]:
        grid.append(f'<path d="M54 {y}h660" stroke="#37535e"/>'
                    f'<text x="44" y="{y + 4}" text-anchor="end" class="tick">{value}</text>')
    dates = [f'<text x="{xs[i]}" y="253" text-anchor="middle" class="tick">'
             f'{recent[i]:%d.%m.}</text>' for i in (0, 10, 20, 30)]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="760" height="270" viewBox="0 0 760 270" role="img" aria-labelledby="title desc">
  <title id="title">GitHub-Statistik vom {today:%d.%m.%Y}</title>
  <desc id="desc">{total} Beiträge insgesamt. Aktuelle Serie: {current} Tage. Längste Serie: {longest} Tage. In den letzten 31 Tagen: {sum(values)} Beiträge.</desc>
  <style>text{{font-family:Arial,Helvetica,sans-serif}}.label{{font-size:16px;fill:#baD9d8}}.value{{font-size:34px;font-weight:bold;fill:#f1faf6}}.tick{{font-size:13px;fill:#b5cbc9}}</style>
  <rect width="760" height="270" rx="14" fill="#132c35"/>
  <path d="M24 99h712" stroke="#37535e"/>
  {''.join(cards)}
  <text x="38" y="127" class="label">Tägliche Beiträge · letzte 31 Tage</text>
  {''.join(grid)}
  <polygon points="54,228 {points} 714,228" fill="#62d7b1" fill-opacity=".16"/>
  <polyline points="{points}" fill="none" stroke="#81e8c1" stroke-width="3" stroke-linejoin="round"/>
  {''.join(dates)}
</svg>
"""


if __name__ == "__main__":
    now = datetime.now(timezone.utc)
    destination = Path(sys.argv[2])
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render(contribution_days(sys.argv[1], now), now.date()), encoding="utf-8")
