#!/usr/bin/env python3
"""Fetch GitHub contribution calendar and repository metadata into data/contributions.json."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "abhinavv-13")
FEATURED_REPOS = ["Q-RETIX-AI", "chopper", "Jobsy"]
DEFAULT_DESCRIPTIONS = {
    "Q-RETIX-AI": "AI-powered pharmaceutical intelligence platform for drug discovery and clinical research analytics.",
    "chopper": "Turn long YouTube livestreams into viral 1080p vertical clips with automated facecam tracking and karaoke subtitles.",
    "Jobsy": "Real-time LinkedIn and Indeed job extraction workbench powered by Puppeteer and SSE.",
}

ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "data" / "contributions.json"


def http_get(url: str, headers: dict[str, str] | None = None) -> str:
    req_headers = {"User-Agent": "abhinavv-13-readme-builder/1.0"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_github_api(path: str) -> dict | list:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return json.loads(http_get(f"https://api.github.com{path}", headers=headers))


def fetch_contributions_html(username: str) -> tuple[int, list[dict]]:
    html = http_get(f"https://github.com/users/{username}/contributions")

    total_match = re.search(r"(\d[\d,]*)\s+contributions?\s+in the last year", html)
    total_reported = int(total_match.group(1).replace(",", "")) if total_match else 0

    # Map tooltip id -> contribution count
    tip_counts: dict[str, int] = {}
    for cid, text in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>', html):
        if text.strip().startswith("No contributions"):
            tip_counts[cid] = 0
        else:
            m = re.match(r"(\d[\d,]*)\s+contribution", text.strip())
            tip_counts[cid] = int(m.group(1).replace(",", "")) if m else 0

    # Parse every day cell
    days: list[dict] = []
    for tag in re.findall(r'<td[^>]*class="ContributionCalendar-day"[^>]*>', html):
        date_m = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        level_m = re.search(r'data-level="(\d)"', tag)
        id_m = re.search(r'id="([^"]+)"', tag)
        if not date_m or not level_m:
            continue
        day_str = date_m.group(1)
        level = int(level_m.group(1))
        cid = id_m.group(1) if id_m else ""
        count = tip_counts.get(cid, 0)
        if count == 0 and level > 0 and cid not in tip_counts:
            count = level
        days.append({"date": day_str, "count": count, "level": level})

    days.sort(key=lambda d: d["date"])
    total = total_reported or sum(d["count"] for d in days)
    return total, days


def compute_metrics(days: list[dict]) -> dict:
    if not days:
        return {
            "active_days": 0,
            "current_streak": 0,
            "longest_streak": 0,
            "busiest_day": {"date": "", "count": 0, "label": "—"},
            "months": [],
            "best_month": {"month": "", "label": "—", "count": 0},
        }

    active_days = sum(1 for d in days if d["count"] > 0)

    # Longest streak
    longest = 0
    running = 0
    for d in days:
        if d["count"] > 0:
            running += 1
            if running > longest:
                longest = running
        else:
            running = 0

    # Current streak (ending at latest date or the day before if latest is 0)
    current = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["count"] > 0:
        current += 1
        idx -= 1

    # Busiest day
    busiest = max(days, key=lambda d: (d["count"], d["date"]))
    b_dt = datetime.strptime(busiest["date"], "%Y-%m-%d")
    busiest_day = {
        "date": busiest["date"],
        "count": busiest["count"],
        "label": b_dt.strftime("%b %d").replace(" 0", " "),
    }

    # Monthly aggregation across the trailing 12 calendar months ending at latest day
    end_dt = datetime.strptime(days[-1]["date"], "%Y-%m-%d").date()
    month_totals: dict[str, int] = defaultdict(int)
    for d in days:
        month_totals[d["date"][:7]] += d["count"]

    months_list = []
    # Build exact 12-month sequence ending at end_dt's month
    y, m = end_dt.year, end_dt.month
    keys = []
    for _ in range(12):
        keys.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    keys.reverse()

    for key in keys:
        dt = datetime.strptime(key + "-01", "%Y-%m-%d")
        months_list.append(
            {
                "month": key,
                "label": dt.strftime("%b"),
                "count": month_totals.get(key, 0),
            }
        )

    best_month = max(months_list, key=lambda x: (x["count"], x["month"])) if months_list else {"month": "", "label": "—", "count": 0}

    return {
        "active_days": active_days,
        "current_streak": current,
        "longest_streak": longest,
        "busiest_day": busiest_day,
        "months": months_list,
        "best_month": best_month,
    }


def fetch_repos(username: str) -> list[dict]:
    all_repos = fetch_github_api(f"/users/{username}/repos?per_page=100&sort=updated")
    by_name = {r["name"].lower(): r for r in all_repos}
    result = []
    for name in FEATURED_REPOS:
        raw = by_name.get(name.lower())
        if raw:
            desc = (raw.get("description") or "").strip() or DEFAULT_DESCRIPTIONS.get(raw["name"], "")
            result.append(
                {
                    "name": raw["name"],
                    "description": desc,
                    "language": raw.get("language") or "Code",
                    "stars": raw.get("stargazers_count", 0),
                    "forks": raw.get("forks_count", 0),
                    "url": raw.get("html_url", f"https://github.com/{username}/{name}"),
                    "updated_at": raw.get("updated_at", ""),
                }
            )
        else:
            result.append(
                {
                    "name": name,
                    "description": DEFAULT_DESCRIPTIONS.get(name, ""),
                    "language": "Code",
                    "stars": 0,
                    "forks": 0,
                    "url": f"https://github.com/{username}/{name}",
                    "updated_at": "",
                }
            )
    return result


def main() -> None:
    user = fetch_github_api(f"/users/{USERNAME}")
    total_contributions, days = fetch_contributions_html(USERNAME)
    metrics = compute_metrics(days)
    repos = fetch_repos(USERNAME)
    all_repos = fetch_github_api(f"/users/{USERNAME}/repos?per_page=100")
    total_stars = sum(r.get("stargazers_count", 0) for r in all_repos)

    payload = {
        "username": USERNAME,
        "display_name": user.get("name") or USERNAME,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "user": {
            "public_repos": user.get("public_repos", len(all_repos)),
            "followers": user.get("followers", 0),
            "following": user.get("following", 0),
            "total_stars": total_stars,
        },
        "total_contributions": total_contributions,
        **metrics,
        "repos": repos,
        "days": days,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {OUT_PATH} | total={total_contributions} | active={metrics['active_days']} "
        f"| longest_streak={metrics['longest_streak']} | busiest={metrics['busiest_day']}"
    )


if __name__ == "__main__":
    main()
