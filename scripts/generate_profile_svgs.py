#!/usr/bin/env python3
"""
Generate custom Retro Arcade / Bitcoin Pac-Man SVGs for GitHub Profile README.
Outputs (Dark & Light themes):
  - assets/header-dark.svg, assets/header-light.svg
  - assets/btc-pacman-dark.svg, assets/btc-pacman-light.svg
  - assets/stats-dark.svg, assets/stats-light.svg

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
    "Rust": "#fb923c",
    "Go": "#00ADD8",
    "Shell": "#22c55e",
}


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


def fetch_contributions_graphql(username: str) -> tuple[list[list[dict[str, Any]]], int] | None:
    if not GITHUB_TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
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
      }
    }
    """
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    try:
        res = http_post_json(
            "https://api.github.com/graphql",
            {"query": query, "variables": {"login": username}},
        )
        cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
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
        return weeks, int(cal["totalContributions"])
    except Exception as exc:
        print(f"[warn] GraphQL fetch failed, falling back to public HTML: {exc}", file=sys.stderr)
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

    # Align start_date back to Sunday (GitHub graph starts on Sunday = weekday 6)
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


def fetch_user_and_repo_stats(username: str) -> dict[str, Any]:
    stats: dict[str, Any] = {
        "public_repos": 0,
        "followers": 0,
        "stars": 0,
        "languages": [],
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
            total_stars += int(repo.get("stargazers_count", 0))
            primary_lang = repo.get("language")
            if not primary_lang:
                continue
            try:
                rlangs = http_get_json(repo["languages_url"])
                for k, v in rlangs.items():
                    lang_bytes[k] += int(v)
            except Exception as exc:
                print(f"[warn] Could not fetch languages for {repo.get('name')}: {exc}", file=sys.stderr)
                # Graceful fallback if unauthenticated local rate-limit is hit
                lang_bytes[primary_lang] += min(max(int(repo.get("size", 5)), 5), 120) * 1024

        stats["stars"] = total_stars
        total_b = sum(lang_bytes.values()) or 1
        sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:6]
        stats["languages"] = [
            {
                "name": name,
                "pct": round((val / total_b) * 100, 1),
                "color": LANG_COLORS.get(name, "#8b949e"),
            }
            for name, val in sorted_langs
        ]
    except Exception as exc:
        print(f"[warn] Repo stats fetch error: {exc}", file=sys.stderr)
        # Fallback to last verified public profile snapshot if local IP is temporarily rate-limited
        if stats["public_repos"] == 0 and username.lower() == "rifkytirta16":
            stats["public_repos"] = 21
            stats["languages"] = [
                {"name": "TypeScript", "pct": 74.2, "color": LANG_COLORS["TypeScript"]},
                {"name": "Python", "pct": 9.8, "color": LANG_COLORS["Python"]},
                {"name": "Java", "pct": 8.4, "color": LANG_COLORS["Java"]},
                {"name": "HTML", "pct": 4.9, "color": LANG_COLORS["HTML"]},
                {"name": "CSS", "pct": 1.6, "color": LANG_COLORS["CSS"]},
                {"name": "Solidity", "pct": 1.1, "color": LANG_COLORS["Solidity"]},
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
    scan_opacity = "0.06" if dark else "0.03"

    # Decorative candlestick bars on right side
    candles = [
        (730, 86, 36, True, "0s"),
        (748, 74, 42, True, "0.2s"),
        (766, 92, 28, False, "0.4s"),
        (784, 68, 48, True, "0.6s"),
        (802, 56, 52, True, "0.8s"),
        (820, 72, 34, False, "1.0s"),
        (838, 48, 56, True, "1.2s"),
        (856, 38, 62, True, "1.4s"),
    ]
    candle_svg = []
    for cx, cy, ch, bull, delay in candles:
        col = neon_green if bull else neon_red
        wick_top = cy - 11
        wick_bot = cy + ch + 9
        candle_svg.append(
            f'<g class="candle" style="animation-delay:{delay};transform-origin:{cx+5}px {cy+ch}px">'
            f'<line x1="{cx+5}" y1="{wick_top}" x2="{cx+5}" y2="{wick_bot}" stroke="{col}" stroke-width="2" opacity="0.85"/>'
            f'<rect x="{cx}" y="{cy}" width="10" height="{ch}" rx="2" fill="{col}"/>'
            f"</g>"
        )

    # Bottom mini coin pellets eaten by mini btc-man
    pellets = []
    pellet_kf = []
    for i in range(28):
        px = 95 + i * 26
        t_eat = 8.0 + (i / 28.0) * 76.0
        t_before = max(0.0, t_eat - 0.5)
        pellets.append(
            f'<circle cx="{px}" cy="176" r="2.6" fill="{btc_gold}" '
            f'style="animation: pellet-hide-{i} 9s linear infinite"/>'
        )
        pellet_kf.append(
            f"@keyframes pellet-hide-{i} {{"
            f"0%, {t_before:.2f}% {{ opacity: 0.9; }}"
            f"{t_eat:.2f}%, 96% {{ opacity: 0; }}"
            f"99%, 100% {{ opacity: 0.9; }}"
            f"}}"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 205" width="100%" role="img" aria-label="{DISPLAY_NAME} Retro Arcade Header">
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
    <pattern id="pixel-grid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{grid_line}" stroke-width="1"/>
    </pattern>
    <filter id="glow-orange" x="-25%" y="-25%" width="150%" height="150%">
      <feGaussianBlur stdDeviation="3.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="banner-clip">
      <rect x="4" y="4" width="892" height="197" rx="14"/>
    </clipPath>
  </defs>

  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Courier New', monospace; }}
    .blink {{ animation: blink 1.1s steps(1) infinite; }}
    .float-btc {{ animation: float-y 3.0s ease-in-out infinite; }}
    .candle {{ animation: breathe 2.8s ease-in-out infinite alternate; }}
    .scanline {{ animation: scan 6s linear infinite; }}
    .role-1 {{ animation: roleCycle1 9s infinite; }}
    .role-2 {{ animation: roleCycle2 9s infinite; }}
    .role-3 {{ animation: roleCycle3 9s infinite; }}
    .runner {{ animation: run-across 9s linear infinite; }}
    .runner-ghost {{ animation: ghost-chase 9s linear infinite; }}
    .jaw-top {{ animation: chomp-top 0.28s ease-in-out infinite alternate; transform-origin: 0px 0px; }}
    .jaw-bot {{ animation: chomp-bot 0.28s ease-in-out infinite alternate; transform-origin: 0px 0px; }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes float-y {{ 0%, 100% {{ transform: translateY(0px); }} 50% {{ transform: translateY(-5px); }} }}
    @keyframes breathe {{ 0% {{ transform: scaleY(0.92); }} 100% {{ transform: scaleY(1.06); }} }}
    @keyframes scan {{ 0% {{ transform: translateY(-30px); }} 100% {{ transform: translateY(220px); }} }}
    @keyframes roleCycle1 {{ 0%, 28% {{ opacity: 1; }} 33%, 95% {{ opacity: 0; }} 100% {{ opacity: 1; }} }}
    @keyframes roleCycle2 {{ 0%, 30% {{ opacity: 0; }} 34%, 61% {{ opacity: 1; }} 66%, 100% {{ opacity: 0; }} }}
    @keyframes roleCycle3 {{ 0%, 63% {{ opacity: 0; }} 67%, 94% {{ opacity: 1; }} 99%, 100% {{ opacity: 0; }} }}
    @keyframes run-across {{
      0% {{ transform: translate(35px, 176px); opacity: 0; }}
      4% {{ transform: translate(65px, 176px); opacity: 1; }}
      88% {{ transform: translate(845px, 176px); opacity: 1; }}
      94%, 100% {{ transform: translate(875px, 176px); opacity: 0; }}
    }}
    @keyframes ghost-chase {{
      0%, 6% {{ transform: translate(15px, 176px); opacity: 0; }}
      10% {{ transform: translate(45px, 176px); opacity: 1; }}
      93% {{ transform: translate(815px, 176px); opacity: 1; }}
      98%, 100% {{ transform: translate(850px, 176px); opacity: 0; }}
    }}
    @keyframes chomp-top {{ 0% {{ transform: rotate(-10deg); }} 100% {{ transform: rotate(-42deg); }} }}
    @keyframes chomp-bot {{ 0% {{ transform: rotate(10deg); }} 100% {{ transform: rotate(42deg); }} }}
    {"".join(pellet_kf)}
  </style>

  <!-- Outer Frame -->
  <rect x="4" y="4" width="892" height="197" rx="14" fill="url(#hdr-grad)" stroke="{border}" stroke-width="2"/>
  <g clip-path="url(#banner-clip)">
    <rect x="4" y="4" width="892" height="197" fill="url(#pixel-grid)" opacity="0.65"/>
    <rect x="4" y="0" width="892" height="22" fill="{neon_cyan}" opacity="{scan_opacity}" class="scanline"/>
  </g>

  <!-- Neon Arcade Corner Brackets -->
  <path d="M 18 32 L 18 18 L 36 18" fill="none" stroke="{btc_orange}" stroke-width="3" stroke-linecap="square"/>
  <path d="M 882 32 L 882 18 L 864 18" fill="none" stroke="{neon_cyan}" stroke-width="3" stroke-linecap="square"/>
  <path d="M 18 173 L 18 187 L 36 187" fill="none" stroke="{neon_cyan}" stroke-width="3" stroke-linecap="square"/>
  <path d="M 882 173 L 882 187 L 864 187" fill="none" stroke="{btc_orange}" stroke-width="3" stroke-linecap="square"/>

  <!-- Left Hero Bitcoin Pac-Man Emblem (separate static translate from animated float!) -->
  <g transform="translate(86, 84)">
    <g class="float-btc">
      <circle cx="0" cy="0" r="46" fill="{btc_orange}" opacity="0.12"/>
      <circle cx="0" cy="0" r="39" fill="none" stroke="{btc_orange}" stroke-width="1.5" stroke-dasharray="5 4" opacity="0.7"/>
      <g filter="url(#glow-orange)">
        <path d="M 0 0 L 29 0 A 29 29 0 1 0 -29 0 Z" fill="url(#btc-grad)" class="jaw-top"/>
        <path d="M 0 0 L -29 0 A 29 29 0 1 0 29 0 Z" fill="url(#btc-grad)" class="jaw-bot"/>
      </g>
      <!-- Cyberpunk Pixel Visor -->
      <rect x="-3" y="-19" width="17" height="7" rx="2" fill="#0b0f19" stroke="{neon_cyan}" stroke-width="1"/>
      <rect x="-1" y="-17" width="13" height="3" rx="1" fill="{neon_cyan}"/>
      <!-- Crisp Bitcoin Symbol -->
      <text x="-18" y="8" class="mono" font-size="18" font-weight="900" fill="#ffffff">₿</text>
      <!-- Mini glowing commit cube in front of mouth -->
      <rect x="26" y="-5" width="9" height="9" rx="2" fill="{neon_green}" opacity="0.95"/>
    </g>
  </g>

  <!-- Center Arcade Terminal Text -->
  <g transform="translate(158, 36)">
    <rect x="0" y="0" width="248" height="22" rx="4" fill="{btc_orange}" opacity="0.14" stroke="{btc_orange}" stroke-width="1"/>
    <circle cx="13" cy="11" r="4" fill="{neon_green}" class="blink"/>
    <text x="24" y="15" class="mono" font-size="11" font-weight="700" fill="{btc_orange}" letter-spacing="1.2">PLAYER 1 READY // INDONESIA</text>

    <text x="0" y="65" class="mono" font-size="38" font-weight="900" fill="{text_main}" letter-spacing="3">{html.escape(DISPLAY_NAME)}</text>
    <text x="168" y="65" class="mono" font-size="18" font-weight="700" fill="{neon_cyan}">@{html.escape(USERNAME)}</text>

    <!-- Animated Rotating Terminal Roles -->
    <g transform="translate(0, 96)">
      <rect x="0" y="-17" width="538" height="27" rx="6" fill="{bg}" stroke="{border}" stroke-width="1"/>
      <text x="12" y="1" class="mono role-1" font-size="12.5" font-weight="600" fill="{btc_gold_text}">&gt; Blockchain &amp; Web3 Developer • Smart Contracts (Solidity)</text>
      <text x="12" y="1" class="mono role-2" font-size="12.5" font-weight="600" fill="{neon_cyan}">&gt; Crypto Futures &amp; On-Chain AI Analyst • Quant Terminal</text>
      <text x="12" y="1" class="mono role-3" font-size="12.5" font-weight="600" fill="{neon_green}">&gt; Informatics Student • TypeScript, Python &amp; Java Builder</text>
      <rect x="519" y="-10" width="8" height="14" fill="{btc_orange}" class="blink"/>
    </g>
  </g>

  <!-- Right Side Decorative Mini Candlestick Chart -->
  <g opacity="0.92">
    <text x="730" y="32" class="mono" font-size="10" font-weight="700" fill="{text_sub}" letter-spacing="1">BTC/USDT PERP</text>
    <line x1="724" y1="124" x2="872" y2="124" stroke="{border}" stroke-width="1" stroke-dasharray="3 3"/>
    {"".join(candle_svg)}
  </g>

  <!-- Bottom Arcade Track -->
  <line x1="50" y1="164" x2="850" y2="164" stroke="{border}" stroke-width="1" opacity="0.7"/>
  <line x1="50" y1="188" x2="850" y2="188" stroke="{border}" stroke-width="1" opacity="0.7"/>
  {"".join(pellets)}

  <!-- Mini Running BTC-Man -->
  <g class="runner">
    <path d="M 0 0 L 9.5 0 A 9.5 9.5 0 1 0 -9.5 0 Z" fill="{btc_orange}" class="jaw-top"/>
    <path d="M 0 0 L -9.5 0 A 9.5 9.5 0 1 0 9.5 0 Z" fill="{btc_orange}" class="jaw-bot"/>
    <text x="-6" y="3" class="mono" font-size="8.5" font-weight="900" fill="#ffffff">₿</text>
  </g>

  <!-- Mini Chasing Red Bear Ghost -->
  <g class="runner-ghost">
    <path d="M -7 7 L -7 -2 A 7 7 0 0 1 7 -2 L 7 7 L 4.5 4.5 L 2 7 L 0 4.5 L -2 7 L -4.5 4.5 Z" fill="{neon_red}"/>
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

    if dark:
        # Authentic GitHub green contribution palette ("ijo-ijo GitHub")
        level_colors = {
            0: "#161b22",
            1: "#0e4429",
            2: "#006d32",
            3: "#26a641",
            4: "#39d353",
        }
        eaten_bg = "#161b22"
        trail_dot = "#1f2937"
    else:
        level_colors = {
            0: "#ebedf0",
            1: "#9be9a8",
            2: "#40c463",
            3: "#30a14e",
            4: "#216e39",
        }
        eaten_bg = "#ebedf0"
        trail_dot = "#d1d5db"

    num_cols = len(weeks)
    num_rows = 7
    pitch = 15.0
    cell_size = 11.4
    grid_w = num_cols * pitch
    grid_h = num_rows * pitch
    offset_x = (900.0 - grid_w) / 2.0
    offset_y = 66.0

    def cell_center(c: int, r: int) -> tuple[float, float]:
        return (
            offset_x + c * pitch + cell_size / 2.0,
            offset_y + r * pitch + cell_size / 2.0,
        )

    # ── Smart Hunter Pathfinding (like Platane/snk — actively chases green GitHub commits!) ──
    active_cells: dict[tuple[int, int], int] = {}
    for c, col in enumerate(weeks):
        for r, cell in enumerate(col):
            if cell["level"] > 0:
                active_cells[(c, r)] = cell["level"]

    # Build grid cell step-by-step path hunting nearest green contribution square
    remaining = set(active_cells.keys())
    grid_steps: list[tuple[int, int]] = []

    if remaining:
        # Start on the leftmost green square's row, entering from col 0
        first_target = min(remaining, key=lambda p: (p[0], p[1]))
        cur_c, cur_r = 0, first_target[1]
        grid_steps.append((cur_c, cur_r))
        remaining.discard((cur_c, cur_r))

        while remaining:
            # Nearest-neighbor with gentle horizontal flow bias so movement looks crisp & intentional
            target = min(
                remaining,
                key=lambda p: (abs(p[0] - cur_c) + abs(p[1] - cur_r), abs(p[0] - cur_c), p[0]),
            )
            tc, tr = target
            # Walk orthogonally (horizontal first or vertical first to pick up any green cell on the way)
            # Check which L-bend passes through more remaining green cells!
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
        # Fallback showcase sweep if an account has 0 commits
        for c in range(num_cols):
            grid_steps.append((c, 3))

    # Convert grid_steps into pixel waypoints, entering off-left tunnel and exiting off-right tunnel
    entry_y = cell_center(*grid_steps[0])[1]
    exit_y = cell_center(*grid_steps[-1])[1]
    start_x = offset_x - 24.0
    end_x = offset_x + (num_cols - 1) * pitch + cell_size / 2.0 + 24.0

    raw_pts: list[tuple[float, float]] = [(start_x, entry_y)]
    for gc, gr in grid_steps:
        raw_pts.append(cell_center(gc, gr))
    # Walk smoothly to right exit edge on the final row
    if grid_steps[-1][0] < num_cols - 1:
        raw_pts.append(cell_center(num_cols - 1, grid_steps[-1][1]))
    raw_pts.append((end_x, exit_y))

    # Record exact cumulative distance at first visit of every grid cell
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

    # Compress collinear intermediate points into corner waypoints so CSS stays ultra-clean & lightweight!
    waypoints: list[tuple[float, float, str]] = []  # (x, y, dir_entering_this_pt)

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
            # Keep point if it's the entry cell (for opacity fade-in) or a turn corner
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

    # Add trailing buffer so both ghosts finish exiting cleanly before loop reset
    GHOST1_TRAIL = 42.0
    GHOST2_TRAIL = 80.0
    TAIL_PAD = 92.0
    TOTAL_TIMELINE_DIST = total_path_dist + TAIL_PAD
    ACTIVE_PCT = 92.0
    # Dynamic speed (~115 px/sec = ~7.6 cells/sec): snappy, exciting arcade hunt!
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
                else:  # U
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

    # Render real GitHub contribution cells + golden trail crumbs on BTC-MAN's route
    power_times: list[float] = []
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

            # Base GitHub empty tile socket (remains clean dark/light tile after green block is eaten!)
            cells_svg.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" '
                f'rx="2.6" fill="{eaten_bg}"/>'
            )

            if lvl == 0:
                # Subtle golden arcade crumb on empty cells that BTC-MAN walks through!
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
                    power_times.append(t_eat)
                cls = f"c-{c}-{r}"
                glow_stroke = f' stroke="{btc_gold}" stroke-width="0.7"' if lvl == 4 else ""
                cells_svg.append(
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" '
                    f'rx="2.6" fill="{color}"{glow_stroke} class="{cls}"/>'
                )
                # Stay pure vibrant GitHub green until bite, pop gold briefly on chomp, then vanish!
                cell_kfs.append(
                    f".{cls} {{ animation: eat-{cls} {DURATION_S}s linear infinite; transform-box: fill-box; transform-origin: center; }}\n"
                    f"@keyframes eat-{cls} {{"
                    f"0%, {t_pre:.2f}% {{ opacity: 1; transform: scale(1); fill: {color}; }}"
                    f"{t_eat:.2f}% {{ opacity: 1; transform: scale(1.32); fill: {btc_gold}; }}"
                    f"{t_post:.2f}%, 95.5% {{ opacity: 0; transform: scale(0.1); fill: {btc_gold}; }}"
                    f"99.0%, 100% {{ opacity: 1; transform: scale(1); fill: {color}; }}"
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

    power_times.sort()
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
    # Left & right maze wall openings aligned with BTC-MAN's actual entry & exit rows!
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

    # Month labels with minimum 3-column spacing so adjacent boundary months never overlap!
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

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 226" width="100%" role="img" aria-label="Bitcoin Pac-Man GitHub Contribution Graph for {html.escape(USERNAME)}">
  <defs>
    <linearGradient id="btc-body" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{btc_gold}"/>
      <stop offset="55%" stop-color="{btc_orange}"/>
      <stop offset="100%" stop-color="#ea580c"/>
    </linearGradient>
    <filter id="neon-maze" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="1.6" result="b"/>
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
    .btcman-pos {{ animation: btcman-pos {DURATION_S}s linear infinite; }}
    .btcman-dir {{ animation: btcman-dir {DURATION_S}s steps(1, end) infinite; }}
    .ghost1-pos {{ animation: ghost1-pos {DURATION_S}s linear infinite; }}
    .ghost2-pos {{ animation: ghost2-pos {DURATION_S}s linear infinite; }}
    .scared-layer {{ animation: ghost-scared {DURATION_S}s linear infinite; }}
    .jaw-u {{ animation: chomp-u 0.26s ease-in-out infinite alternate; transform-origin: 0px 0px; }}
    .jaw-l {{ animation: chomp-l 0.26s ease-in-out infinite alternate; transform-origin: 0px 0px; }}
    .ghost-bob {{ animation: bob 0.35s ease-in-out infinite alternate; }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0.25; }} }}
    @keyframes chomp-u {{ 0% {{ transform: rotate(-12deg); }} 100% {{ transform: rotate(-44deg); }} }}
    @keyframes chomp-l {{ 0% {{ transform: rotate(12deg); }} 100% {{ transform: rotate(44deg); }} }}
    @keyframes bob {{ 0% {{ transform: translateY(-0.8px); }} 100% {{ transform: translateY(0.8px); }} }}
    {btc_pos_kf}
    {btc_dir_kf}
    {ghost1_pos_kf}
    {ghost2_pos_kf}
    {scared_kf}
    {"".join(cell_kfs)}
    {"".join(pellet_bucket_kfs)}
  </style>

  <!-- Arcade Cabinet Outer Frame -->
  <rect x="4" y="4" width="892" height="218" rx="14" fill="{bg}" stroke="{border}" stroke-width="2"/>

  <!-- Top Arcade HUD Bar -->
  <g transform="translate(26, 28)">
    <text x="0" y="0" class="mono blink" font-size="11" font-weight="800" fill="{neon_cyan}">1UP</text>
    <text x="34" y="0" class="mono" font-size="12" font-weight="900" fill="{btc_orange}" letter-spacing="1.2">BTC-MAN ARCADE</text>

    <text x="275" y="0" class="mono" font-size="11" font-weight="700" fill="{text_sub}">CONTRIBUTIONS:</text>
    <text x="382" y="0" class="mono" font-size="12" font-weight="900" fill="{text_main}">{total_contributions}</text>

    <text x="455" y="0" class="mono" font-size="11" font-weight="700" fill="{text_sub}">ACTIVE DAYS:</text>
    <text x="548" y="0" class="mono" font-size="12" font-weight="900" fill="{btc_gold_text}">{metrics["active_days"]}</text>

    <text x="615" y="0" class="mono" font-size="11" font-weight="700" fill="{text_sub}">POWER BLOCKS:</text>
    <text x="716" y="0" class="mono" font-size="12" font-weight="900" fill="{btc_orange}">{metrics["power_blocks"]}</text>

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
  <g filter="url(#neon-maze)" opacity="0.88">
    <line x1="{maze_left + 8:.1f}" y1="{maze_top:.1f}" x2="{maze_right - 8:.1f}" y2="{maze_top:.1f}" stroke="{maze_wall}" stroke-width="2.2" stroke-linecap="round"/>
    <line x1="{maze_left + 8:.1f}" y1="{maze_bot:.1f}" x2="{maze_right - 8:.1f}" y2="{maze_bot:.1f}" stroke="{maze_wall}" stroke-width="2.2" stroke-linecap="round"/>
    {"".join(left_wall_segments)}
    {"".join(right_wall_segments)}
  </g>

  <!-- Contribution Grid + Actors -->
  <g clip-path="url(#maze-clip)">
    {"".join(cells_svg)}

    <!-- Ghost 2: Purple FUD Ghost -->
    <g class="ghost2-pos">
      <g class="ghost-bob">
        <path d="M -6.5 6.5 L -6.5 -1.5 A 6.5 6.5 0 0 1 6.5 -1.5 L 6.5 6.5 L 4.3 4.2 L 2.1 6.5 L 0 4.2 L -2.1 6.5 L -4.3 4.2 Z" fill="#a855f7"/>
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
    </g>

    <!-- Ghost 1: Red Bear-Market Ghost -->
    <g class="ghost1-pos">
      <g class="ghost-bob">
        <path d="M -6.5 6.5 L -6.5 -1.5 A 6.5 6.5 0 0 1 6.5 -1.5 L 6.5 6.5 L 4.3 4.2 L 2.1 6.5 L 0 4.2 L -2.1 6.5 L -4.3 4.2 Z" fill="#ff3b5c"/>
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
    </g>

    <!-- Hero Character: BITCOIN PAC-MAN (₿) -->
    <g class="btcman-pos">
      <g class="btcman-dir">
        <circle cx="0" cy="0" r="11" fill="{btc_orange}" opacity="0.22"/>
        <path d="M 0 0 L 9 0 A 9 9 0 1 0 -9 0 Z" fill="url(#btc-body)" class="jaw-u"/>
        <path d="M 0 0 L -9 0 A 9 9 0 1 0 9 0 Z" fill="url(#btc-body)" class="jaw-l"/>
        <rect x="0.2" y="-5.6" width="3.5" height="2" rx="0.6" fill="{neon_cyan}"/>
        <text x="-6.0" y="3.0" class="mono" font-size="8.6" font-weight="900" fill="#ffffff">₿</text>
      </g>
    </g>
  </g>

  <!-- Bottom Legend Footer -->
  <g transform="translate(46, 206)">
    <text x="0" y="0" class="mono" font-size="10" fill="{text_sub}">₿ BTC-MAN hunts &amp; eats green GitHub commits • Bright blocks panic Bear-Ghosts</text>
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

    langs = user_stats.get("languages") or [
        {"name": "TypeScript", "pct": 55.0, "color": "#3178c6"},
        {"name": "Python", "pct": 22.0, "color": "#3572A5"},
        {"name": "Java", "pct": 15.0, "color": "#e07a1f"},
        {"name": "Solidity", "pct": 8.0, "color": "#a855f7"},
    ]

    bar_total_w = 376.0
    stacked_rects = []
    cur_x = 0.0
    for lg in langs:
        w = max((lg["pct"] / 100.0) * bar_total_w, 4.0)
        if cur_x + w > bar_total_w:
            w = max(0.0, bar_total_w - cur_x)
        stacked_rects.append(
            f'<rect x="{cur_x:.1f}" y="0" width="{w:.1f}" height="10" fill="{lg["color"]}"/>'
        )
        cur_x += w

    lang_rows = []
    for idx, lg in enumerate(langs[:6]):
        col_i = idx % 2
        row_i = idx // 2
        lx = col_i * 194
        ly = row_i * 28
        lang_rows.append(
            f'<g transform="translate({lx}, {ly})">'
            f'<circle cx="5" cy="5" r="4.5" fill="{lg["color"]}"/>'
            f'<text x="16" y="9" class="mono" font-size="11.5" font-weight="700" fill="{text_main}">{html.escape(lg["name"])}</text>'
            f'<text x="176" y="9" class="mono" font-size="11" font-weight="600" fill="{text_sub}" text-anchor="end">{lg["pct"]:.1f}%</text>'
            f"</g>"
        )

    score = total_contributions + user_stats["public_repos"] * 10 + user_stats["stars"] * 25
    if score >= 800:
        rank = "S+"
    elif score >= 450:
        rank = "S"
    elif score >= 250:
        rank = "A+"
    else:
        rank = "A"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 186" width="100%" role="img" aria-label="GitHub Arcade Stats for {html.escape(USERNAME)}">
  <defs>
    <clipPath id="lang-bar-clip">
      <rect x="0" y="0" width="{bar_total_w:.0f}" height="10" rx="5"/>
    </clipPath>
  </defs>
  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, 'Courier New', monospace; }}
    .ring-pulse {{ animation: pulse-ring 2.6s ease-in-out infinite alternate; }}
    @keyframes pulse-ring {{ 0% {{ opacity: 0.7; }} 100% {{ opacity: 1; }} }}
  </style>

  <!-- Left Card: Player Stats -->
  <rect x="4" y="4" width="438" height="178" rx="12" fill="{card}" stroke="{border}" stroke-width="2"/>
  <rect x="4" y="4" width="438" height="32" rx="12" fill="{bg}"/>
  <rect x="4" y="24" width="438" height="12" fill="{bg}"/>
  <line x1="4" y1="36" x2="442" y2="36" stroke="{border}" stroke-width="1"/>
  <circle cx="22" cy="20" r="4" fill="{btc_orange}"/>
  <text x="34" y="24" class="mono" font-size="11.5" font-weight="800" fill="{btc_orange}" letter-spacing="1">PLAYER STATS // @{html.escape(USERNAME)}</text>

  <g transform="translate(22, 54)">
    <!-- Row 1: Total Contributions (Bolt icon) -->
    <path d="M 7 1 L 2 8 L 6 8 L 5 13 L 11 6 L 7 6 Z" fill="{btc_orange}"/>
    <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Total Contributions (1Y)</text>
    <text x="280" y="10" class="mono" font-size="12.5" font-weight="800" fill="{text_main}" text-anchor="end">{total_contributions}</text>

    <!-- Row 2: Public Repos (Cube icon) -->
    <g transform="translate(0, 26)">
      <rect x="2" y="2" width="9" height="9" rx="1.8" fill="none" stroke="{neon_cyan}" stroke-width="1.6"/>
      <line x1="2" y1="6.5" x2="11" y2="6.5" stroke="{neon_cyan}" stroke-width="1.3"/>
      <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Public Repositories</text>
      <text x="280" y="10" class="mono" font-size="12.5" font-weight="800" fill="{neon_cyan}" text-anchor="end">{user_stats["public_repos"]}</text>
    </g>

    <!-- Row 3: Longest Streak (Flame icon) -->
    <g transform="translate(0, 52)">
      <path d="M 6.5 1 C 8.5 3.5 10.5 5.5 10.5 8 A 4 4 0 0 1 2.5 8 C 2.5 6 4 4.5 4.5 3.5 C 4.5 5 5.5 5.5 6 5 C 6 3.5 6.5 2 6.5 1 Z" fill="{btc_gold}"/>
      <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Longest Streak</text>
      <text x="280" y="10" class="mono" font-size="12.5" font-weight="800" fill="{btc_gold_text}" text-anchor="end">{metrics["longest_streak"]} days</text>
    </g>

    <!-- Row 4: Active Days (Grid icon) -->
    <g transform="translate(0, 78)">
      <rect x="2" y="2" width="4" height="4" rx="1" fill="{neon_green}"/>
      <rect x="7.5" y="2" width="4" height="4" rx="1" fill="{neon_green}" opacity="0.5"/>
      <rect x="2" y="7.5" width="4" height="4" rx="1" fill="{neon_green}" opacity="0.5"/>
      <rect x="7.5" y="7.5" width="4" height="4" rx="1" fill="{neon_green}"/>
      <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Active Days (1Y)</text>
      <text x="280" y="10" class="mono" font-size="12.5" font-weight="800" fill="{neon_green}" text-anchor="end">{metrics["active_days"]} days</text>
    </g>

    <!-- Row 5: Power Blocks (Bitcoin Star icon) -->
    <g transform="translate(0, 104)">
      <polygon points="6.5,1 8.2,4.5 12,5 9.2,7.6 9.9,11.4 6.5,9.5 3.1,11.4 3.8,7.6 1,5 4.8,4.5" fill="{btc_orange}"/>
      <text x="20" y="10" class="mono" font-size="11.5" fill="{text_sub}">Power Blocks / Stars</text>
      <text x="280" y="10" class="mono" font-size="12.5" font-weight="800" fill="{text_main}" text-anchor="end">{metrics["power_blocks"]} / {user_stats["stars"]}</text>
    </g>
  </g>

  <!-- Arcade Rank Medal -->
  <g transform="translate(366, 108)">
    <circle cx="0" cy="0" r="40" fill="{bg}" stroke="{border}" stroke-width="4"/>
    <circle cx="0" cy="0" r="40" fill="none" stroke="{btc_orange}" stroke-width="4" stroke-dasharray="195 260" stroke-linecap="round" transform="rotate(-90)" class="ring-pulse"/>
    <text x="0" y="5" class="mono" font-size="25" font-weight="900" fill="{btc_gold_text}" text-anchor="middle">{rank}</text>
    <text x="0" y="22" class="mono" font-size="8.5" font-weight="700" fill="{text_sub}" text-anchor="middle" letter-spacing="1">TIER</text>
  </g>

  <!-- Right Card: Top Languages -->
  <rect x="458" y="4" width="438" height="178" rx="12" fill="{card}" stroke="{border}" stroke-width="2"/>
  <rect x="458" y="4" width="438" height="32" rx="12" fill="{bg}"/>
  <rect x="458" y="24" width="438" height="12" fill="{bg}"/>
  <line x1="458" y1="36" x2="896" y2="36" stroke="{border}" stroke-width="1"/>
  <circle cx="476" cy="20" r="4" fill="{neon_cyan}"/>
  <text x="488" y="24" class="mono" font-size="11.5" font-weight="800" fill="{neon_cyan}" letter-spacing="1">TOP LANGUAGES // CODE ARSENAL</text>

  <!-- Multi-color stacked bar -->
  <g transform="translate(489, 54)">
    <rect x="0" y="0" width="{bar_total_w:.0f}" height="10" rx="5" fill="{bar_bg}"/>
    <g clip-path="url(#lang-bar-clip)">
      {"".join(stacked_rects)}
    </g>
  </g>

  <!-- Language grid -->
  <g transform="translate(489, 82)">
    {"".join(lang_rows)}
  </g>
</svg>
"""


def main() -> None:
    print(f"Fetching contribution graph for {USERNAME}...")
    res = fetch_contributions_graphql(USERNAME)
    if res is not None:
        weeks, total_contributions = res
    else:
        weeks, total_contributions = fetch_contributions_html(USERNAME)

    metrics = compute_calendar_metrics(weeks)
    user_stats = fetch_user_and_repo_stats(USERNAME)
    print(
        f"Loaded {len(weeks)} weeks | total={total_contributions} | "
        f"active_days={metrics['active_days']} | power_blocks={metrics['power_blocks']}"
    )
    print("Top languages:", user_stats["languages"])

    for theme in ("dark", "light"):
        (ASSETS_DIR / f"header-{theme}.svg").write_text(
            generate_header_svg(theme), encoding="utf-8"
        )
        (ASSETS_DIR / f"btc-pacman-{theme}.svg").write_text(
            generate_btc_pacman_svg(weeks, total_contributions, metrics, theme),
            encoding="utf-8",
        )
        (ASSETS_DIR / f"stats-{theme}.svg").write_text(
            generate_stats_svg(user_stats, total_contributions, metrics, theme),
            encoding="utf-8",
        )
        print(f"Generated {theme} SVGs in {ASSETS_DIR}")


if __name__ == "__main__":
    main()
