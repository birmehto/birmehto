#!/usr/bin/env python3
"""Generate dynamic tokyonight SVGs (contributions + featured cards) for output branch."""

import html
import json
import os
import urllib.request
import xml.etree.ElementTree as ET


def fetch_github(username: str, token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          nodes { name stargazerCount forkCount }
        }
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays { contributionCount date }
            }
          }
        }
      }
    }
    """
    body = json.dumps({"query": query, "variables": {"login": username}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "birmehto-profile-graphs",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if "errors" in payload:
        raise RuntimeError(payload["errors"])
    return payload["data"]["user"]


def fetch_pub_version(package: str, fallback: str) -> str:
    try:
        req = urllib.request.Request(
            f"https://pub.dev/api/packages/{package}",
            headers={"User-Agent": "birmehto-profile-graphs"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["latest"]["version"]
    except Exception:
        return fallback


def cell_color(count: int) -> str:
    if count == 0:
        return "#1e2030"
    if count <= 2:
        return "#2b3b63"
    if count <= 5:
        return "#415ca8"
    if count <= 9:
        return "#7aa2f7"
    return "#bb9af7"


def smooth_path(points: list[tuple[float, float]]) -> str:
    if not points:
        return ""
    d = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    for i in range(1, len(points)):
        x0, y0 = points[i - 1]
        x1, y1 = points[i]
        cx = (x0 + x1) / 2
        d += f" C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
    return d


def build_contributions_svg(user: dict) -> str:
    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contribs = cal["totalContributions"]
    stars = sum(r["stargazerCount"] for r in user["repositories"]["nodes"])
    forks = sum(r["forkCount"] for r in user["repositories"]["nodes"])
    weeks = cal["weeks"][-52:]

    week_totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    max_w = max(week_totals) if week_totals and max(week_totals) > 0 else 1

    cells = []
    cell_w, cell_h, gap = 12, 10, 3.6
    start_x, start_y = 22, 54
    for wi, w in enumerate(weeks):
        for di, d in enumerate(w["contributionDays"]):
            x = start_x + wi * (cell_w + gap)
            y = start_y + di * (cell_h + gap)
            cells.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_w}" height="{cell_h}" '
                f'rx="2.5" fill="{cell_color(d["contributionCount"])}"/>'
            )

    pts = []
    n = len(week_totals)
    plot_x0, plot_w = 22, 810
    plot_y0, plot_h = 224, 46
    for i, val in enumerate(week_totals):
        px = plot_x0 + (i / max(n - 1, 1)) * plot_w
        py = plot_y0 - (val / max_w) * plot_h
        pts.append((px, py))

    line_d = smooth_path(pts)
    area_d = f"{line_d} L{pts[-1][0]:.1f},{plot_y0} L{pts[0][0]:.1f},{plot_y0} Z"
    peak_i = max(range(len(week_totals)), key=lambda i: week_totals[i])
    pk_x, pk_y = pts[peak_i]
    pk_val = week_totals[peak_i]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="854" height="246" viewBox="0 0 854 246" fill="none">
  <defs>
    <linearGradient id="lineGrad" x1="0" y1="0" x2="854" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#7aa2f7"/>
      <stop offset="60%" stop-color="#bb9af7"/>
      <stop offset="100%" stop-color="#7dcfff"/>
    </linearGradient>
    <linearGradient id="areaGrad" x1="0" y1="174" x2="0" y2="226" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#7aa2f7" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#bb9af7" stop-opacity="0.02"/>
    </linearGradient>
  </defs>

  <rect x="1" y="1" width="852" height="244" rx="12" fill="#16161e" stroke="#292e42" stroke-width="1.5"/>
  <path d="M1,13 Q1,1 13,1 L841,1 Q853,1 853,13 L853,36 L1,36 Z" fill="#1a1b26"/>
  <line x1="1" y1="36" x2="853" y2="36" stroke="#292e42" stroke-width="1"/>

  <circle cx="18" cy="18.5" r="4" fill="#9ece6a"/>
  <text x="31" y="22" font-family="'Segoe UI', Inter, system-ui, sans-serif" font-size="12" font-weight="600" fill="#c0caf5">Contribution Activity</text>

  <text x="834" y="22" text-anchor="end" font-family="'Fira Code', 'JetBrains Mono', monospace" font-size="11.5" fill="#a9b1d6">
    <tspan fill="#7aa2f7" font-weight="600">{total_contribs}</tspan><tspan fill="#565f89"> commits  •  </tspan><tspan fill="#bb9af7" font-weight="600">★ {stars}</tspan><tspan fill="#565f89">  •  </tspan><tspan fill="#7dcfff" font-weight="600">⑂ {forks}</tspan>
  </text>

  {"".join(cells)}

  <line x1="22" y1="160" x2="832" y2="160" stroke="#292e42" stroke-width="1"/>
  <text x="22" y="174" font-family="'Fira Code', 'JetBrains Mono', monospace" font-size="10" fill="#565f89">WEEKLY MOMENTUM</text>
  <text x="832" y="174" text-anchor="end" font-family="'Fira Code', 'JetBrains Mono', monospace" font-size="10" fill="#565f89">PEAK: <tspan fill="#7dcfff">{pk_val} commits/wk</tspan></text>

  <path d="{area_d}" fill="url(#areaGrad)"/>
  <path d="{line_d}" stroke="url(#lineGrad)" stroke-width="2.2" stroke-linecap="round" fill="none"/>
  <circle cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="4" fill="#7dcfff" stroke="#16161e" stroke-width="1.5"/>
</svg>
"""
    ET.fromstring(svg)
    return svg


def build_card_svg(name: str, badge: str, accent: str, line1: str, line2: str, tags: list[str]) -> str:
    tag_els = []
    tx = 18.0
    for t in tags:
        w = len(t) * 7.2 + 18
        tag_els.append(
            f'<rect x="{tx:.0f}" y="92" width="{w:.0f}" height="20" rx="6" fill="#24283b" stroke="#292e42" stroke-width="1"/>'
            f'<text x="{tx + w / 2:.1f}" y="105.5" text-anchor="middle" font-family="\'Fira Code\', monospace" font-size="10.5" fill="#a9b1d6">{html.escape(t)}</text>'
        )
        tx += w + 7

    bw = len(badge) * 7.2 + 18
    bx = 402 - bw

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="128" viewBox="0 0 420 128" fill="none">
  <defs>
    <clipPath id="clip">
      <rect x="1" y="1" width="418" height="126" rx="12"/>
    </clipPath>
  </defs>
  <g clip-path="url(#clip)">
    <rect x="1" y="1" width="418" height="126" rx="12" fill="#16161e"/>
    <rect x="1" y="1" width="418" height="2.5" fill="{accent}" fill-opacity="0.85"/>
    <circle cx="23" cy="26" r="4" fill="{accent}"/>
    <text x="35" y="30" font-family="'Segoe UI', Inter, system-ui, sans-serif" font-size="15" font-weight="700" fill="#ffffff">{html.escape(name)}</text>
    <rect x="{bx:.0f}" y="15" width="{bw:.0f}" height="21" rx="10.5" fill="#24283b" stroke="#414868" stroke-width="1"/>
    <text x="{bx + bw / 2:.1f}" y="29" text-anchor="middle" font-family="'Fira Code', monospace" font-size="10.5" font-weight="600" fill="{accent}">{html.escape(badge)}</text>
    <text x="18" y="56" font-family="'Segoe UI', Inter, system-ui, sans-serif" font-size="12.5" fill="#a9b1d6">
      <tspan x="18" dy="0">{html.escape(line1)}</tspan>
      <tspan x="18" dy="18">{html.escape(line2)}</tspan>
    </text>
    {"".join(tag_els)}
    <text x="402" y="106" text-anchor="end" font-family="'Fira Code', monospace" font-size="12" fill="#565f89">↗</text>
  </g>
  <rect x="1" y="1" width="418" height="126" rx="12" stroke="#292e42" stroke-width="1.5"/>
</svg>
"""
    ET.fromstring(svg)
    return svg


def main() -> None:
    username = os.environ["GITHUB_REPOSITORY_OWNER"]
    token = os.environ["GITHUB_TOKEN"]
    os.makedirs("dist", exist_ok=True)

    user = fetch_github(username, token)
    stars_by_repo = {r["name"]: r["stargazerCount"] for r in user["repositories"]["nodes"]}

    outputs = {
        "contributions.svg": build_contributions_svg(user),
        "card-freedium.svg": build_card_svg(
            "Freedium",
            f"★ {stars_by_repo.get('Freedium', 0)}",
            "#7aa2f7",
            "Offline-first Medium reader with mirror",
            "fallback, themes & zero tracking.",
            ["Flutter", "Drift", "Riverpod"],
        ),
        "card-jsonic.svg": build_card_svg(
            "jsonic",
            f"★ {stars_by_repo.get('jsonic', 0)}",
            "#7dcfff",
            "Cross-platform JSON viewer powered by",
            "a native Rust parser, diff & schema check.",
            ["Flutter", "Rust"],
        ),
        "card-riverpod.svg": build_card_svg(
            "riverpod_timeline",
            f"pub v{fetch_pub_version('riverpod_timeline', '1.1.2')}",
            "#bb9af7",
            "State-inspection & time-travel",
            "debugging package for Riverpod.",
            ["Dart", "Riverpod"],
        ),
        "card-dropx.svg": build_card_svg(
            "DropX",
            f"pub v{fetch_pub_version('dropx', '0.0.2')}",
            "#9ece6a",
            "Customizable Flutter dropdown widget",
            "with full keyboard navigation.",
            ["Flutter", "Dart"],
        ),
    }

    for filename, content in outputs.items():
        with open(os.path.join("dist", filename), "w", encoding="utf-8") as fh:
            fh.write(content)


if __name__ == "__main__":
    main()
