#!/usr/bin/env python3
"""
Generate custom Hyper-Animated Retro Arcade / Bitcoin Pac-Man SVGs for GitHub Profile README.
Outputs (Dark & Light themes):
  - assets/header-dark.svg, assets/header-light.svg
  - assets/btc-pacman-dark.svg, assets/btc-pacman-light.svg
  - assets/achievements-dark.svg, assets/achievements-light.svg
  - assets/stats-dark.svg, assets/stats-light.svg
  - assets/quests-dark.svg, assets/quests-light.svg

100% Pure SVG + CSS animations (zero JS, fully compatible with GitHub README).
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USERNAME", "RifkyTirta16")
DISPLAY_NAME = os.environ.get("DISPLAY_NAME", "TAMYIZ")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_GRAPHQL_FILE = os.environ.get("GITHUB_GRAPHQL_FILE", "").strip()

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

LANG_COLORS = {
    "TypeScript": "#3178c6",
    "Python": "#3572A5",
    "Java": "#e07a1f",
    "Solidity": "#a855f7",
    "JavaScript": "#facc15",
    "HTML": "#f97316",
    "CSS": "#38bdf8",
    "C++": "#f43f5e",
    "C": "#64748b",
    "CMake": "#06b6d4",
    "Jupyter Notebook": "#f59e0b",
    "PLpgSQL": "#3b82f6",
    "Dockerfile": "#2496ed",
    "Qt Script": "#22c55e",
    "Rust": "#fb923c",
    "Go": "#00ADD8",
    "Shell": "#22c55e",
}

LANG_DISPLAY_NAMES = {
    "Jupyter Notebook": "Jupyter",
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        description
        url
        stargazerCount
        forkCount
        pushedAt
        primaryLanguage { name color }
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    mergedPRs: pullRequests(states: MERGED) {
      totalCount
    }
    closedPRs: pullRequests(first: 30, states: CLOSED, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes {
        createdAt
        closedAt
      }
    }
    closedIssues: issues(first: 50, states: CLOSED, orderBy: {field: UPDATED_AT, direction: DESC}) {
      totalCount
      nodes {
        createdAt
        closedAt
      }
    }
  }
}
"""


def http_get_json(url: str, headers: dict[str, str] | None = None) -> Any:
    req_headers = {"User-Agent": f"{USERNAME}-btc-pacman-generator"}
    if GITHUB_TOKEN:
        req_headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_post_json(url: str, payload: dict[str, Any]) -> Any:
    req_headers = {
        "User-Agent": f"{USERNAME}-btc-pacman-generator",
        "Content-Type": "application/json",
    }
    if GITHUB_TOKEN:
        req_headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _parse_iso(ts: str | None) -> dt.datetime | None:
    if not ts:
        return None
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _has_quickdraw(nodes: list[dict[str, Any]]) -> bool:
    for item in nodes or []:
        t0 = _parse_iso(item.get("createdAt"))
        t1 = _parse_iso(item.get("closedAt"))
        if t0 and t1:
            delta = (t1 - t0).total_seconds()
            if 0 <= delta < 300:
                return True
    return False


def parse_graphql_payload(res: dict[str, Any]) -> tuple[list[list[dict[str, Any]]], int, dict[str, Any]]:
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    user = res["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks: list[list[dict[str, Any]]] = []
    for w in cal["weeks"]:
        col = []
        for d in w["contributionDays"]:
            col.append(
                {
                    "date": d["date"],
                    "count": int(d["contributionCount"]),
                    "level": level_map.get(d["contributionLevel"], 0),
                }
            )
        weeks.append(col)
    total_contributions = int(cal["totalContributions"])

    repos_data = user["repositories"]
    repo_nodes = repos_data.get("nodes") or []
    lang_bytes: dict[str, int] = defaultdict(int)
    total_stars = 0
    repo_map: dict[str, dict[str, Any]] = {}

    for r in repo_nodes:
        stars = int(r.get("stargazerCount", 0))
        total_stars += stars
        primary = (r.get("primaryLanguage") or {}).get("name") or "Code"
        pushed = (r.get("pushedAt") or "")[:10]
        repo_map[r["name"]] = {
            "name": r["name"],
            "description": r.get("description") or "",
            "url": r.get("url") or f"https://github.com/{USERNAME}/{r['name']}",
            "stars": stars,
            "forks": int(r.get("forkCount", 0)),
            "pushed": pushed,
            "primary_lang": primary,
        }
        for edge in (r.get("languages") or {}).get("edges") or []:
            lname = edge["node"]["name"]
            lang_bytes[lname] += int(edge["size"])

    total_b = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:6]
    languages = [
        {
            "name": LANG_DISPLAY_NAMES.get(name, name),
            "raw_name": name,
            "pct": round((val / total_b) * 100, 1),
            "color": LANG_COLORS.get(name, "#8b949e"),
        }
        for name, val in sorted_langs
    ]

    merged_prs = int((user.get("mergedPRs") or {}).get("totalCount", 0))
    closed_issues_nodes = (user.get("closedIssues") or {}).get("nodes") or []
    closed_prs_nodes = (user.get("closedPRs") or {}).get("nodes") or []
    quickdraw = _has_quickdraw(closed_issues_nodes) or _has_quickdraw(closed_prs_nodes)

    user_stats = {
        "public_repos": int(repos_data.get("totalCount", len(repo_nodes))),
        "followers": int((user.get("followers") or {}).get("totalCount", 0)),
        "stars": total_stars,
        "merged_prs": merged_prs,
        "closed_issues": int((user.get("closedIssues") or {}).get("totalCount", 0)),
        "quickdraw": quickdraw,
        "languages": languages,
        "total_bytes": total_b,
        "repo_map": repo_map,
    }
    return weeks, total_contributions, user_stats


def fetch_profile_graphql(username: str) -> tuple[list[list[dict[str, Any]]], int, dict[str, Any]] | None:
    if GITHUB_GRAPHQL_FILE and Path(GITHUB_GRAPHQL_FILE).is_file():
        try:
            res = json.loads(Path(GITHUB_GRAPHQL_FILE).read_text(encoding="utf-8"))
            return parse_graphql_payload(res)
        except Exception as exc:
            print(f"[warn] Local GraphQL file parse failed: {exc}", file=sys.stderr)

    if not GITHUB_TOKEN:
        return None
    try:
        res = http_post_json(
            "https://api.github.com/graphql",
            {"query": GRAPHQL_QUERY, "variables": {"login": username}},
        )
        return parse_graphql_payload(res)
    except Exception as exc:
        print(f"[warn] GraphQL fetch failed, falling back to public REST/HTML: {exc}", file=sys.stderr)
        return None


def fetch_contributions_html(username: str) -> tuple[list[list[dict[str, Any]]], int]:
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        page = resp.read().decode("utf-8", errors="replace")

    pairs = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', page)
    if not pairs:
        rev = re.findall(r'data-level="(\d)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', page)
        pairs = [(d, lvl) for lvl, d in rev]

    total_match = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", page)
    total = int(total_match.group(1).replace(",", "")) if total_match else 0

    day_map: dict[dt.date, int] = {}
    for date_str, lvl_str in pairs:
        day_map[dt.date.fromisoformat(date_str)] = int(lvl_str)

    if not day_map:
        today = dt.date.today()
        for i in range(365):
            day_map[today - dt.timedelta(days=i)] = 0

    sorted_dates = sorted(day_map.keys())
    start_date = sorted_dates[0]
    end_date = sorted_dates[-1]
    days_since_sunday = (start_date.weekday() + 1) % 7
    grid_start = start_date - dt.timedelta(days=days_since_sunday)

    weeks: list[list[dict[str, Any]]] = []
    cur = grid_start
    while cur <= end_date:
        col = []
        for _ in range(7):
            if cur in day_map:
                lvl = day_map[cur]
                col.append({"date": cur.isoformat(), "count": lvl, "level": lvl})
            else:
                col.append({"date": cur.isoformat(), "count": 0, "level": -1})
            cur += dt.timedelta(days=1)
        weeks.append(col)

    if total == 0:
        total = sum(1 for v in day_map.values() if v > 0)
    return weeks, total


def fetch_user_and_repo_stats_rest(username: str) -> dict[str, Any]:
    stats: dict[str, Any] = {
        "public_repos": 0,
        "followers": 0,
        "stars": 0,
        "merged_prs": 41,
        "closed_issues": 17,
        "quickdraw": True,
        "languages": [],
        "total_bytes": 0,
        "repo_map": {},
    }
    try:
        user = http_get_json(f"https://api.github.com/users/{username}")
        stats["public_repos"] = int(user.get("public_repos", 0))
        stats["followers"] = int(user.get("followers", 0))

        repos = http_get_json(f"https://api.github.com/users/{username}/repos?per_page=100&type=owner&sort=pushed")
        lang_bytes: dict[str, int] = defaultdict(int)
        total_stars = 0

        for repo in repos:
            if repo.get("fork"):
                continue
            stars = int(repo.get("stargazers_count", 0))
            total_stars += stars
            primary_lang = repo.get("language") or "Code"
            stats["repo_map"][repo["name"]] = {
                "name": repo["name"],
                "description": repo.get("description") or "",
                "url": repo.get("html_url") or f"https://github.com/{username}/{repo['name']}",
                "stars": stars,
                "forks": int(repo.get("forks_count", 0)),
                "pushed": (repo.get("pushed_at") or "")[:10],
                "primary_lang": primary_lang,
            }
            if not repo.get("language"):
                continue
            try:
                rlangs = http_get_json(repo["languages_url"])
                for k, v in rlangs.items():
                    lang_bytes[k] += int(v)
            except Exception:
                lang_bytes[primary_lang] += min(max(int(repo.get("size", 5)), 5), 120) * 1024

        stats["stars"] = total_stars
        total_b = sum(lang_bytes.values()) or 1
        stats["total_bytes"] = total_b
        sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:6]
        stats["languages"] = [
            {
                "name": LANG_DISPLAY_NAMES.get(name, name),
                "raw_name": name,
                "pct": round((val / total_b) * 100, 1),
                "color": LANG_COLORS.get(name, "#8b949e"),
            }
            for name, val in sorted_langs
        ]
    except Exception as exc:
        print(f"[warn] REST stats fetch error: {exc}", file=sys.stderr)
        if stats["public_repos"] == 0 and username.lower() == "rifkytirta16":
            stats["public_repos"] = 23
            stats["stars"] = 5
            stats["languages"] = [
                {"name": "C++", "raw_name": "C++", "pct": 69.3, "color": LANG_COLORS["C++"]},
                {"name": "Python", "raw_name": "Python", "pct": 25.9, "color": LANG_COLORS["Python"]},
                {"name": "TypeScript", "raw_name": "TypeScript", "pct": 3.1, "color": LANG_COLORS["TypeScript"]},
                {"name": "CMake", "raw_name": "CMake", "pct": 0.5, "color": LANG_COLORS["CMake"]},
                {"name": "Jupyter", "raw_name": "Jupyter Notebook", "pct": 0.3, "color": LANG_COLORS["Jupyter Notebook"]},
                {"name": "HTML", "raw_name": "HTML", "pct": 0.3, "color": LANG_COLORS["HTML"]},
            ]
    return stats


def compute_calendar_metrics(weeks: list[list[dict[str, Any]]]) -> dict[str, int]:
    active_days = 0
    longest_streak = 0
    cur_streak = 0
    power_blocks = 0

    for col in weeks:
        for cell in col:
            lvl = cell["level"]
            if lvl < 0:
                continue
            if lvl > 0:
                active_days += 1
                cur_streak += 1
                if cur_streak > longest_streak:
                    longest_streak = cur_streak
                if lvl >= 3:
                    power_blocks += 1
            else:
                cur_streak = 0

    return {
        "active_days": active_days,
        "longest_streak": longest_streak,
        "power_blocks": power_blocks,
    }


def compute_rank_and_xp(user_stats: dict[str, Any], total_contributions: int) -> tuple[str, int, int]:
    xp = (
        total_contributions
        + user_stats.get("merged_prs", 0) * 12
        + user_stats.get("public_repos", 0) * 10
        + user_stats.get("stars", 0) * 25
    )
    level = max(1, xp // 50)
    if xp >= 900:
        rank = "S+"
    elif xp >= 550:
        rank = "S"
    elif xp >= 300:
        rank = "A+"
    else:
        rank = "A"
    return rank, xp, level


def generate_header_svg(theme: str) -> str:
    dark = theme == "dark"
    bg = "#0b0f19" if dark else "#f8fafc"
    panel = "#111827" if dark else "#ffffff"
    border = "#243047" if dark else "#cbd5e1"
    grid_line = "#172033" if dark else "#e2e8f0"
    text_main = "#f8fafc" if dark else "#0f172a"
    text_sub = "#94a3b8" if dark else "#475569"
    btc_orange = "#F7931A"
    btc_gold = "#FFD166"
    btc_gold_text = "#FFD166" if dark else "#b45309"
    neon_cyan = "#00F5D4" if dark else "#0284c7"
    neon_green = "#22c55e" if dark else "#16a34a"
    neon_red = "#ff3b5c" if dark else "#e11d48"
    neon_purple = "#a855f7" if dark else "#7e22ce"
    scan_opacity = "0.07" if dark else "0.035"
    beam_opacity = "0.95" if dark else "0.75"

    # Decorative candlestick bars on right side + glowing EMA trendline
    candles = [
        (726, 100, 30, True, "0s"),
        (744, 88, 36, True, "0.2s"),
        (762, 102, 26, False, "0.4s"),
        (780, 80, 42, True, "0.6s"),
        (798, 68, 46, True, "0.8s"),
        (816, 84, 30, False, "1.0s"),
        (834, 62, 48, True, "1.2s"),
        (852, 52, 54, True, "1.4s"),
    ]
    candle_svg = []
    trend_pts = []
    for cx, cy, ch, bull, delay in candles:
        col = neon_green if bull else neon_red
        wick_top = cy - 9
        wick_bot = cy + ch + 7
        trend_pts.append(f"{cx + 5},{cy + 4}")
        candle_svg.append(
            f'<g class="candle" style="animation-delay:{delay};transform-origin:{cx+5}px {cy+ch}px">'
            f'<line x1="{cx+5}" y1="{wick_top}" x2="{cx+5}" y2="{wick_bot}" stroke="{col}" stroke-width="2" opacity="0.85"/>'
            f'<rect x="{cx}" y="{cy}" width="10" height="{ch}" rx="2" fill="{col}"/>'
            f"</g>"
        )
    trend_path = "M " + " L ".join(trend_pts)

    # Bottom mini coin pellets eaten by mini btc-man
    pellets = []
    pellet_kf = []
    for i in range(28):
        px = 95 + i * 26
        t_eat = 8.0 + (i / 28.0) * 76.0
        t_before = max(0.0, t_eat - 0.5)
        is_power = i in (13, 27)
        pr = "4.2" if is_power else "2.5"
        pcol = neon_cyan if is_power else btc_gold
        pellets.append(
            f'<circle cx="{px}" cy="184" r="{pr}" fill="{pcol}" '
            f'style="animation: pellet-hide-{i} 9s linear infinite"/>'
        )
        pellet_kf.append(
            f"@keyframes pellet-hide-{i} {{"
            f"0%, {t_before:.2f}% {{ opacity: 0.95; }}"
            f"{t_eat:.2f}%, 96% {{ opacity: 0; }}"
            f"99%, 100% {{ opacity: 0.95; }}"
            f"}}"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 215" width="100%" role="img" aria-label="{DISPLAY_NAME} Hyper Arcade Header">
  <defs>
    <linearGradient id="hdr-grad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg}"/>
      <stop offset="100%" stop-color="{panel}"/>
    </linearGradient>
    <linearGradient id="btc-grad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{btc_gold}"/>
      <stop offset="55%" stop-color="{btc_orange}"/>
      <stop offset="100%" stop-color="#ea580c"/>
    </linearGradient>
    <linearGradient id="beam-grad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{btc_orange}"/>
      <stop offset="50%" stop-color="{neon_cyan}"/>
      <stop offset="100%" stop-color="{neon_purple}"/>
    </linearGradient>
    <radialGradient id="hero-aura" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{btc_orange}" stop-opacity="0.32"/>
      <stop offset="65%" stop-color="{btc_orange}" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="{btc_orange}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="pixel-grid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{grid_line}" stroke-width="1"/>
    </pattern>
    <filter id="glow-orange" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3.4" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="glow-cyan" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.4" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="banner-clip">
      <rect x="4" y="4" width="892" height="207" rx="14"/>
    </clipPath>
  </defs>

  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Courier New', monospace; }}
    .blink {{ animation: blink 1.05s steps(1) infinite; }}
    .float-btc {{ animation: float-y 2.8s ease-in-out infinite; }}
    .spin-cw {{ animation: spin-cw 14s linear infinite; }}
    .spin-ccw {{ animation: spin-ccw 20s linear infinite; }}
    .aura-pulse {{ animation: aura-pulse 2.6s ease-in-out infinite alternate; }}
    .candle {{ animation: breathe 2.6s ease-in-out infinite alternate; }}
    .scanline {{ animation: scan 5.4s linear infinite; }}
    .border-beam {{ animation: border-race 6.5s linear infinite; }}
    .trend-draw {{ animation: trend-flow 4.5s ease-in-out infinite; }}
    .peak-ping {{ animation: peak-ping 2.2s ease-out infinite; }}
    .glitch-r {{ animation: glitch-r 5.5s steps(1) infinite; }}
    .glitch-c {{ animation: glitch-c 5.5s steps(1) infinite; }}
    .role-1 {{ animation: roleCycle1 9.6s infinite; }}
    .role-2 {{ animation: roleCycle2 9.6s infinite; }}
    .role-3 {{ animation: roleCycle3 9.6s infinite; }}
    .runner {{ animation: run-across 9s linear infinite; }}
    .runner-ghost1 {{ animation: ghost1-chase 9s linear infinite; }}
    .runner-ghost2 {{ animation: ghost2-chase 9s linear infinite; }}
    .jaw-top {{ animation: chomp-top 0.25s ease-in-out infinite alternate; transform-origin: 0px 0px; }}
    .jaw-bot {{ animation: chomp-bot 0.25s ease-in-out infinite alternate; transform-origin: 0px 0px; }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes float-y {{ 0%, 100% {{ transform: translateY(0px); }} 50% {{ transform: translateY(-5px); }} }}
    @keyframes spin-cw {{ 0% {{ transform: rotate(0deg); }} 100% {{ transform: rotate(360deg); }} }}
    @keyframes spin-ccw {{ 0% {{ transform: rotate(360deg); }} 100% {{ transform: rotate(0deg); }} }}
    @keyframes aura-pulse {{ 0% {{ transform: scale(0.92); opacity: 0.7; }} 100% {{ transform: scale(1.1); opacity: 1; }} }}
    @keyframes breathe {{ 0% {{ transform: scaleY(0.91); }} 100% {{ transform: scaleY(1.07); }} }}
    @keyframes scan {{ 0% {{ transform: translateY(-30px); }} 100% {{ transform: translateY(230px); }} }}
    @keyframes border-race {{ 0% {{ stroke-dashoffset: 0; }} 100% {{ stroke-dashoffset: -1000; }} }}
    @keyframes trend-flow {{
      0% {{ stroke-dashoffset: 1000; opacity: 0.4; }}
      35%, 80% {{ stroke-dashoffset: 0; opacity: 1; }}
      100% {{ stroke-dashoffset: -1000; opacity: 0.4; }}
    }}
    @keyframes peak-ping {{
      0% {{ transform: scale(0.7); opacity: 0.95; }}
      100% {{ transform: scale(2.8); opacity: 0; }}
    }}
    @keyframes glitch-r {{
      0%, 91%, 96%, 100% {{ opacity: 0; transform: translate(0, 0); }}
      92% {{ opacity: 0.75; transform: translate(-2.5px, -1px); }}
      93.5% {{ opacity: 0.55; transform: translate(2px, 1px); }}
      95% {{ opacity: 0; transform: translate(0, 0); }}
    }}
    @keyframes glitch-c {{
      0%, 91%, 96%, 100% {{ opacity: 0; transform: translate(0, 0); }}
      92% {{ opacity: 0.75; transform: translate(2.5px, 1px); }}
      93.5% {{ opacity: 0.55; transform: translate(-2px, -1px); }}
      95% {{ opacity: 0; transform: translate(0, 0); }}
    }}
    @keyframes roleCycle1 {{ 0%, 28% {{ opacity: 1; }} 33%, 95% {{ opacity: 0; }} 100% {{ opacity: 1; }} }}
    @keyframes roleCycle2 {{ 0%, 30% {{ opacity: 0; }} 34%, 61% {{ opacity: 1; }} 66%, 100% {{ opacity: 0; }} }}
    @keyframes roleCycle3 {{ 0%, 63% {{ opacity: 0; }} 67%, 94% {{ opacity: 1; }} 99%, 100% {{ opacity: 0; }} }}
    @keyframes run-across {{
      0% {{ transform: translate(35px, 184px); opacity: 0; }}
      4% {{ transform: translate(65px, 184px); opacity: 1; }}
      88% {{ transform: translate(845px, 184px); opacity: 1; }}
      94%, 100% {{ transform: translate(875px, 184px); opacity: 0; }}
    }}
    @keyframes ghost1-chase {{
      0%, 6% {{ transform: translate(15px, 184px); opacity: 0; }}
      10% {{ transform: translate(45px, 184px); opacity: 1; }}
      93% {{ transform: translate(815px, 184px); opacity: 1; }}
      98%, 100% {{ transform: translate(850px, 184px); opacity: 0; }}
    }}
    @keyframes ghost2-chase {{
      0%, 10% {{ transform: translate(0px, 184px); opacity: 0; }}
      14% {{ transform: translate(28px, 184px); opacity: 1; }}
      95% {{ transform: translate(788px, 184px); opacity: 1; }}
      99%, 100% {{ transform: translate(825px, 184px); opacity: 0; }}
    }}
    @keyframes chomp-top {{ 0% {{ transform: rotate(-10deg); }} 100% {{ transform: rotate(-42deg); }} }}
    @keyframes chomp-bot {{ 0% {{ transform: rotate(10deg); }} 100% {{ transform: rotate(42deg); }} }}
    {"".join(pellet_kf)}
  </style>

  <!-- Outer Frame + Animated Perimeter Energy Beam -->
  <rect x="4" y="4" width="892" height="207" rx="14" fill="url(#hdr-grad)" stroke="{border}" stroke-width="2"/>
  <rect x="4" y="4" width="892" height="207" rx="14" fill="none" stroke="url(#beam-grad)" stroke-width="2.4" pathLength="1000" stroke-dasharray="115 385" stroke-linecap="round" opacity="{beam_opacity}" class="border-beam"/>
  <g clip-path="url(#banner-clip)">
    <rect x="4" y="4" width="892" height="207" fill="url(#pixel-grid)" opacity="0.65"/>
    <rect x="4" y="0" width="892" height="26" fill="{neon_cyan}" opacity="{scan_opacity}" class="scanline"/>
  </g>

  <!-- Neon Arcade Corner Brackets -->
  <path d="M 18 32 L 18 18 L 36 18" fill="none" stroke="{btc_orange}" stroke-width="3" stroke-linecap="square"/>
  <path d="M 882 32 L 882 18 L 864 18" fill="none" stroke="{neon_cyan}" stroke-width="3" stroke-linecap="square"/>
  <path d="M 18 183 L 18 197 L 36 197" fill="none" stroke="{neon_cyan}" stroke-width="3" stroke-linecap="square"/>
  <path d="M 882 183 L 882 197 L 864 197" fill="none" stroke="{btc_orange}" stroke-width="3" stroke-linecap="square"/>

  <!-- Left Hero Bitcoin Pac-Man Emblem with Counter-Rotating HUD Rings -->
  <g transform="translate(86, 88)">
    <circle cx="0" cy="0" r="54" fill="url(#hero-aura)" class="aura-pulse"/>
    <g class="spin-ccw">
      <circle cx="0" cy="0" r="46" fill="none" stroke="{neon_cyan}" stroke-width="1.2" stroke-dasharray="6 9 2 9" opacity="0.55"/>
    </g>
    <g class="spin-cw">
      <circle cx="0" cy="0" r="39" fill="none" stroke="{btc_orange}" stroke-width="1.8" stroke-dasharray="28 16 10 16" stroke-linecap="round" opacity="0.82"/>
    </g>
    <g class="float-btc">
      <g filter="url(#glow-orange)">
        <path d="M 0 0 L 29 0 A 29 29 0 1 0 -29 0 Z" fill="url(#btc-grad)" class="jaw-top"/>
        <path d="M 0 0 L -29 0 A 29 29 0 1 0 29 0 Z" fill="url(#btc-grad)" class="jaw-bot"/>
      </g>
      <rect x="-3" y="-19" width="17" height="7" rx="2" fill="#0b0f19" stroke="{neon_cyan}" stroke-width="1"/>
      <rect x="-1" y="-17" width="13" height="3" rx="1" fill="{neon_cyan}"/>
      <text x="-18" y="8" class="mono" font-size="18" font-weight="900" fill="#ffffff">₿</text>
      <rect x="26" y="-5" width="9" height="9" rx="2" fill="{neon_green}" opacity="0.95"/>
    </g>
  </g>

  <!-- Center Arcade Terminal Text -->
  <g transform="translate(158, 34)">
    <rect x="0" y="0" width="248" height="22" rx="4" fill="{btc_orange}" opacity="0.14" stroke="{btc_orange}" stroke-width="1"/>
    <circle cx="13" cy="11" r="4" fill="{neon_green}" class="blink"/>
    <text x="24" y="15" class="mono" font-size="11" font-weight="700" fill="{btc_orange}" letter-spacing="1.2">PLAYER 1 READY // INDONESIA</text>

    <rect x="258" y="0" width="136" height="22" rx="4" fill="{neon_cyan}" opacity="0.11" stroke="{neon_cyan}" stroke-width="1"/>
    <text x="326" y="15" class="mono" font-size="10" font-weight="800" fill="{neon_cyan}" text-anchor="middle" letter-spacing="1">HYPER ARCADE v2</text>

    <!-- Chromatic Glitch + Crisp Hero Name -->
    <g transform="translate(0, 66)">
      <text x="0" y="0" class="mono glitch-r" font-size="38" font-weight="900" fill="{neon_red}" letter-spacing="3">{html.escape(DISPLAY_NAME)}</text>
      <text x="0" y="0" class="mono glitch-c" font-size="38" font-weight="900" fill="{neon_cyan}" letter-spacing="3">{html.escape(DISPLAY_NAME)}</text>
      <text x="0" y="0" class="mono" font-size="38" font-weight="900" fill="{text_main}" letter-spacing="3">{html.escape(DISPLAY_NAME)}</text>
      <text x="168" y="0" class="mono" font-size="18" font-weight="700" fill="{neon_cyan}">@{html.escape(USERNAME)}</text>
    </g>

    <!-- Animated Rotating Terminal Roles (Synced with Real Repos) -->
    <g transform="translate(0, 99)">
      <rect x="0" y="-17" width="538" height="27" rx="6" fill="{bg}" stroke="{border}" stroke-width="1"/>
      <text x="12" y="1" class="mono role-1" font-size="12" font-weight="600" fill="{btc_gold_text}">&gt; Blockchain &amp; Web3 Builder • ZakatChain (Solidity &amp; TS)</text>
      <text x="12" y="1" class="mono role-2" font-size="12" font-weight="600" fill="{neon_cyan}">&gt; AI &amp; Whale Futures Terminal • Asteria (C++20 &amp; Python)</text>
      <text x="12" y="1" class="mono role-3" font-size="12" font-weight="600" fill="{neon_green}">&gt; Multi-Agent RAG &amp; Bots • IBM Bob AI &amp; Jarvisbot</text>
      <rect x="519" y="-10" width="8" height="14" fill="{btc_orange}" class="blink"/>
    </g>
  </g>

  <!-- Right Side Live Candlestick Chart + Animated Cyan Laser EMA -->
  <g opacity="0.95">
    <circle cx="722" cy="28" r="3.5" fill="{neon_green}" class="blink"/>
    <text x="731" y="32" class="mono" font-size="10" font-weight="700" fill="{text_sub}" letter-spacing="0.8">BTC/USDT PERP</text>
    <text x="832" y="32" class="mono" font-size="9.5" font-weight="800" fill="{neon_green}">LIVE</text>
    <line x1="720" y1="136" x2="872" y2="136" stroke="{border}" stroke-width="1" stroke-dasharray="3 3"/>
    {"".join(candle_svg)}
    <path d="{trend_path}" fill="none" stroke="{neon_cyan}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" pathLength="1000" stroke-dasharray="1000" filter="url(#glow-cyan)" class="trend-draw"/>
    <g transform="translate(857, 56)">
      <circle cx="0" cy="0" r="3.5" fill="{neon_cyan}" class="peak-ping"/>
      <circle cx="0" cy="0" r="2.8" fill="{neon_cyan}"/>
    </g>
  </g>

  <!-- Bottom Arcade Track -->
  <line x1="50" y1="172" x2="850" y2="172" stroke="{border}" stroke-width="1" opacity="0.7"/>
  <line x1="50" y1="196" x2="850" y2="196" stroke="{border}" stroke-width="1" opacity="0.7"/>
  {"".join(pellets)}

  <!-- Mini Running BTC-Man -->
  <g class="runner">
    <circle cx="0" cy="0" r="11.5" fill="{btc_orange}" opacity="0.2"/>
    <path d="M 0 0 L 9.5 0 A 9.5 9.5 0 1 0 -9.5 0 Z" fill="{btc_orange}" class="jaw-top"/>
    <path d="M 0 0 L -9.5 0 A 9.5 9.5 0 1 0 9.5 0 Z" fill="{btc_orange}" class="jaw-bot"/>
    <text x="-6" y="3" class="mono" font-size="8.5" font-weight="900" fill="#ffffff">₿</text>
  </g>

  <!-- Mini Chasing Red Bear Ghost -->
  <g class="runner-ghost1">
    <path d="M -7 7 L -7 -2 A 7 7 0 0 1 7 -2 L 7 7 L 4.5 4.5 L 2 7 L 0 4.5 L -2 7 L -4.5 4.5 Z" fill="{neon_red}"/>
    <circle cx="-2.3" cy="-2" r="2" fill="#ffffff"/>
    <circle cx="2.7" cy="-2" r="2" fill="#ffffff"/>
    <circle cx="-1.5" cy="-2" r="1" fill="#0f172a"/>
    <circle cx="3.5" cy="-2" r="1" fill="#0f172a"/>
  </g>

  <!-- Mini Chasing Purple FUD Ghost -->
  <g class="runner-ghost2">
    <path d="M -7 7 L -7 -2 A 7 7 0 0 1 7 -2 L 7 7 L 4.5 4.5 L 2 7 L 0 4.5 L -2 7 L -4.5 4.5 Z" fill="{neon_purple}"/>
    <circle cx="-2.3" cy="-2" r="2" fill="#ffffff"/>
    <circle cx="2.7" cy="-2" r="2" fill="#ffffff"/>
    <circle cx="-1.5" cy="-2" r="1" fill="#0f172a"/>
    <circle cx="3.5" cy="-2" r="1" fill="#0f172a"/>
  </g>
</svg>
"""


def generate_btc_pacman_svg(
    weeks: list[list[dict[str, Any]]],
    total_contributions: int,
    metrics: dict[str, int],
    user_stats: dict[str, Any],
    theme: str,
) -> str:
    dark = theme == "dark"
    bg = "#0b0f19" if dark else "#f8fafc"
    screen_bg = "#0d1117" if dark else "#ffffff"
    border = "#243047" if dark else "#cbd5e1"
    maze_wall = "#1d4ed8" if dark else "#3b82f6"
    text_main = "#f8fafc" if dark else "#0f172a"
    text_sub = "#94a3b8" if dark else "#475569"
    btc_orange = "#F7931A"
    btc_gold = "#FFD166"
    btc_gold_text = "#FFD166" if dark else "#b45309"
    neon_cyan = "#00F5D4" if dark else "#0284c7"
    radar_opacity = "0.06" if dark else "0.035"

    if dark:
        level_colors = {
            0: "#161b22",
            1: "#0e4429",
            2: "#006d32",
            3: "#26a641",
            4: "#39d353",
        }
        eaten_bg = "#161b22"
    else:
        level_colors = {
            0: "#ebedf0",
            1: "#9be9a8",
            2: "#40c463",
            3: "#30a14e",
            4: "#216e39",
        }
        eaten_bg = "#ebedf0"

    num_cols = len(weeks)
    num_rows = 7
    pitch = 15.0
    cell_size = 11.4
    grid_w = num_cols * pitch
    grid_h = num_rows * pitch
    offset_x = (900.0 - grid_w) / 2.0
    offset_y = 68.0

    def cell_center(c: int, r: int) -> tuple[float, float]:
        return (
            offset_x + c * pitch + cell_size / 2.0,
            offset_y + r * pitch + cell_size / 2.0,
        )

    active_cells: dict[tuple[int, int], int] = {}
    for c, col in enumerate(weeks):
        for r, cell in enumerate(col):
            if cell["level"] > 0:
                active_cells[(c, r)] = cell["level"]

    remaining = set(active_cells.keys())
    grid_steps: list[tuple[int, int]] = []

    if remaining:
        first_target = min(remaining, key=lambda p: (p[0], p[1]))
        cur_c, cur_r = 0, first_target[1]
        grid_steps.append((cur_c, cur_r))
        remaining.discard((cur_c, cur_r))

        while remaining:
            target = min(
                remaining,
                key=lambda p: (abs(p[0] - cur_c) + abs(p[1] - cur_r), abs(p[0] - cur_c), p[0]),
            )
            tc, tr = target
            h_first_hits = sum(
                1 for x in range(min(cur_c, tc), max(cur_c, tc) + 1) if (x, cur_r) in remaining
            ) + sum(
                1 for y in range(min(cur_r, tr), max(cur_r, tr) + 1) if (tc, y) in remaining
            )
            v_first_hits = sum(
                1 for y in range(min(cur_r, tr), max(cur_r, tr) + 1) if (cur_c, y) in remaining
            ) + sum(
                1 for x in range(min(cur_c, tc), max(cur_c, tc) + 1) if (x, tr) in remaining
            )

            if v_first_hits > h_first_hits:
                step_r = 1 if tr > cur_r else -1
                while cur_r != tr:
                    cur_r += step_r
                    grid_steps.append((cur_c, cur_r))
                    remaining.discard((cur_c, cur_r))
                step_c = 1 if tc > cur_c else -1
                while cur_c != tc:
                    cur_c += step_c
                    grid_steps.append((cur_c, cur_r))
                    remaining.discard((cur_c, cur_r))
            else:
                step_c = 1 if tc > cur_c else -1
                while cur_c != tc:
                    cur_c += step_c
                    grid_steps.append((cur_c, cur_r))
                    remaining.discard((cur_c, cur_r))
                step_r = 1 if tr > cur_r else -1
                while cur_r != tr:
                    cur_r += step_r
                    grid_steps.append((cur_c, cur_r))
                    remaining.discard((cur_c, cur_r))
    else:
        for c in range(num_cols):
            grid_steps.append((c, 3))

    entry_y = cell_center(*grid_steps[0])[1]
    exit_y = cell_center(*grid_steps[-1])[1]
    start_x = offset_x - 24.0
    end_x = offset_x + (num_cols - 1) * pitch + cell_size / 2.0 + 24.0

    raw_pts: list[tuple[float, float]] = [(start_x, entry_y)]
    for gc, gr in grid_steps:
        raw_pts.append(cell_center(gc, gr))
    if grid_steps[-1][0] < num_cols - 1:
        raw_pts.append(cell_center(num_cols - 1, grid_steps[-1][1]))
    raw_pts.append((end_x, exit_y))

    cell_eat_dist: dict[tuple[int, int], float] = {}
    cum_d = 0.0
    for i in range(1, len(raw_pts)):
        x0, y0 = raw_pts[i - 1]
        x1, y1 = raw_pts[i]
        cum_d += ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        if 1 <= i <= len(grid_steps):
            cell_coord = grid_steps[i - 1]
            if cell_coord not in cell_eat_dist:
                cell_eat_dist[cell_coord] = cum_d

    waypoints: list[tuple[float, float, str]] = []

    def seg_direction(p0: tuple[float, float], p1: tuple[float, float]) -> str:
        dx = p1[0] - p0[0]
        dy = p1[1] - p0[1]
        if abs(dx) >= abs(dy):
            return "R" if dx >= 0 else "L"
        return "D" if dy >= 0 else "U"

    waypoints.append((raw_pts[0][0], raw_pts[0][1], "R"))
    for i in range(1, len(raw_pts)):
        d_in = seg_direction(raw_pts[i - 1], raw_pts[i])
        if i < len(raw_pts) - 1:
            d_out = seg_direction(raw_pts[i], raw_pts[i + 1])
            if d_out != d_in or i == 1:
                waypoints.append((raw_pts[i][0], raw_pts[i][1], d_in))
        else:
            waypoints.append((raw_pts[i][0], raw_pts[i][1], d_in))

    seg_dists = [0.0]
    for i in range(1, len(waypoints)):
        dx = waypoints[i][0] - waypoints[i - 1][0]
        dy = waypoints[i][1] - waypoints[i - 1][1]
        seg_dists.append(seg_dists[-1] + (dx * dx + dy * dy) ** 0.5)
    total_path_dist = seg_dists[-1]

    GHOST1_TRAIL = 38.0
    GHOST2_TRAIL = 72.0
    GHOST3_TRAIL = 106.0
    TAIL_PAD = 118.0
    TOTAL_TIMELINE_DIST = total_path_dist + TAIL_PAD
    ACTIVE_PCT = 92.0
    DURATION_S = round(max(11.0, min(22.0, TOTAL_TIMELINE_DIST / 115.0)), 1)

    def build_actor_keyframes(name: str, trail_px: float) -> tuple[str, str]:
        pos_lines = []
        dir_lines = []
        trail_pct = (trail_px / TOTAL_TIMELINE_DIST) * ACTIVE_PCT

        first_x, first_y, _ = waypoints[0]
        if trail_pct > 0.01:
            pos_lines.append(
                f"0%, {max(0.0, trail_pct - 0.1):.3f}% {{ transform: translate({first_x:.1f}px, {first_y:.1f}px); opacity: 0; }}"
            )
            dir_lines.append(f"0%, {trail_pct:.3f}% {{ transform: scale(1, 1) rotate(0deg); }}")

        for i, (wx, wy, _d_in) in enumerate(waypoints):
            pct = ((seg_dists[i] + trail_px) / TOTAL_TIMELINE_DIST) * ACTIVE_PCT
            opacity = 0 if (i == 0 or i == len(waypoints) - 1) else 1
            if i == 0 and trail_pct <= 0.01:
                pos_lines.append(
                    f"0.000% {{ transform: translate({wx:.1f}px, {wy:.1f}px); opacity: 0; }}"
                )
            else:
                pos_lines.append(
                    f"{pct:.3f}% {{ transform: translate({wx:.1f}px, {wy:.1f}px); opacity: {opacity}; }}"
                )

            if i < len(waypoints) - 1:
                next_dir = waypoints[i + 1][2]
                if next_dir == "R":
                    tf = "scale(1, 1) rotate(0deg)"
                elif next_dir == "L":
                    tf = "scale(-1, 1) rotate(0deg)"
                elif next_dir == "D":
                    tf = "scale(1, 1) rotate(90deg)"
                else:
                    tf = "scale(1, 1) rotate(-90deg)"
                dir_lines.append(f"{pct:.3f}% {{ transform: {tf}; }}")

        last_x, last_y, _ = waypoints[-1]
        pos_lines.append(
            f"98.500%, 100% {{ transform: translate({last_x:.1f}px, {last_y:.1f}px); opacity: 0; }}"
        )
        dir_lines.append("100% { transform: scale(1, 1) rotate(0deg); }")

        pos_kf = f"@keyframes {name}-pos {{\n  " + "\n  ".join(pos_lines) + "\n}"
        dir_kf = f"@keyframes {name}-dir {{\n  " + "\n  ".join(dir_lines) + "\n}"
        return pos_kf, dir_kf

    btc_pos_kf, btc_dir_kf = build_actor_keyframes("btcman", 0.0)
    ghost1_pos_kf, _ = build_actor_keyframes("ghost1", GHOST1_TRAIL)
    ghost2_pos_kf, _ = build_actor_keyframes("ghost2", GHOST2_TRAIL)
    ghost3_pos_kf, _ = build_actor_keyframes("ghost3", GHOST3_TRAIL)

    power_events: list[tuple[float, float, float, int]] = []  # (t_eat, cx, cy, lvl)
    cells_svg: list[str] = []
    cell_kfs: list[str] = []

    for c, col in enumerate(weeks):
        for r, cell in enumerate(col):
            lvl = cell["level"]
            if lvl < 0:
                continue
            x = offset_x + c * pitch
            y = offset_y + r * pitch
            cx, cy = cell_center(c, r)

            cells_svg.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" '
                f'rx="2.6" fill="{eaten_bg}"/>'
            )

            if lvl == 0:
                if (c, r) in cell_eat_dist:
                    t_eat = (cell_eat_dist[(c, r)] / TOTAL_TIMELINE_DIST) * ACTIVE_PCT
                    bucket = int(round(t_eat * 2.0))
                    cells_svg.append(
                        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="1.5" fill="{btc_gold}" opacity="0.45" '
                        f'class="p-b-{bucket}"/>'
                    )
            else:
                color = level_colors[min(lvl, 4)]
                t_eat = (cell_eat_dist.get((c, r), 0.0) / TOTAL_TIMELINE_DIST) * ACTIVE_PCT
                t_pre = max(0.0, t_eat - 0.6)
                t_post = min(95.0, t_eat + 0.8)
                if lvl >= 3:
                    power_events.append((t_eat, cx, cy, lvl))
                cls = f"c-{c}-{r}"
                glow_stroke = f' stroke="{btc_gold}" stroke-width="0.85"' if lvl == 4 else ""
                cells_svg.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" '
                    f'rx="2.6" fill="{color}"{glow_stroke} class="{cls}"/>'
                )
                cell_kfs.append(
                    f".{cls} {{ animation: eat-{cls} {DURATION_S}s linear infinite; transform-box: fill-box; transform-origin: center; }}\n"
                    f"@keyframes eat-{cls} {{"
                    f"0%, {t_pre:.2f}% {{ opacity: 1; transform: scale(1); fill: {color}; }}"
                    f"{t_eat:.2f}% {{ opacity: 1; transform: scale(1.38); fill: {btc_gold}; }}"
                    f"{t_post:.2f}%, 95.5% {{ opacity: 0; transform: scale(0.1); fill: {btc_gold}; }}"
                    f"99.0%, 100% {{ opacity: 1; transform: scale(1); fill: {color}; }}"
                    f"}}"
                )

    # Shockwave burst rings + floating "+100" / "+250" arcade popups on Power Blocks!
    burst_svg: list[str] = []
    burst_kfs: list[str] = []
    power_events.sort(key=lambda e: e[0])
    for idx, (pt, pcx, pcy, plvl) in enumerate(power_events[:18]):
        pts_label = "+250" if plvl >= 4 else "+100"
        t0 = max(0.0, pt - 0.15)
        t1 = min(95.0, pt + 0.5)
        t2 = min(96.5, pt + 4.8)
        burst_svg.append(
            f'<g transform="translate({pcx:.1f}, {pcy:.1f})">'
            f'<circle cx="0" cy="0" r="7" fill="none" stroke="{btc_gold}" stroke-width="2" class="burst-ring-{idx}"/>'
            f'<circle cx="0" cy="0" r="4" fill="none" stroke="{neon_cyan}" stroke-width="1.4" class="burst-ring2-{idx}"/>'
            f'<text x="0" y="-4" class="mono burst-txt-{idx}" font-size="8.5" font-weight="900" fill="{btc_gold_text}" text-anchor="middle">{pts_label}</text>'
            f"</g>"
        )
        burst_kfs.append(
            f".burst-ring-{idx} {{ animation: br-{idx} {DURATION_S}s linear infinite; }}\n"
            f"@keyframes br-{idx} {{"
            f"0%, {t0:.2f}% {{ opacity: 0; transform: scale(0.2); }}"
            f"{t1:.2f}% {{ opacity: 0.95; transform: scale(1.15); }}"
            f"{t2:.2f}%, 100% {{ opacity: 0; transform: scale(3.0); }}"
            f"}}\n"
            f".burst-ring2-{idx} {{ animation: br2-{idx} {DURATION_S}s linear infinite; }}\n"
            f"@keyframes br2-{idx} {{"
            f"0%, {t0:.2f}% {{ opacity: 0; transform: scale(0.2); }}"
            f"{min(95.5, t1 + 0.4):.2f}% {{ opacity: 0.85; transform: scale(1.5); }}"
            f"{t2:.2f}%, 100% {{ opacity: 0; transform: scale(3.5); }}"
            f"}}\n"
            f".burst-txt-{idx} {{ animation: bt-{idx} {DURATION_S}s linear infinite; }}\n"
            f"@keyframes bt-{idx} {{"
            f"0%, {t0:.2f}% {{ opacity: 0; transform: translateY(2px); }}"
            f"{t1:.2f}% {{ opacity: 1; transform: translateY(-4px); }}"
            f"{t2:.2f}%, 100% {{ opacity: 0; transform: translateY(-18px); }}"
            f"}}"
        )

    pellet_bucket_kfs = []
    for bucket in range(0, 200):
        t_eat = bucket / 2.0
        if t_eat > 95.0:
            continue
        t_pre = max(0.0, t_eat - 0.4)
        pellet_bucket_kfs.append(
            f".p-b-{bucket} {{ animation: pb-{bucket} {DURATION_S}s linear infinite; }}\n"
            f"@keyframes pb-{bucket} {{ 0%, {t_pre:.2f}% {{ opacity: 0.45; }} {t_eat:.2f}%, 95.5% {{ opacity: 0; }} 99.0%, 100% {{ opacity: 0.45; }} }}"
        )

    power_times = [e[0] for e in power_events]
    power_windows: list[tuple[float, float]] = []
    for pt in power_times:
        start_w = max(0.5, pt)
        end_w = min(94.0, pt + 7.5)
        if power_windows and start_w <= power_windows[-1][1] + 0.6:
            power_windows[-1] = (power_windows[-1][0], max(power_windows[-1][1], end_w))
        else:
            power_windows.append((start_w, end_w))

    if power_windows:
        scared_steps = ["0% { opacity: 0; }"]
        for sw, ew in power_windows:
            scared_steps.append(f"{max(0.0, sw - 0.25):.2f}% {{ opacity: 0; }}")
            scared_steps.append(f"{sw:.2f}%, {ew:.2f}% {{ opacity: 1; }}")
            scared_steps.append(f"{min(99.5, ew + 0.25):.2f}% {{ opacity: 0; }}")
        scared_steps.append("100% { opacity: 0; }")
        scared_kf = "@keyframes ghost-scared {\n  " + "\n  ".join(scared_steps) + "\n}"
    else:
        scared_kf = "@keyframes ghost-scared { 0%, 100% { opacity: 0; } }"

    maze_left = offset_x - 8.0
    maze_right = offset_x + grid_w + 5.0
    maze_top = offset_y - 9.0
    maze_bot = offset_y + grid_h + 6.0
    entry_r = grid_steps[0][1]
    exit_r = grid_steps[-1][1]
    left_gap_top = offset_y + entry_r * pitch - 3.0
    left_gap_bot = offset_y + entry_r * pitch + cell_size + 3.0
    right_gap_top = offset_y + exit_r * pitch - 3.0
    right_gap_bot = offset_y + exit_r * pitch + cell_size + 3.0

    left_wall_segments = []
    if left_gap_top > maze_top + 6:
        left_wall_segments.append(
            f'<line x1="{maze_left:.1f}" y1="{maze_top + 6:.1f}" x2="{maze_left:.1f}" y2="{left_gap_top:.1f}" stroke="{maze_wall}" stroke-width="2.2" stroke-linecap="round"/>'
        )
    if left_gap_bot < maze_bot - 6:
        left_wall_segments.append(
            f'<line x1="{maze_left:.1f}" y1="{left_gap_bot:.1f}" x2="{maze_left:.1f}" y2="{maze_bot - 6:.1f}" stroke="{maze_wall}" stroke-width="2.2" stroke-linecap="round"/>'
        )

    right_wall_segments = []
    if right_gap_top > maze_top + 6:
        right_wall_segments.append(
            f'<line x1="{maze_right:.1f}" y1="{maze_top + 6:.1f}" x2="{maze_right:.1f}" y2="{right_gap_top:.1f}" stroke="{maze_wall}" stroke-width="2.2" stroke-linecap="round"/>'
        )
    if right_gap_bot < maze_bot - 6:
        right_wall_segments.append(
            f'<line x1="{maze_right:.1f}" y1="{right_gap_bot:.1f}" x2="{maze_right:.1f}" y2="{maze_bot - 6:.1f}" stroke="{maze_wall}" stroke-width="2.2" stroke-linecap="round"/>'
        )

    month_labels = []
    last_month = ""
    last_label_col = -10
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for c, col in enumerate(weeks):
        for cell in col:
            if cell["level"] >= 0:
                m = month_names[int(cell["date"].split("-")[1]) - 1]
                if m != last_month and c < num_cols - 1:
                    if c - last_label_col >= 3:
                        lx = offset_x + c * pitch
                        month_labels.append(
                            f'<text x="{lx:.1f}" y="{offset_y - 14:.1f}" class="mono" font-size="9.5" fill="{text_sub}">{m}</text>'
                        )
                        last_label_col = c
                    last_month = m
                break

    def ghost_svg(cls_name: str, body_color: str) -> str:
        return f"""    <g class="{cls_name}">
      <g class="ghost-bob">
        <path d="M -6.5 6.5 L -6.5 -1.5 A 6.5 6.5 0 0 1 6.5 -1.5 L 6.5 6.5 L 4.3 4.2 L 2.1 6.5 L 0 4.2 L -2.1 6.5 L -4.3 4.2 Z" fill="{body_color}"/>
        <circle cx="-2.2" cy="-1.8" r="1.9" fill="#ffffff"/>
        <circle cx="2.4" cy="-1.8" r="1.9" fill="#ffffff"/>
        <circle cx="-1.6" cy="-1.8" r="0.95" fill="#0f172a"/>
        <circle cx="3.0" cy="-1.8" r="0.95" fill="#0f172a"/>
        <g class="scared-layer">
          <path d="M -6.5 6.5 L -6.5 -1.5 A 6.5 6.5 0 0 1 6.5 -1.5 L 6.5 6.5 L 4.3 4.2 L 2.1 6.5 L 0 4.2 L -2.1 6.5 L -4.3 4.2 Z" fill="#2563eb"/>
          <rect x="-3.2" y="-2.5" width="1.8" height="1.8" fill="#ffffff"/>
          <rect x="1.4" y="-2.5" width="1.8" height="1.8" fill="#ffffff"/>
          <path d="M -4 2 L -2 0.8 L 0 2 L 2 0.8 L 4 2" fill="none" stroke="#ffffff" stroke-width="1"/>
        </g>
      </g>
    </g>"""

    merged_prs = user_stats.get("merged_prs", 0)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 236" width="100%" role="img" aria-label="Bitcoin Pac-Man GitHub Contribution Graph for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="btc-body" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{btc_gold}"/>
      <stop offset="55%" stop-color="{btc_orange}"/>
      <stop offset="100%" stop-color="#ea580c"/>
    </linearGradient>
    <linearGradient id="radar-grad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{neon_cyan}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{neon_cyan}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{neon_cyan}" stop-opacity="0"/>
    </linearGradient>
    <filter id="neon-maze" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="1.7" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="maze-clip">
      <rect x="{maze_left - 4:.1f}" y="{maze_top - 4:.1f}" width="{maze_right - maze_left + 8:.1f}" height="{maze_bot - maze_top + 8:.1f}" rx="8"/>
    </clipPath>
  </defs>

  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Courier New', monospace; }}
    .blink {{ animation: blink 1s steps(1) infinite; }}
    .radar-sweep {{ animation: radar-sweep 5.5s linear infinite; }}
    .btcman-pos {{ animation: btcman-pos {DURATION_S}s linear infinite; }}
    .btcman-dir {{ animation: btcman-dir {DURATION_S}s steps(1, end) infinite; }}
    .ghost1-pos {{ animation: ghost1-pos {DURATION_S}s linear infinite; }}
    .ghost2-pos {{ animation: ghost2-pos {DURATION_S}s linear infinite; }}
    .ghost3-pos {{ animation: ghost3-pos {DURATION_S}s linear infinite; }}
    .scared-layer {{ animation: ghost-scared {DURATION_S}s linear infinite; }}
    .power-aura {{ animation: ghost-scared {DURATION_S}s linear infinite; }}
    .power-hud {{ animation: ghost-scared {DURATION_S}s linear infinite; }}
    .jaw-u {{ animation: chomp-u 0.24s ease-in-out infinite alternate; transform-origin: 0px 0px; }}
    .jaw-l {{ animation: chomp-l 0.24s ease-in-out infinite alternate; transform-origin: 0px 0px; }}
    .ghost-bob {{ animation: bob 0.34s ease-in-out infinite alternate; }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0.25; }} }}
    @keyframes radar-sweep {{ 0% {{ transform: translateX(-110px); }} 100% {{ transform: translateX(920px); }} }}
    @keyframes chomp-u {{ 0% {{ transform: rotate(-12deg); }} 100% {{ transform: rotate(-44deg); }} }}
    @keyframes chomp-l {{ 0% {{ transform: rotate(12deg); }} 100% {{ transform: rotate(44deg); }} }}
    @keyframes bob {{ 0% {{ transform: translateY(-0.9px); }} 100% {{ transform: translateY(0.9px); }} }}
    {btc_pos_kf}
    {btc_dir_kf}
    {ghost1_pos_kf}
    {ghost2_pos_kf}
    {ghost3_pos_kf}
    {scared_kf}
    {"".join(cell_kfs)}
    {"".join(burst_kfs)}
    {"".join(pellet_bucket_kfs)}
  </style>

  <!-- Arcade Cabinet Outer Frame -->
  <rect x="4" y="4" width="892" height="228" rx="14" fill="{bg}" stroke="{border}" stroke-width="2"/>

  <!-- Top Arcade HUD Bar -->
  <g transform="translate(24, 29)">
    <text x="0" y="0" class="mono blink" font-size="11" font-weight="800" fill="{neon_cyan}">1UP</text>
    <text x="32" y="0" class="mono" font-size="12" font-weight="900" fill="{btc_orange}" letter-spacing="1">BTC-MAN ARCADE</text>

    <!-- Hyper Power Mode Flash Indicator -->
    <g class="power-hud" transform="translate(166, -12)">
      <rect x="0" y="0" width="84" height="16" rx="4" fill="{btc_orange}" opacity="0.22" stroke="{btc_gold}" stroke-width="1"/>
      <text x="42" y="11" class="mono" font-size="8.5" font-weight="900" fill="{btc_gold_text}" text-anchor="middle">⚡ HYPER MODE</text>
    </g>

    <text x="270" y="0" class="mono" font-size="10.5" font-weight="700" fill="{text_sub}">COMMITS:</text>
    <text x="331" y="0" class="mono" font-size="12" font-weight="900" fill="{text_main}">{total_contributions}</text>

    <text x="382" y="0" class="mono" font-size="10.5" font-weight="700" fill="{text_sub}">MERGED PRs:</text>
    <text x="467" y="0" class="mono" font-size="12" font-weight="900" fill="{neon_cyan}">{merged_prs}</text>

    <text x="514" y="0" class="mono" font-size="10.5" font-weight="700" fill="{text_sub}">ACTIVE:</text>
    <text x="568" y="0" class="mono" font-size="12" font-weight="900" fill="{btc_gold_text}">{metrics["active_days"]}d</text>

    <text x="612" y="0" class="mono" font-size="10.5" font-weight="700" fill="{text_sub}">POWER:</text>
    <text x="662" y="0" class="mono" font-size="12" font-weight="900" fill="{btc_orange}">{metrics["power_blocks"]}</text>

    <!-- 3 Mini BTC-Man Lives -->
    <g transform="translate(796, -4)">
      <path d="M 0 0 L 6 -3.5 A 6.5 6.5 0 1 0 6 3.5 Z" fill="{btc_orange}"/>
      <path d="M 18 0 L 24 -3.5 A 6.5 6.5 0 1 0 24 3.5 Z" fill="{btc_orange}"/>
      <path d="M 36 0 L 42 -3.5 A 6.5 6.5 0 1 0 42 3.5 Z" fill="{btc_orange}"/>
    </g>
  </g>

  <!-- Month Labels -->
  {"".join(month_labels)}

  <!-- Inner Arcade Screen + Glowing Neon Maze Borders -->
  <rect x="{maze_left:.1f}" y="{maze_top:.1f}" width="{maze_right - maze_left:.1f}" height="{maze_bot - maze_top:.1f}" rx="8" fill="{screen_bg}"/>
  <g filter="url(#neon-maze)" opacity="0.9">
    <line x1="{maze_left + 8:.1f}" y1="{maze_top:.1f}" x2="{maze_right - 8:.1f}" y2="{maze_top:.1f}" stroke="{maze_wall}" stroke-width="2.2" stroke-linecap="round"/>
    <line x1="{maze_left + 8:.1f}" y1="{maze_bot:.1f}" x2="{maze_right - 8:.1f}" y2="{maze_bot:.1f}" stroke="{maze_wall}" stroke-width="2.2" stroke-linecap="round"/>
    {"".join(left_wall_segments)}
    {"".join(right_wall_segments)}
  </g>

  <!-- Contribution Grid + Shockwave Bursts + Actors -->
  <g clip-path="url(#maze-clip)">
    <rect x="0" y="{maze_top:.1f}" width="90" height="{maze_bot - maze_top:.1f}" fill="url(#radar-grad)" opacity="{radar_opacity}" class="radar-sweep"/>
    {"".join(cells_svg)}
    {"".join(burst_svg)}

    <!-- Ghost 3: Cyan Liquidation Ghost -->
{ghost_svg("ghost3-pos", "#06b6d4")}

    <!-- Ghost 2: Purple FUD Ghost -->
{ghost_svg("ghost2-pos", "#a855f7")}

    <!-- Ghost 1: Red Bear-Market Ghost -->
{ghost_svg("ghost1-pos", "#ff3b5c")}

    <!-- Hero Character: BITCOIN PAC-MAN (₿) -->
    <g class="btcman-pos">
      <circle cx="0" cy="0" r="15.5" fill="none" stroke="{btc_gold}" stroke-width="2" stroke-dasharray="4 3" class="power-aura"/>
      <g class="btcman-dir">
        <circle cx="0" cy="0" r="11.5" fill="{btc_orange}" opacity="0.24"/>
        <path d="M 0 0 L 9 0 A 9 9 0 1 0 -9 0 Z" fill="url(#btc-body)" class="jaw-u"/>
        <path d="M 0 0 L -9 0 A 9 9 0 1 0 9 0 Z" fill="url(#btc-body)" class="jaw-l"/>
        <rect x="0.2" y="-5.6" width="3.5" height="2" rx="0.6" fill="{neon_cyan}"/>
        <text x="-6.0" y="3.0" class="mono" font-size="8.6" font-weight="900" fill="#ffffff">₿</text>
      </g>
    </g>
  </g>

  <!-- Bottom Legend Footer -->
  <g transform="translate(46, 214)">
    <text x="0" y="0" class="mono" font-size="10" fill="{text_sub}">₿ BTC-MAN hunts commits • Power Blocks trigger ⚡ shockwaves &amp; panic 3 Ghosts</text>
    <g transform="translate(650, -9)">
      <text x="0" y="9" class="mono" font-size="10" fill="{text_sub}">Less</text>
      <rect x="32" y="0" width="10" height="10" rx="2" fill="{level_colors[0]}"/>
      <rect x="46" y="0" width="10" height="10" rx="2" fill="{level_colors[1]}"/>
      <rect x="60" y="0" width="10" height="10" rx="2" fill="{level_colors[2]}"/>
      <rect x="74" y="0" width="10" height="10" rx="2" fill="{level_colors[3]}"/>
      <rect x="88" y="0" width="10" height="10" rx="2" fill="{level_colors[4]}"/>
      <text x="104" y="9" class="mono" font-size="10" fill="{text_sub}">More</text>
    </g>
  </g>
</svg>
"""


def generate_achievements_svg(
    user_stats: dict[str, Any],
    total_contributions: int,
    metrics: dict[str, int],
    theme: str,
) -> str:
    dark = theme == "dark"
    bg = "#0b0f19" if dark else "#f8fafc"
    card = "#111827" if dark else "#ffffff"
    subcard = "#0f172a" if dark else "#f8fafc"
    border = "#243047" if dark else "#cbd5e1"
    bar_bg = "#1e293b" if dark else "#e2e8f0"
    text_main = "#f8fafc" if dark else "#0f172a"
    text_sub = "#94a3b8" if dark else "#475569"

    c_orange = "#F7931A"
    c_gold = "#FFD166" if dark else "#b45309"
    c_cyan = "#00F5D4" if dark else "#0284c7"
    c_blue = "#3b82f6" if dark else "#2563eb"
    c_purple = "#a855f7" if dark else "#7e22ce"
    c_pink = "#ff3b5c" if dark else "#e11d48"
    c_green = "#22c55e" if dark else "#15803d"
    sheen_op = "0.14" if dark else "0.28"

    merged_prs = int(user_stats.get("merged_prs", 0))
    quickdraw = bool(user_stats.get("quickdraw", False))
    public_repos = int(user_stats.get("public_repos", 0))
    stars = int(user_stats.get("stars", 0))
    longest_streak = int(metrics.get("longest_streak", 0))
    rank, xp, level = compute_rank_and_xp(user_stats, total_contributions)

    # Pull Shark tier logic (official GitHub milestones: 2 / 16 / 128 / 1024)
    if merged_prs >= 1024:
        ps_tier, ps_pct, ps_sub = "x4 GOLD", 100.0, f"{merged_prs} Merged PRs • MAX TIER"
    elif merged_prs >= 128:
        ps_tier = "x3 SILVER"
        ps_pct = min(100.0, (merged_prs / 1024.0) * 100.0)
        ps_sub = f"{merged_prs} Merged PRs • Next: 1024"
    elif merged_prs >= 16:
        ps_tier = "x2 BRONZE"
        ps_pct = min(100.0, (merged_prs / 128.0) * 100.0)
        ps_sub = f"{merged_prs} Merged PRs • Next: 128"
    elif merged_prs >= 2:
        ps_tier = "x1 UNLOCKED"
        ps_pct = min(100.0, (merged_prs / 16.0) * 100.0)
        ps_sub = f"{merged_prs} Merged PRs • Next: 16"
    else:
        ps_tier = "QUEST"
        ps_pct = min(100.0, (merged_prs / 2.0) * 100.0)
        ps_sub = f"{merged_prs} / 2 Merged PRs"

    # Quickdraw logic
    if quickdraw:
        qd_tier, qd_pct, qd_sub = "UNLOCKED", 100.0, "Closed Issue/PR in < 5m"
    else:
        qd_tier, qd_pct, qd_sub = "READY", 25.0, "Close Issue/PR within 5m"

    # Commit Streak / Contribution mastery
    commit_goal = 500 if total_contributions < 500 else 1000
    st_pct = min(100.0, (total_contributions / float(commit_goal)) * 100.0)
    st_tier = "LEGEND" if total_contributions >= 500 else "EPIC"
    st_sub = f"{longest_streak}d Streak • {total_contributions}/{commit_goal} 1Y"

    # Polyglot Forge
    repo_goal = 30 if public_repos < 30 else 50
    pf_pct = min(100.0, (public_repos / float(repo_goal)) * 100.0)
    pf_sub = f"{public_repos} Repos • C++/Py/TS/Sol"

    # Starstruck (official GitHub milestones: 16 / 128 / 512)
    if stars >= 16:
        ss_tier = "x1 BRONZE"
        ss_pct = min(100.0, (stars / 128.0) * 100.0)
        ss_sub = f"{stars} Stars • Next: 128"
    else:
        ss_tier = "QUEST"
        ss_pct = max(12.0, min(100.0, (stars / 16.0) * 100.0))
        ss_sub = f"{stars} / 16 Stars • Next: Bronze"

    # Arena Rank S+
    xp_pct = min(100.0, ((xp % 200) / 200.0) * 100.0)
    xp_pct = max(68.0, xp_pct) if rank == "S+" else max(35.0, xp_pct)
    ar_sub = f"LVL {level} • {xp:,} Arcade XP"

    unlocked_count = (
        (1 if merged_prs >= 2 else 0)
        + (1 if quickdraw else 0)
        + (1 if total_contributions >= 50 else 0)
        + (1 if public_repos >= 5 else 0)
        + (1 if stars >= 16 else 0)
        + 1
    )

    # Custom Vector Emblems centered at (0, 0) within r=18
    emblem_shark = f"""
      <path d="M -11 8 C -8 -2, -2 -10, 8 -11 C 5 -4, 7 2, 11 8 Z" fill="{c_cyan}" opacity="0.92"/>
      <path d="M -13 10 Q -6 6 0 10 T 13 10" fill="none" stroke="{c_blue}" stroke-width="2.2" stroke-linecap="round"/>
      <circle cx="2" cy="-1" r="1.8" fill="{bg}"/>
    """
    emblem_quickdraw = f"""
      <circle cx="0" cy="0" r="13" fill="none" stroke="{c_orange}" stroke-width="1.5" stroke-dasharray="4 3"/>
      <path d="M 2 -11 L -7 1 L 0 1 L -2 11 L 8 -2 L 1 -2 Z" fill="{c_gold}"/>
    """
    emblem_streak = f"""
      <path d="M 0 -13 C 6 -7, 10 -1, 9 5 A 9 9 0 0 1 -9 5 C -10 -1, -5 -6, -3 -9 C -3 -4, 0 -3, 1 -5 C 1 -8, 0 -11, 0 -13 Z" fill="{c_pink}"/>
      <path d="M 0 -5 C 3 -1, 5 2, 4 6 A 4.2 4.2 0 0 1 -4 6 C -5 2, -2 -1, 0 -5 Z" fill="{c_gold}"/>
    """
    emblem_polyglot = f"""
      <polygon points="0,-13 11,-6.5 11,6.5 0,13 -11,6.5 -11,-6.5" fill="none" stroke="{c_purple}" stroke-width="2"/>
      <path d="M -5 -2 L -8 1 L -5 4 M 5 -2 L 8 1 L 5 4 M 1.5 -5 L -1.5 7" fill="none" stroke="{c_cyan}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>
    """
    emblem_star = f"""
      <polygon points="0,-13 3.6,-4.4 13,-3.6 5.8,2.6 8,12 0,7 -8,12 -5.8,2.6 -13,-3.6 -3.6,-4.4" fill="{c_gold}"/>
      <circle cx="0" cy="0" r="3" fill="{bg}"/>
    """
    emblem_rank = f"""
      <path d="M -11 5 L -9 -6 L -3 0 L 0 -10 L 3 0 L 9 -6 L 11 5 Z" fill="{c_green}"/>
      <rect x="-10" y="7" width="20" height="3.2" rx="1.5" fill="{c_cyan}"/>
    """

    badges = [
        ("PULL SHARK", ps_tier, ps_sub, ps_pct, c_cyan, c_blue, emblem_shark, "0s", True),
        ("QUICKDRAW", qd_tier, qd_sub, qd_pct, c_orange, c_gold, emblem_quickdraw, "0.75s", quickdraw),
        ("STREAK BLAZER", st_tier, st_sub, st_pct, c_pink, c_orange, emblem_streak, "1.5s", True),
        ("POLYGLOT FORGE", "ARSENAL", pf_sub, pf_pct, c_purple, c_cyan, emblem_polyglot, "2.25s", True),
        ("STARSTRUCK", ss_tier, ss_sub, ss_pct, c_gold, c_orange, emblem_star, "3.0s", stars >= 16),
        (f"HYPER RANK {rank}", f"LVL {level}", ar_sub, xp_pct, c_green, c_cyan, emblem_rank, "3.75s", True),
    ]

    cards_svg = []
    clips_svg = []
    grads_svg = []
    for idx, (title, pill, sub, pct, col1, col2, emblem, delay, active) in enumerate(badges):
        col_i = idx % 3
        row_i = idx // 3
        cx = 22 + col_i * 290
        cy = 52 + row_i * 108
        cw = 276
        ch = 96
        bar_w = 186.0
        fill_w = max(8.0, (pct / 100.0) * bar_w)
        pill_w = max(56, len(pill) * 6 + 14)
        pill_x = cw - 12 - pill_w
        card_opacity = "1" if active else "0.86"

        clips_svg.append(
            f'<clipPath id="ach-clip-{idx}"><rect x="0" y="0" width="{cw}" height="{ch}" rx="10"/></clipPath>'
        )
        grads_svg.append(
            f'<linearGradient id="ach-g-{idx}" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0%" stop-color="{col1}"/>'
            f'<stop offset="100%" stop-color="{col2}"/>'
            f"</linearGradient>"
        )

        cards_svg.append(f"""  <g transform="translate({cx}, {cy})" opacity="{card_opacity}">
    <rect x="0" y="0" width="{cw}" height="{ch}" rx="10" fill="{subcard}" stroke="{border}" stroke-width="1.5"/>
    <g clip-path="url(#ach-clip-{idx})">
      <rect x="0" y="0" width="{cw}" height="3" fill="url(#ach-g-{idx})"/>
      <rect x="-80" y="-10" width="46" height="120" fill="url(#holo-sheen)" opacity="{sheen_op}" class="sheen" style="animation-delay:{delay}"/>
    </g>

    <!-- Animated Emblem Crest -->
    <g transform="translate(36, 50)">
      <circle cx="0" cy="0" r="24" fill="{col1}" opacity="0.11"/>
      <g class="crest-spin" style="animation-delay:{delay}">
        <circle cx="0" cy="0" r="22" fill="none" stroke="{col1}" stroke-width="1.4" stroke-dasharray="8 6" opacity="0.72"/>
      </g>
      <g class="crest-bob" style="animation-delay:{delay}">
        {emblem}
      </g>
    </g>

    <!-- Title & Tier Pill -->
    <text x="70" y="28" class="mono" font-size="11.5" font-weight="900" fill="{text_main}">{html.escape(title)}</text>
    <rect x="{pill_x}" y="15" width="{pill_w}" height="17" rx="4" fill="{col1}" opacity="0.16" stroke="{col1}" stroke-width="0.9"/>
    <text x="{pill_x + pill_w / 2:.1f}" y="26.5" class="mono" font-size="8.5" font-weight="800" fill="{col1}" text-anchor="middle">{html.escape(pill)}</text>

    <!-- Live Metric Subtitle -->
    <text x="70" y="50" class="mono" font-size="9.5" font-weight="600" fill="{text_sub}">{html.escape(sub)}</text>

    <!-- Animated XP Progress Bar -->
    <g transform="translate(70, 68)">
      <rect x="0" y="0" width="{bar_w:.0f}" height="7" rx="3.5" fill="{bar_bg}"/>
      <rect x="0" y="0" width="{fill_w:.1f}" height="7" rx="3.5" fill="url(#ach-g-{idx})"/>
      <text x="{bar_w:.0f}" y="19" class="mono" font-size="8.5" font-weight="700" fill="{col1}" text-anchor="end">{pct:.0f}%</text>
      <text x="0" y="19" class="mono" font-size="8.5" font-weight="700" fill="{text_sub}">{"STATUS // ACTIVE" if active else "STATUS // IN PROGRESS"}</text>
    </g>
  </g>""")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 274" width="100%" role="img" aria-label="GitHub Arcade Achievements Vault for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="holo-sheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="1"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    {"".join(grads_svg)}
    {"".join(clips_svg)}
  </defs>

  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Courier New', monospace; }}
    .sheen {{ animation: holo-sweep 4.8s ease-in-out infinite; }}
    .crest-spin {{ animation: spin-slow 16s linear infinite; }}
    .crest-bob {{ animation: bob-sm 2.4s ease-in-out infinite alternate; }}
    .pulse-dot {{ animation: dot-blink 1.4s ease-in-out infinite alternate; }}
    @keyframes holo-sweep {{
      0%, 15% {{ transform: translateX(0px) skewX(-22deg); }}
      48%, 100% {{ transform: translateX(410px) skewX(-22deg); }}
    }}
    @keyframes spin-slow {{ 0% {{ transform: rotate(0deg); }} 100% {{ transform: rotate(360deg); }} }}
    @keyframes bob-sm {{ 0% {{ transform: translateY(-1.6px); }} 100% {{ transform: translateY(1.6px); }} }}
    @keyframes dot-blink {{ 0% {{ opacity: 0.45; }} 100% {{ opacity: 1; }} }}
  </style>

  <!-- Outer Arcade Vault Container -->
  <rect x="4" y="4" width="892" height="266" rx="14" fill="{card}" stroke="{border}" stroke-width="2"/>
  <rect x="4" y="4" width="892" height="36" rx="14" fill="{bg}"/>
  <rect x="4" y="26" width="892" height="14" fill="{bg}"/>
  <line x1="4" y1="40" x2="896" y2="40" stroke="{border}" stroke-width="1"/>

  <!-- Header Bar -->
  <circle cx="24" cy="22" r="4.5" fill="{c_gold}" class="pulse-dot"/>
  <text x="38" y="26" class="mono" font-size="11.5" font-weight="900" fill="{c_gold}" letter-spacing="1.1">ACHIEVEMENT VAULT // GITHUB &amp; ARCADE TROPHIES</text>

  <rect x="706" y="12" width="172" height="20" rx="5" fill="{c_cyan}" opacity="0.13" stroke="{c_cyan}" stroke-width="1"/>
  <text x="792" y="25.5" class="mono" font-size="9.5" font-weight="800" fill="{c_cyan}" text-anchor="middle">{unlocked_count}/6 UNLOCKED • TIER {rank}</text>

  <!-- 6 Holographic Achievement Cards -->
{"".join(cards_svg)}
</svg>
"""


def generate_stats_svg(
    user_stats: dict[str, Any],
    total_contributions: int,
    metrics: dict[str, int],
    theme: str,
) -> str:
    dark = theme == "dark"
    bg = "#0b0f19" if dark else "#f8fafc"
    card = "#111827" if dark else "#ffffff"
    border = "#243047" if dark else "#cbd5e1"
    bar_bg = "#1e293b" if dark else "#e2e8f0"
    text_main = "#f8fafc" if dark else "#0f172a"
    text_sub = "#94a3b8" if dark else "#475569"
    btc_orange = "#F7931A"
    btc_gold = "#FFD166"
    btc_gold_text = "#FFD166" if dark else "#b45309"
    neon_cyan = "#00F5D4" if dark else "#0284c7"
    neon_green = "#22c55e" if dark else "#16a34a"
    neon_purple = "#a855f7" if dark else "#7e22ce"

    langs = user_stats.get("languages") or [
        {"name": "C++", "pct": 69.3, "color": "#f43f5e"},
        {"name": "Python", "pct": 25.9, "color": "#3572A5"},
        {"name": "TypeScript", "pct": 3.1, "color": "#3178c6"},
        {"name": "Solidity", "pct": 1.7, "color": "#a855f7"},
    ]

    bar_total_w = 376.0
    stacked_rects = []
    cur_x = 0.0
    for lg in langs:
        w = max((lg["pct"] / 100.0) * bar_total_w, 5.0)
        if cur_x + w > bar_total_w:
            w = max(0.0, bar_total_w - cur_x)
        stacked_rects.append(
            f'<rect x="{cur_x:.1f}" y="0" width="{w:.1f}" height="11" fill="{lg["color"]}"/>'
        )
        cur_x += w

    lang_rows = []
    for idx, lg in enumerate(langs[:6]):
        col_i = idx % 2
        row_i = idx // 2
        lx = col_i * 194
        ly = row_i * 27
        lang_rows.append(
            f'<g transform="translate({lx}, {ly})">'
            f'<circle cx="5" cy="5" r="4.5" fill="{lg["color"]}"/>'
            f'<text x="16" y="9" class="mono" font-size="11.5" font-weight="700" fill="{text_main}">{html.escape(lg["name"])}</text>'
            f'<text x="178" y="9" class="mono" font-size="11" font-weight="600" fill="{text_sub}" text-anchor="end">{lg["pct"]:.1f}%</text>'
            f"</g>"
        )

    rank, _xp, _level = compute_rank_and_xp(user_stats, total_contributions)
    merged_prs = int(user_stats.get("merged_prs", 0))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 192" width="100%" role="img" aria-label="GitHub Arcade Stats for {html.escape(USERNAME)}">
  <defs>
    <clipPath id="lang-bar-clip">
      <rect x="0" y="0" width="{bar_total_w:.0f}" height="11" rx="5.5"/>
    </clipPath>
    <linearGradient id="bar-glint" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Courier New', monospace; }}
    .ring-pulse {{ animation: pulse-ring 2.4s ease-in-out infinite alternate; }}
    .orbit-spin {{ animation: orbit-spin 5.5s linear infinite; }}
    .bar-sweep {{ animation: bar-sweep 3.6s ease-in-out infinite; }}
    @keyframes pulse-ring {{ 0% {{ opacity: 0.72; }} 100% {{ opacity: 1; }} }}
    @keyframes orbit-spin {{ 0% {{ transform: rotate(0deg); }} 100% {{ transform: rotate(360deg); }} }}
    @keyframes bar-sweep {{ 0% {{ transform: translateX(-80px); }} 55%, 100% {{ transform: translateX(460px); }} }}
  </style>

  <!-- Left Card: Player Stats -->
  <rect x="4" y="4" width="438" height="184" rx="12" fill="{card}" stroke="{border}" stroke-width="2"/>
  <rect x="4" y="4" width="438" height="32" rx="12" fill="{bg}"/>
  <rect x="4" y="24" width="438" height="12" fill="{bg}"/>
  <line x1="4" y1="36" x2="442" y2="36" stroke="{border}" stroke-width="1"/>
  <circle cx="22" cy="20" r="4" fill="{btc_orange}"/>
  <text x="34" y="24" class="mono" font-size="11.5" font-weight="800" fill="{btc_orange}" letter-spacing="1">PLAYER STATS // @{html.escape(USERNAME)}</text>

  <g transform="translate(22, 54)">
    <!-- Row 1: Total Contributions -->
    <path d="M 7 1 L 2 8 L 6 8 L 5 13 L 11 6 L 7 6 Z" fill="{btc_orange}"/>
    <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Total Contributions (1Y)</text>
    <text x="278" y="10" class="mono" font-size="12.5" font-weight="800" fill="{text_main}" text-anchor="end">{total_contributions}</text>

    <!-- Row 2: Merged Pull Requests -->
    <g transform="translate(0, 26)">
      <circle cx="4" cy="3.5" r="2" fill="none" stroke="{neon_purple}" stroke-width="1.5"/>
      <circle cx="4" cy="10.5" r="2" fill="none" stroke="{neon_purple}" stroke-width="1.5"/>
      <circle cx="10" cy="10.5" r="2" fill="none" stroke="{neon_purple}" stroke-width="1.5"/>
      <line x1="4" y1="5.5" x2="4" y2="8.5" stroke="{neon_purple}" stroke-width="1.5"/>
      <path d="M 6 3.5 C 9 3.5, 10 5, 10 8.5" fill="none" stroke="{neon_purple}" stroke-width="1.5"/>
      <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Merged Pull Requests</text>
      <text x="278" y="10" class="mono" font-size="12.5" font-weight="800" fill="{neon_purple}" text-anchor="end">{merged_prs}</text>
    </g>

    <!-- Row 3: Public Repos / Stars -->
    <g transform="translate(0, 52)">
      <rect x="2" y="2" width="9" height="9" rx="1.8" fill="none" stroke="{neon_cyan}" stroke-width="1.6"/>
      <line x1="2" y1="6.5" x2="11" y2="6.5" stroke="{neon_cyan}" stroke-width="1.3"/>
      <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Public Repos / Stars</text>
      <text x="278" y="10" class="mono" font-size="12.5" font-weight="800" fill="{neon_cyan}" text-anchor="end">{user_stats["public_repos"]} / {user_stats["stars"]}★</text>
    </g>

    <!-- Row 4: Longest Streak -->
    <g transform="translate(0, 78)">
      <path d="M 6.5 1 C 8.5 3.5 10.5 5.5 10.5 8 A 4 4 0 0 1 2.5 8 C 2.5 6 4 4.5 4.5 3.5 C 4.5 5 5.5 5.5 6 5 C 6 3.5 6.5 2 6.5 1 Z" fill="{btc_gold}"/>
      <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Longest Streak</text>
      <text x="278" y="10" class="mono" font-size="12.5" font-weight="800" fill="{btc_gold_text}" text-anchor="end">{metrics["longest_streak"]} days</text>
    </g>

    <!-- Row 5: Active Days / Power Blocks -->
    <g transform="translate(0, 104)">
      <rect x="2" y="2" width="4" height="4" rx="1" fill="{neon_green}"/>
      <rect x="7.5" y="2" width="4" height="4" rx="1" fill="{neon_green}" opacity="0.5"/>
      <rect x="2" y="7.5" width="4" height="4" rx="1" fill="{neon_green}" opacity="0.5"/>
      <rect x="7.5" y="7.5" width="4" height="4" rx="1" fill="{neon_green}"/>
      <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Active Days / Power</text>
      <text x="278" y="10" class="mono" font-size="12.5" font-weight="800" fill="{neon_green}" text-anchor="end">{metrics["active_days"]}d / {metrics["power_blocks"]}⚡</text>
    </g>
  </g>

  <!-- Animated Orbital Arcade Rank Medal -->
  <g transform="translate(368, 110)">
    <circle cx="0" cy="0" r="46" fill="none" stroke="{neon_cyan}" stroke-width="1" stroke-dasharray="3 6" opacity="0.45"/>
    <g class="orbit-spin">
      <circle cx="0" cy="-46" r="3.4" fill="{neon_cyan}"/>
      <circle cx="0" cy="46" r="2.6" fill="{btc_orange}"/>
    </g>
    <circle cx="0" cy="0" r="39" fill="{bg}" stroke="{border}" stroke-width="4"/>
    <circle cx="0" cy="0" r="39" fill="none" stroke="{btc_orange}" stroke-width="4" pathLength="100" stroke-dasharray="80 20" stroke-linecap="round" transform="rotate(-90)" class="ring-pulse"/>
    <text x="0" y="5" class="mono" font-size="25" font-weight="900" fill="{btc_gold_text}" text-anchor="middle">{rank}</text>
    <text x="0" y="21" class="mono" font-size="8.5" font-weight="700" fill="{text_sub}" text-anchor="middle" letter-spacing="1">TIER</text>
  </g>

  <!-- Right Card: Top Languages -->
  <rect x="458" y="4" width="438" height="184" rx="12" fill="{card}" stroke="{border}" stroke-width="2"/>
  <rect x="458" y="4" width="438" height="32" rx="12" fill="{bg}"/>
  <rect x="458" y="24" width="438" height="12" fill="{bg}"/>
  <line x1="458" y1="36" x2="896" y2="36" stroke="{border}" stroke-width="1"/>
  <circle cx="476" cy="20" r="4" fill="{neon_cyan}"/>
  <text x="488" y="24" class="mono" font-size="11.5" font-weight="800" fill="{neon_cyan}" letter-spacing="1">TOP LANGUAGES // CODE ARSENAL</text>

  <!-- Multi-color stacked bar + Shimmer Glint -->
  <g transform="translate(489, 54)">
    <rect x="0" y="0" width="{bar_total_w:.0f}" height="11" rx="5.5" fill="{bar_bg}"/>
    <g clip-path="url(#lang-bar-clip)">
      {"".join(stacked_rects)}
      <rect x="0" y="0" width="76" height="11" fill="url(#bar-glint)" class="bar-sweep"/>
    </g>
  </g>

  <!-- Language grid -->
  <g transform="translate(489, 82)">
    {"".join(lang_rows)}
  </g>

  <!-- Subtle bottom telemetry footer -->
  <text x="489" y="174" class="mono" font-size="9" font-weight="600" fill="{text_sub}">LIVE SYNC • {user_stats["public_repos"]} PUBLIC REPOS ANALYZED VIA GITHUB GRAPHQL</text>
</svg>
"""


def generate_quests_svg(user_stats: dict[str, Any], theme: str) -> str:
    dark = theme == "dark"
    bg = "#0b0f19" if dark else "#f8fafc"
    card = "#111827" if dark else "#ffffff"
    subcard = "#0f172a" if dark else "#f8fafc"
    border = "#243047" if dark else "#cbd5e1"
    text_main = "#f8fafc" if dark else "#0f172a"
    text_sub = "#94a3b8" if dark else "#475569"
    btc_orange = "#F7931A"
    btc_gold = "#FFD166" if dark else "#b45309"
    neon_cyan = "#00F5D4" if dark else "#0284c7"
    neon_green = "#22c55e" if dark else "#15803d"
    neon_red = "#f43f5e" if dark else "#e11d48"
    neon_blue = "#3b82f6" if dark else "#2563eb"
    neon_purple = "#a855f7" if dark else "#7e22ce"
    scan_op = "0.08" if dark else "0.04"

    repo_map = user_stats.get("repo_map") or {}

    featured_defs = [
        (
            "Asteria",
            "Asteria — AI & Whale Terminal",
            "Crypto Futures & On-Chain Whale Radar (FinceptTerminal)",
            "C++20 • Qt6 • Python • Hyperliquid",
            neon_red,
            "C++",
        ),
        (
            "ZakatChain",
            "ZakatChain",
            "Decentralized Zakat & On-Chain Proof Verification",
            "TypeScript • Solidity • React 19 • Hardhat",
            neon_blue,
            "TypeScript",
        ),
        (
            "Smart-Onboarding-Buddy-System-",
            "Smart Onboarding Buddy",
            "IBM Bob AI Agent Capstone • 2-Flow Hybrid RAG",
            "Python • FastAPI • Gemini • Astra DB",
            neon_purple,
            "Python",
        ),
        (
            "Jarvisbot",
            "Jarvisbot",
            "Personal Python Automation & Interactive Bot",
            "Python • Automation • CLI Assistant",
            btc_orange,
            "Python",
        ),
    ]

    cards_svg = []
    for idx, (repo_key, label, desc, stack, accent, default_lang) in enumerate(featured_defs):
        col_i = idx % 2
        row_i = idx // 2
        qx = 22 + col_i * 436
        qy = 50 + row_i * 94
        qw = 420
        qh = 82

        meta = repo_map.get(repo_key, {})
        stars = meta.get("stars", 1)
        lang = meta.get("primary_lang") or default_lang
        pushed = meta.get("pushed") or "2026"
        lang_w = max(56, len(lang) * 6.5 + 16)
        lang_x = qw - 14 - lang_w - 42
        delay = f"{idx * 0.55:.2f}s"

        cards_svg.append(f"""  <g transform="translate({qx}, {qy})">
    <rect x="0" y="0" width="{qw}" height="{qh}" rx="10" fill="{subcard}" stroke="{border}" stroke-width="1.5"/>
    <rect x="0" y="10" width="4" height="{qh - 20}" rx="2" fill="{accent}"/>

    <!-- Top row: Status ping + Repo Name + Lang Pill + Stars -->
    <g transform="translate(18, 22)">
      <circle cx="0" cy="-3" r="4" fill="{neon_green}" opacity="0.28" class="q-ping" style="animation-delay:{delay}"/>
      <circle cx="0" cy="-3" r="2.8" fill="{neon_green}"/>
      <text x="11" y="1" class="mono" font-size="12" font-weight="900" fill="{text_main}">{html.escape(label)}</text>
    </g>

    <rect x="{lang_x:.1f}" y="11" width="{lang_w:.1f}" height="18" rx="4" fill="{accent}" opacity="0.16" stroke="{accent}" stroke-width="0.9"/>
    <text x="{lang_x + lang_w / 2:.1f}" y="23" class="mono" font-size="9" font-weight="800" fill="{accent}" text-anchor="middle">{html.escape(lang)}</text>
    <text x="{qw - 14}" y="23" class="mono" font-size="10" font-weight="800" fill="{btc_gold}" text-anchor="end">★ {stars}</text>

    <!-- Description -->
    <text x="18" y="45" class="mono" font-size="9.5" font-weight="500" fill="{text_sub}">{html.escape(desc)}</text>

    <!-- Footer Stack + Live Push Date -->
    <text x="18" y="67" class="mono" font-size="9" font-weight="700" fill="{accent}">{html.escape(stack)}</text>
    <text x="{qw - 14}" y="67" class="mono" font-size="8.5" font-weight="600" fill="{text_sub}" text-anchor="end">SYNC {html.escape(pushed)}</text>
  </g>""")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 238" width="100%" role="img" aria-label="Featured Quests Live Repo Radar for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="quest-scan" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{neon_cyan}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{neon_cyan}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{neon_cyan}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="quest-frame-clip">
      <rect x="4" y="40" width="892" height="194" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Courier New', monospace; }}
    .q-ping {{ animation: q-ping 2.2s ease-out infinite; transform-box: fill-box; transform-origin: center; }}
    .q-scan {{ animation: q-scan 6.5s linear infinite; }}
    @keyframes q-ping {{ 0% {{ transform: scale(0.9); opacity: 0.7; }} 100% {{ transform: scale(2.4); opacity: 0; }} }}
    @keyframes q-scan {{ 0% {{ transform: translateY(-20px); }} 100% {{ transform: translateY(230px); }} }}
  </style>

  <!-- Outer Frame -->
  <rect x="4" y="4" width="892" height="230" rx="14" fill="{card}" stroke="{border}" stroke-width="2"/>
  <rect x="4" y="4" width="892" height="36" rx="14" fill="{bg}"/>
  <rect x="4" y="26" width="892" height="14" fill="{bg}"/>
  <line x1="4" y1="40" x2="896" y2="40" stroke="{border}" stroke-width="1"/>

  <!-- Header -->
  <circle cx="24" cy="22" r="4" fill="{neon_cyan}"/>
  <text x="38" y="26" class="mono" font-size="11.5" font-weight="900" fill="{neon_cyan}" letter-spacing="1.1">FEATURED QUESTS // LIVE REPO RADAR</text>
  <text x="876" y="25.5" class="mono" font-size="9.5" font-weight="700" fill="{text_sub}" text-anchor="end">4 FLAGSHIP REPOS • AUTO-SYNCED</text>

  <!-- Subtle Cyber Scanline across cards -->
  <g clip-path="url(#quest-frame-clip)">
    <rect x="4" y="40" width="892" height="24" fill="url(#quest-scan)" opacity="{scan_op}" class="q-scan"/>
  </g>

  <!-- 2x2 Flagship Repo Cards -->
{"".join(cards_svg)}
</svg>
"""


def main() -> None:
    print(f"Fetching live GitHub profile telemetry for {USERNAME}...")
    gql = fetch_profile_graphql(USERNAME)
    if gql is not None:
        weeks, total_contributions, user_stats = gql
    else:
        weeks, total_contributions = fetch_contributions_html(USERNAME)
        user_stats = fetch_user_and_repo_stats_rest(USERNAME)

    metrics = compute_calendar_metrics(weeks)
    print(
        f"Loaded {len(weeks)} weeks | total={total_contributions} | "
        f"merged_prs={user_stats['merged_prs']} | quickdraw={user_stats['quickdraw']} | "
        f"active_days={metrics['active_days']} | power_blocks={metrics['power_blocks']}"
    )
    print("Top languages:", [(l["name"], l["pct"]) for l in user_stats["languages"]])

    for theme in ("dark", "light"):
        (ASSETS_DIR / f"header-{theme}.svg").write_text(
            generate_header_svg(theme), encoding="utf-8"
        )
        (ASSETS_DIR / f"btc-pacman-{theme}.svg").write_text(
            generate_btc_pacman_svg(weeks, total_contributions, metrics, user_stats, theme),
            encoding="utf-8",
        )
        (ASSETS_DIR / f"achievements-{theme}.svg").write_text(
            generate_achievements_svg(user_stats, total_contributions, metrics, theme),
            encoding="utf-8",
        )
        (ASSETS_DIR / f"stats-{theme}.svg").write_text(
            generate_stats_svg(user_stats, total_contributions, metrics, theme),
            encoding="utf-8",
        )
        (ASSETS_DIR / f"quests-{theme}.svg").write_text(
            generate_quests_svg(user_stats, theme),
            encoding="utf-8",
        )
        print(f"Generated 5 {theme} SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
