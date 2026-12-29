#!/usr/bin/env python3
"""Generate VOID // SIGNAL dynamic SVGs: 3D isometric contribution skyline + brutalist project ledger."""

from datetime import datetime
import html
import json
import math
import os
import urllib.request
import xml.etree.ElementTree as ET


def fetch_github(username: str, token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          totalCount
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
        return str(data["latest"]["version"])
    except Exception:
        return fallback


def compute_streaks(days: list[dict]) -> tuple[int, int]:
    longest = 0
    running = 0
    for d in days:
        if d.get("contributionCount", 0) > 0:
            running += 1
            if running > longest:
                longest = running
        else:
            running = 0

    current = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx].get("contributionCount", 0) == 0:
        idx -= 1
    while idx >= 0 and days[idx].get("contributionCount", 0) > 0:
        current += 1
        idx -= 1
    return longest, current


def month_short(date_str: str) -> str:
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").strftime("%b").upper()
    except ValueError:
        return ""


def fmt_int(n: int) -> str:
    return f"{n:,}"


def tower_colors(count: int) -> tuple[str, str, str, str]:
    """Return (top, left_lit, right_shadow, stroke) for 3D monolith."""
    if count == 0:
        return "#0c0c10", "#09090c", "#060608", "#1a1a21"
    if count <= 2:
        return "#32323c", "#1e1e25", "#121217", "#3f3f4a"
    if count <= 5:
        return "#a1a1aa", "#52525b", "#27272e", "#d4d4d8"
    if count <= 9:
        return "#ff571a", "#b83000", "#611700", "#ff8a52"
    return "#fff0e6", "#ff4500", "#8c2200", "#ff9b6a"


def iso_prism(bx: float, by: float, h: float, ux: float, uy: float, vx: float, vy: float, count: int, wi: int = 0) -> str:
    """Build a single 3D isometric extruded prism centered at ground (bx, by).

    Active glowing monoliths (count >= 6) breathe subtly in a staggered wave across weeks.
    """
    su, sv = 0.42, 0.42
    top_col, left_col, right_col, stroke_col = tower_colors(count)

    # Ground corners: p0 back-left, p1 back-right, p2 front-right, p3 front-left
    b0 = (bx - ux * su - vx * sv, by - uy * su - vy * sv)
    b1 = (bx + ux * su - vx * sv, by + uy * su - vy * sv)
    b2 = (bx + ux * su + vx * sv, by + uy * su + vy * sv)
    b3 = (bx - ux * su + vx * sv, by - uy * su + vy * sv)

    if h <= 0.5:
        pts = f"{b0[0]:.1f},{b0[1]:.1f} {b1[0]:.1f},{b1[1]:.1f} {b2[0]:.1f},{b2[1]:.1f} {b3[0]:.1f},{b3[1]:.1f}"
        return f'<polygon points="{pts}" fill="{top_col}" stroke="{stroke_col}" stroke-width="0.45"/>'

    def _faces(height: float) -> tuple[str, str, str]:
        t0 = (b0[0], b0[1] - height)
        t1 = (b1[0], b1[1] - height)
        t2 = (b2[0], b2[1] - height)
        t3 = (b3[0], b3[1] - height)
        fl = f"{t3[0]:.1f},{t3[1]:.1f} {t2[0]:.1f},{t2[1]:.1f} {b2[0]:.1f},{b2[1]:.1f} {b3[0]:.1f},{b3[1]:.1f}"
        fr = f"{t2[0]:.1f},{t2[1]:.1f} {t1[0]:.1f},{t1[1]:.1f} {b1[0]:.1f},{b1[1]:.1f} {b2[0]:.1f},{b2[1]:.1f}"
        ft = f"{t0[0]:.1f},{t0[1]:.1f} {t1[0]:.1f},{t1[1]:.1f} {t2[0]:.1f},{t2[1]:.1f} {t3[0]:.1f},{t3[1]:.1f}"
        return fl, fr, ft

    fl0, fr0, ft0 = _faces(h)
    if count >= 6:
        # Staggered vertical breathing pulse (frame 0 stays at full natural height)
        fl1, fr1, ft1 = _faces(h * 1.18)
        phase = (wi * 0.14) % 4.6
        dur = "4.6s"
        bstr = f"-{phase:.2f}s"
        return (
            f'<polygon points="{fl0}" fill="{left_col}">'
            f'<animate attributeName="points" dur="{dur}" begin="{bstr}" repeatCount="indefinite" values="{fl0};{fl1};{fl0}"/>'
            f'</polygon>'
            f'<polygon points="{fr0}" fill="{right_col}">'
            f'<animate attributeName="points" dur="{dur}" begin="{bstr}" repeatCount="indefinite" values="{fr0};{fr1};{fr0}"/>'
            f'</polygon>'
            f'<polygon points="{ft0}" fill="{top_col}" stroke="{stroke_col}" stroke-width="0.45" stroke-linejoin="round">'
            f'<animate attributeName="points" dur="{dur}" begin="{bstr}" repeatCount="indefinite" values="{ft0};{ft1};{ft0}"/>'
            f'</polygon>'
        )

    return (
        f'<polygon points="{fl0}" fill="{left_col}"/>'
        f'<polygon points="{fr0}" fill="{right_col}"/>'
        f'<polygon points="{ft0}" fill="{top_col}" stroke="{stroke_col}" stroke-width="0.45" stroke-linejoin="round"/>'
    )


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
    total_contribs = int(cal["totalContributions"])
    repos = user["repositories"]["nodes"]
    stars = sum(int(r["stargazerCount"]) for r in repos)
    forks = sum(int(r["forkCount"]) for r in repos)
    weeks = cal["weeks"][-52:]

    all_days = [d for w in weeks for d in w.get("contributionDays", [])]
    longest_streak, current_streak = compute_streaks(all_days)
    active_days = sum(1 for d in all_days if d.get("contributionCount", 0) > 0)
    total_days = max(len(all_days), 1)
    max_day = max((int(d.get("contributionCount", 0)) for d in all_days), default=0)
    max_day_safe = max(max_day, 1)

    week_totals = [sum(int(d["contributionCount"]) for d in w["contributionDays"]) for w in weeks]
    max_w = max(week_totals) if week_totals and max(week_totals) > 0 else 1

    # Panoramic 3D isometric basis:
    # Painter's order proven mathematically: wi ascending (0..51), di ascending (0..6)
    ux, uy = 12.1, -1.60
    vx, vy = -20.5, 9.8
    ox, oy = 186.0, 288.0

    # Faint ground foundation frame beneath the city
    g_w = max(len(weeks) - 1, 0)
    c00 = (ox - ux * 0.65 - vx * 0.65, oy - uy * 0.65 - vy * 0.65)
    c10 = (ox + (g_w + 0.65) * ux - vx * 0.65, oy + (g_w + 0.65) * uy - vy * 0.65)
    c11 = (ox + (g_w + 0.65) * ux + 6.65 * vx, oy + (g_w + 0.65) * uy + 6.65 * vy)
    c01 = (ox - ux * 0.65 + 6.65 * vx, oy - uy * 0.65 + 6.65 * vy)
    plinth = (
        f'<polygon points="{c00[0]:.1f},{c00[1]:.1f} {c10[0]:.1f},{c10[1]:.1f} '
        f'{c11[0]:.1f},{c11[1]:.1f} {c01[0]:.1f},{c01[1]:.1f}" '
        f'fill="#060608" stroke="#1f1f26" stroke-width="0.9"/>'
    )
    # Subtle extruded slab lip under the whole city base
    slab_d = 9.0
    plinth_left = (
        f'<polygon points="{c01[0]:.1f},{c01[1]:.1f} {c11[0]:.1f},{c11[1]:.1f} '
        f'{c11[0]:.1f},{c11[1] + slab_d:.1f} {c01[0]:.1f},{c01[1] + slab_d:.1f}" '
        f'fill="#09090d" stroke="#18181f" stroke-width="0.7"/>'
    )
    plinth_right = (
        f'<polygon points="{c11[0]:.1f},{c11[1]:.1f} {c10[0]:.1f},{c10[1]:.1f} '
        f'{c10[0]:.1f},{c10[1] + slab_d:.1f} {c11[0]:.1f},{c11[1] + slab_d:.1f}" '
        f'fill="#050507" stroke="#14141a" stroke-width="0.7"/>'
    )

    prisms = []
    peak_coords = []
    month_ticks = []
    last_month = ""
    last_mx = -999.0

    for wi, w in enumerate(weeks):
        days = w.get("contributionDays", [])
        if days:
            m = month_short(days[0].get("date", ""))
            # Place month label cleanly along front edge with generous left margin
            mx = ox + wi * ux + 6.95 * vx
            my = oy + wi * uy + 6.95 * vy + 18.0
            if m and m != last_month and (mx - last_mx) >= 56 and mx >= 40:
                month_ticks.append(
                    f'<text x="{mx:.1f}" y="{my:.1f}" font-family="ui-monospace, \'SFMono-Regular\', \'JetBrains Mono\', \'Fira Code\', Menlo, monospace" font-size="8" font-weight="600" letter-spacing="0.8" fill="#52525b">{m}</text>'
                )
                last_mx = mx
            last_month = m

        for di, d in enumerate(days):
            cnt = int(d.get("contributionCount", 0))
            bx = ox + wi * ux + di * vx
            by = oy + wi * uy + di * vy
            if cnt <= 0:
                h = 0.0
            else:
                # Non-linear architectural scaling so both moderate & peak weeks look dramatic
                h = 6.0 + (cnt / max_day_safe) ** 0.72 * 82.0
            prisms.append(iso_prism(bx, by, h, ux, uy, vx, vy, cnt, wi))
            if cnt == max_day and max_day > 0:
                peak_coords.append((bx, by - h, cnt))

    # Glowing dual-ring sonar beacon needle above highest day spire(s)
    beacons = []
    for px, py, pcnt in peak_coords[:2]:
        beacons.append(
            f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{px:.1f}" y2="{py - 28:.1f}" stroke="#ff4500" stroke-width="0.9" stroke-opacity="0.8"/>'
            f'<circle cx="{px:.1f}" cy="{py - 28:.1f}" r="5.5" fill="none" stroke="#ff4500" stroke-width="1" stroke-opacity="0.55">'
            f'<animate attributeName="r" values="2.5;14" dur="2.4s" repeatCount="indefinite"/>'
            f'<animate attributeName="stroke-opacity" values="0.7;0" dur="2.4s" repeatCount="indefinite"/>'
            f'</circle>'
            f'<circle cx="{px:.1f}" cy="{py - 28:.1f}" r="5.5" fill="none" stroke="#ff8a4c" stroke-width="0.8" stroke-opacity="0.45">'
            f'<animate attributeName="r" values="2.5;14" dur="2.4s" begin="-1.2s" repeatCount="indefinite"/>'
            f'<animate attributeName="stroke-opacity" values="0.6;0" dur="2.4s" begin="-1.2s" repeatCount="indefinite"/>'
            f'</circle>'
            f'<circle cx="{px:.1f}" cy="{py - 28:.1f}" r="2.3" fill="#fff0e6"/>'
        )
    if peak_coords:
        lx, ly, lcnt = peak_coords[0]
        tag_x = max(72.0, min(lx, 800.0))
        tag_y = max(124.0, ly - 35.0)
        beacons.append(
            f'<text x="{tag_x:.1f}" y="{tag_y:.1f}" text-anchor="middle" font-family="ui-monospace, \'SFMono-Regular\', \'JetBrains Mono\', \'Fira Code\', Menlo, monospace" font-size="8" font-weight="700" letter-spacing="0.9" fill="#ff8a4c">PEAK · {lcnt}</text>'
        )

    # Diagonal isometric LiDAR scan blade sweeping smoothly from week 0 to week 51
    dx_span = g_w * ux
    dy_span = g_w * uy
    sb_pts = (
        f"{c00[0]:.1f},{c00[1]:.1f} "
        f"{c00[0] + ux * 1.4:.1f},{c00[1] + uy * 1.4:.1f} "
        f"{c01[0] + ux * 1.4:.1f},{c01[1] + uy * 1.4:.1f} "
        f"{c01[0]:.1f},{c01[1]:.1f}"
    )
    lidar_sweep = (
        f'<g opacity="0">'
        f'<polygon points="{sb_pts}" fill="#ff4500" fill-opacity="0.16"/>'
        f'<line x1="{c00[0] + ux * 1.4:.1f}" y1="{c00[1] + uy * 1.4:.1f}" '
        f'x2="{c01[0] + ux * 1.4:.1f}" y2="{c01[1] + uy * 1.4:.1f}" '
        f'stroke="#fff0e6" stroke-opacity="0.7" stroke-width="1"/>'
        f'<animateTransform attributeName="transform" type="translate" '
        f'from="0 0" to="{dx_span:.1f} {dy_span:.1f}" dur="6.8s" repeatCount="indefinite"/>'
        f'<animate attributeName="opacity" values="0;0.95;0.95;0" keyTimes="0;0.08;0.92;1" dur="6.8s" repeatCount="indefinite"/>'
        f'</g>'
    )

    # Mini 3D elevation legend at bottom-right of skyline stage
    leg_parts = [
        '<text x="726" y="366" font-family="ui-monospace, \'SFMono-Regular\', \'JetBrains Mono\', \'Fira Code\', Menlo, monospace" font-size="7.5" letter-spacing="0.8" fill="#52525b">0</text>',
        iso_prism(744, 363, 0, 10, -1.5, -10, 4.5, 0),
        iso_prism(764, 363, 8, 10, -1.5, -10, 4.5, 2),
        iso_prism(784, 363, 16, 10, -1.5, -10, 4.5, 4),
        iso_prism(804, 363, 25, 10, -1.5, -10, 4.5, 8),
        iso_prism(824, 363, 35, 10, -1.5, -10, 4.5, 12),
        '<text x="841" y="366" font-family="ui-monospace, \'SFMono-Regular\', \'JetBrains Mono\', \'Fira Code\', Menlo, monospace" font-size="7.5" letter-spacing="0.8" fill="#ff8a4c">10+</text>',
    ]

    # Bottom seismic weekly momentum strip (zero overlap with labels above)
    n = len(week_totals) or 1
    sp_pts = [
        (28.0 + (i / max(n - 1, 1)) * 844.0, 429.0 - (v / max_w) * 20.0)
        for i, v in enumerate(week_totals or [0])
    ]
    sp_line = smooth_path(sp_pts)
    sp_area = f"{sp_line} L872.0,429.0 L28.0,429.0 Z"
    pk_i = max(range(len(week_totals)), key=lambda i: week_totals[i]) if week_totals else 0
    pk_w_val = week_totals[pk_i] if week_totals else 0
    pk_wx, pk_wy = sp_pts[pk_i]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="456" viewBox="0 0 900 456" fill="none">
  <defs>
    <radialGradient id="cityGlow" cx="560" cy="248" r="320" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#ff4500" stop-opacity="0.14"/>
      <stop offset="55%" stop-color="#ff4500" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="spArea" x1="0" y1="408" x2="0" y2="429" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#ff4500" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="skyClip">
      <rect x="0" y="0" width="900" height="456"/>
    </clipPath>
  </defs>

  <g clip-path="url(#skyClip)">
    <rect x="0" y="0" width="900" height="456" fill="#000000"/>
    <rect x="0" y="0" width="900" height="456" fill="url(#cityGlow)"/>

    <!-- Razor Hairlines -->
    <line x1="0" y1="0.5" x2="900" y2="0.5" stroke="#26262e" stroke-width="1"/>
    <line x1="0" y1="36" x2="900" y2="36" stroke="#18181f" stroke-width="1"/>
    <line x1="0" y1="382" x2="900" y2="382" stroke="#18181f" stroke-width="1"/>
    <line x1="0" y1="455.5" x2="900" y2="455.5" stroke="#26262e" stroke-width="1"/>

    <!-- Top Strip -->
    <text x="28" y="22.5" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="9" font-weight="700" letter-spacing="1.5" fill="#f4f4f5">CONTRIBUTION SKYLINE</text>
    <text x="192" y="22.5" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.6" letter-spacing="1.1" fill="#52525b">52W × 7D  ·  ISOMETRIC 3D</text>
    <rect x="786" y="16" width="5.5" height="5.5" fill="#ff4500">
      <animate attributeName="opacity" values="1;0.25;1" dur="2.1s" repeatCount="indefinite"/>
    </rect>
    <text x="872" y="22.5" text-anchor="end" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.6" font-weight="600" letter-spacing="1.1" fill="#71717a">AUTO-SYNCED</text>

    <!-- Monumental Unboxed KPI Row -->
    <g font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Inter', 'Helvetica Neue', 'Segoe UI', sans-serif" font-size="36" font-weight="900" letter-spacing="-1.6">
      <text x="28" y="84" fill="#ffffff">{fmt_int(total_contribs)}</text>
      <text x="180" y="84" fill="#ff4500">{fmt_int(stars)}</text>
      <text x="308" y="84" fill="#f4f4f5">{longest_streak}<tspan font-size="20" fill="#71717a">d</tspan></text>
      <text x="444" y="84" fill="#f4f4f5">{fmt_int(max_day)}</text>
    </g>
    <g font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.5" font-weight="700" letter-spacing="1.2" fill="#63636c">
      <text x="28" y="100">COMMITS / 12M</text>
      <text x="180" y="100">STARS · {forks} FORKS</text>
      <text x="308" y="100">STREAK (NOW {current_streak}D)</text>
      <text x="444" y="100">MAX SINGLE DAY</text>
    </g>
    <text x="872" y="76" text-anchor="end" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.5" letter-spacing="1.1" fill="#52525b">ACTIVE DAYS</text>
    <text x="872" y="96" text-anchor="end" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="14" font-weight="700" fill="#d4d4d8">{active_days}<tspan fill="#52525b"> / {total_days}</tspan></text>

    <!-- 3D Isometric City Skyline -->
    {plinth_left}
    {plinth_right}
    {plinth}
    {lidar_sweep}
    {"".join(prisms)}
    {"".join(beacons)}
    {"".join(month_ticks)}
    {"".join(leg_parts)}

    <!-- Bottom Weekly Seismic Pulse (with traveling trace + contour-riding spark) -->
    <text x="28" y="397" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.2" font-weight="700" letter-spacing="1.2" fill="#52525b">WEEKLY VELOCITY</text>
    <text x="872" y="397" text-anchor="end" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.2" font-weight="700" letter-spacing="1.1" fill="#ff8a4c">PEAK · {pk_w_val} / WK</text>
    <path d="{sp_area}" fill="url(#spArea)"/>
    <path d="{sp_line}" stroke="#ff4500" stroke-opacity="0.55" stroke-width="1.4" fill="none"/>
    <path d="{sp_line}" stroke="#fff0e6" stroke-width="1.8" stroke-linecap="round" stroke-dasharray="56 960" fill="none">
      <animate attributeName="stroke-dashoffset" from="1016" to="0" dur="5.2s" repeatCount="indefinite"/>
    </path>
    <circle r="3.4" fill="#fff0e6" stroke="#ff4500" stroke-width="1.3">
      <animateMotion dur="5.2s" repeatCount="indefinite" path="{sp_line}"/>
    </circle>
    <circle cx="{pk_wx:.1f}" cy="{pk_wy:.1f}" r="2.8" fill="#fff0e6" stroke="#ff4500" stroke-width="1.3"/>
    <text x="28" y="444" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.2" letter-spacing="1.0" fill="#3f3f46">COMMIT ACTIVITY  ·  PAST 52 WEEKS</text>
    <text x="872" y="444" text-anchor="end" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.2" letter-spacing="1.0" fill="#3f3f46">GITHUB GRAPHQL → OUTPUT</text>
  </g>
</svg>
"""
    ET.fromstring(svg)
    return svg


def build_ledger_row(
    idx: str,
    name: str,
    desc: str,
    stack: str,
    stat: str,
    glyph_svg: str,
    highlight: bool = False,
    show_section_header: bool = False,
) -> str:
    header_h = 34 if show_section_header else 0
    row_h = 88 if highlight else 68
    h = header_h + row_h
    yc = header_h + row_h / 2
    title_size = 30 if highlight else 21
    accent_bg = '<rect x="0" y="{header_h}" width="900" height="{row_h}" fill="#08080a"/>'.format(header_h=header_h, row_h=row_h) if highlight else ""
    left_bar = f'<rect x="0" y="{header_h + 10}" width="3" height="{row_h - 20}" fill="#ff4500"/>' if highlight else ""
    stat_col = "#ff4500" if highlight else "#f4f4f5"

    header_svg = ""
    if show_section_header:
        header_svg = (
            '<line x1="0" y1="0.5" x2="900" y2="0.5" stroke="#26262e" stroke-width="1"/>'
            '<text x="28" y="21.5" font-family="ui-monospace, \'SFMono-Regular\', \'JetBrains Mono\', \'Fira Code\', Menlo, monospace" font-size="9" font-weight="700" letter-spacing="1.5" fill="#f4f4f5">SELECTED WORK</text>'
            '<text x="872" y="21.5" text-anchor="end" font-family="ui-monospace, \'SFMono-Regular\', \'JetBrains Mono\', \'Fira Code\', Menlo, monospace" font-size="8.6" letter-spacing="1.2" fill="#52525b">06 SHIPPED  ·  LIVE STATS</text>'
            f'<line x1="0" y1="{header_h}" x2="900" y2="{header_h}" stroke="#18181f" stroke-width="1"/>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{h}" viewBox="0 0 900 {h}" fill="none">
  <rect x="0" y="0" width="900" height="{h}" fill="#000000"/>
  {header_svg}
  {accent_bg}
  {left_bar}

  <!-- Index -->
  <text x="28" y="{yc + 3.5:.1f}" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="10.2" font-weight="700" fill="#ff4500">{html.escape(idx)}</text>

  <!-- Project Name & Descriptor -->
  <text x="64" y="{yc - (4 if highlight else 3):.1f}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Inter', 'Helvetica Neue', 'Segoe UI', sans-serif" font-size="{title_size}" font-weight="900" letter-spacing="-0.8" fill="#ffffff">{html.escape(name)}</text>
  <text x="64" y="{yc + (17 if highlight else 14):.1f}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Inter', 'Helvetica Neue', 'Segoe UI', sans-serif" font-size="12" fill="#8b8b96">{html.escape(desc)}</text>

  <!-- Stack Meta -->
  <text x="518" y="{yc + 3.5:.1f}" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="9.4" font-weight="600" letter-spacing="0.8" fill="#63636c">{html.escape(stack)}</text>

  <!-- Bespoke Micro Schematic -->
  <g transform="translate(692, {yc - 20:.1f})">
    {glyph_svg}
  </g>

  <!-- Right Live Stat + Arrow -->
  <text x="844" y="{yc + 4.5:.1f}" text-anchor="end" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="12.5" font-weight="700" fill="{stat_col}">{html.escape(stat)}</text>
  <text x="872" y="{yc + 4.5:.1f}" text-anchor="end" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="14" font-weight="700" fill="#52525b">↗</text>

  <!-- Razor Bottom Rule -->
  <line x1="0" y1="{h - 0.5:.1f}" x2="900" y2="{h - 0.5:.1f}" stroke="#202028" stroke-width="1"/>
</svg>
"""
    ET.fromstring(svg)
    return svg


def build_all(user: dict, riverpod_ver: str, dropx_ver: str) -> dict[str, str]:
    repos = user["repositories"]["nodes"]
    stars_by_repo = {r["name"]: int(r["stargazerCount"]) for r in repos}
    forks_by_repo = {r["name"]: int(r["forkCount"]) for r in repos}

    g_freedium = """
      <rect x="10" y="3" width="38" height="34" stroke="#3f3f4a" stroke-width="1"/>
      <line x1="16" y1="12" x2="36" y2="12" stroke="#f4f4f5" stroke-width="1.8">
        <animate attributeName="x2" values="36;40;36" dur="3.4s" repeatCount="indefinite"/>
      </line>
      <line x1="16" y1="19" x2="42" y2="19" stroke="#52525b" stroke-width="1.2">
        <animate attributeName="stroke" values="#52525b;#a1a1aa;#52525b" dur="3.4s" repeatCount="indefinite"/>
      </line>
      <line x1="16" y1="25" x2="34" y2="25" stroke="#52525b" stroke-width="1.2">
        <animate attributeName="x2" values="34;40;34" dur="3.4s" begin="-1.1s" repeatCount="indefinite"/>
      </line>
      <circle cx="43" cy="9" r="2.2" fill="#ff4500">
        <animate attributeName="opacity" values="1;0.2;1" dur="2.1s" repeatCount="indefinite"/>
      </circle>
    """
    g_jsonic = """
      <text x="6" y="25" font-family="ui-monospace, monospace" font-size="18" font-weight="700" fill="#ff4500">{</text>
      <line x1="19" y1="14" x2="37" y2="14" stroke="#e4e4e7" stroke-width="1.5"/>
      <line x1="23" y1="20" x2="41" y2="20" stroke="#71717a" stroke-width="1.3">
        <animate attributeName="x2" values="41;33;41" dur="2.8s" repeatCount="indefinite"/>
      </line>
      <line x1="19" y1="26" x2="33" y2="26" stroke="#ff4500" stroke-width="1.3"/>
      <rect x="35" y="22.5" width="3.5" height="6.5" fill="#ff4500">
        <animate attributeName="opacity" values="1;0;1" dur="1.1s" repeatCount="indefinite"/>
      </rect>
      <text x="45" y="25" font-family="ui-monospace, monospace" font-size="18" font-weight="700" fill="#ff4500">}</text>
    """
    g_dexray = """
      <circle cx="29" cy="20" r="15" stroke="#2f2f38" stroke-width="1"/>
      <circle cx="29" cy="20" r="8" stroke="#ff4500" stroke-opacity="0.55" stroke-width="0.9"/>
      <g transform="translate(29,20)">
        <g>
          <path d="M0 0 L0 -15 A15 15 0 0 1 11 -10 Z" fill="#ff4500" fill-opacity="0.26"/>
          <line x1="0" y1="0" x2="0" y2="-15" stroke="#ff4500" stroke-width="1.3"/>
          <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="4.2s" repeatCount="indefinite"/>
        </g>
      </g>
      <circle cx="36" cy="12" r="1.6" fill="#fff0e6">
        <animate attributeName="opacity" values="0;1;0;0" keyTimes="0;0.12;0.45;1" dur="4.2s" repeatCount="indefinite"/>
      </circle>
      <circle cx="29" cy="20" r="2" fill="#ffffff"/>
    """
    g_riverpod = """
      <line x1="6" y1="20" x2="52" y2="20" stroke="#3f3f4a" stroke-width="1.3"/>
      <line x1="6" y1="20" x2="34" y2="20" stroke="#ff4500" stroke-width="1.6">
        <animate attributeName="x2" values="34;48;22;34" dur="4.4s" repeatCount="indefinite"/>
      </line>
      <circle cx="10" cy="20" r="3" fill="#000000" stroke="#a1a1aa" stroke-width="1.2"/>
      <circle cx="22" cy="20" r="3" fill="#000000" stroke="#a1a1aa" stroke-width="1.2"/>
      <circle cx="34" cy="20" r="3" fill="#000000" stroke="#a1a1aa" stroke-width="1.2"/>
      <circle cx="48" cy="20" r="2.6" fill="#000000" stroke="#52525b" stroke-width="1"/>
      <circle cx="34" cy="20" r="4.2" fill="#ff4500" stroke="#fff0e6" stroke-width="0.9">
        <animate attributeName="cx" values="34;48;22;34" dur="4.4s" repeatCount="indefinite"/>
      </circle>
    """
    g_dropx = """
      <rect x="8" y="6" width="42" height="9" stroke="#f4f4f5" stroke-width="1"/>
      <path d="M41 9 L44 12 L47 9" stroke="#ff4500" stroke-width="1.2" fill="none">
        <animate attributeName="stroke-opacity" values="1;0.35;1" dur="2.2s" repeatCount="indefinite"/>
      </path>
      <rect x="8" y="18" width="42" height="17" stroke="#26262e" stroke-width="0.9"/>
      <rect x="9" y="19" width="40" height="7" fill="#200b04">
        <animate attributeName="y" values="19;27;19" dur="3.0s" calcMode="discrete" keyTimes="0;0.5;1" repeatCount="indefinite"/>
      </rect>
      <line x1="13" y1="22.5" x2="32" y2="22.5" stroke="#ff8a4c" stroke-width="1.3"/>
      <line x1="13" y1="30.5" x2="27" y2="30.5" stroke="#71717a" stroke-width="1.3"/>
    """
    g_dart_ai = """
      <g transform="translate(29,20)">
        <circle cx="0" cy="0" r="14" stroke="#26262e" stroke-width="0.9" stroke-dasharray="3 5">
          <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="9s" repeatCount="indefinite"/>
        </circle>
        <path d="M0 -13 Q0 0 13 0 Q0 0 0 13 Q0 0 -13 0 Q0 0 0 -13 Z" fill="none" stroke="#f4f4f5" stroke-width="1.2">
          <animateTransform attributeName="transform" type="rotate" from="0" to="90" dur="6s" repeatCount="indefinite"/>
        </path>
        <circle cx="0" cy="0" r="2.8" fill="#ff4500">
          <animate attributeName="r" values="2;3.8;2" dur="2s" repeatCount="indefinite"/>
        </circle>
      </g>
    """

    fr_stars = stars_by_repo.get("Freedium", 0)
    fr_forks = forks_by_repo.get("Freedium", 0)

    return {
        "contributions.svg": build_contributions_svg(user),
        "card-freedium.svg": build_ledger_row(
            "01",
            "Freedium",
            "Offline-first Medium reader · mirror fallback · zero tracking",
            "FLUTTER · DRIFT · F-DROID",
            f"★ {fr_stars}  ⑂ {fr_forks}",
            g_freedium,
            highlight=True,
            show_section_header=True,
        ),
        "card-jsonic.svg": build_ledger_row(
            "02",
            "jsonic",
            "Cross-platform JSON viewer · native Rust parser & diff",
            "FLUTTER · RUST FFI",
            f"★ {stars_by_repo.get('jsonic', 0)}",
            g_jsonic,
        ),
        "card-dexray.svg": build_ledger_row(
            "03",
            "DexRay",
            "APK static security scanner · 50+ OWASP MASVS checks",
            "PYTHON · ANDROID · OWASP",
            f"★ {stars_by_repo.get('DexRay', 0)}",
            g_dexray,
        ),
        "card-riverpod.svg": build_ledger_row(
            "04",
            "riverpod_timeline",
            "State-inspection & time-travel debugging for Riverpod",
            "DART · PUB.DEV",
            f"v{riverpod_ver}",
            g_riverpod,
        ),
        "card-dropx.svg": build_ledger_row(
            "05",
            "DropX",
            "Customizable Flutter dropdown with keyboard navigation",
            "FLUTTER · PUB.DEV",
            f"v{dropx_ver}",
            g_dropx,
        ),
        "card-dart-ai.svg": build_ledger_row(
            "06",
            "dart-ai",
            "Agentic CLI · multi-step reasoning loop & token tracking",
            "DART · GENKIT · GEMINI",
            f"★ {stars_by_repo.get('dart-ai', 0)}",
            g_dart_ai,
        ),
    }


def main() -> None:
    username = os.environ["GITHUB_REPOSITORY_OWNER"]
    token = os.environ["GITHUB_TOKEN"]
    os.makedirs("dist", exist_ok=True)

    user = fetch_github(username, token)
    riverpod_ver = fetch_pub_version("riverpod_timeline", "1.1.2")
    dropx_ver = fetch_pub_version("dropx", "0.0.2")

    outputs = build_all(user, riverpod_ver, dropx_ver)
    for filename, content in outputs.items():
        with open(os.path.join("dist", filename), "w", encoding="utf-8") as fh:
            fh.write(content)


if __name__ == "__main__":
    main()
