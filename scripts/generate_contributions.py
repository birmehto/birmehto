#!/usr/bin/env python3
"""Generate VOID // SIGNAL dynamic SVGs: precision contribution waveform + brutalist project ledger."""

from datetime import datetime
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


def smooth_path(points: list[tuple[float, float]], y_min: float = 0.0, y_max: float = 9999.0) -> str:
    """Build smooth cubic path clamped vertically so curves never dip below the baseline."""
    if not points:
        return ""
    d = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    for i in range(1, len(points)):
        x0, y0 = points[i - 1]
        x1, y1 = points[i]
        cx = (x0 + x1) / 2
        cy0 = max(y_min, min(y_max, y0))
        cy1 = max(y_min, min(y_max, y1))
        d += f" C{cx:.1f},{cy0:.1f} {cx:.1f},{cy1:.1f} {x1:.1f},{cy1:.1f}"
    return d


def build_contributions_svg(user: dict) -> str:
    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contribs = int(cal["totalContributions"])
    repos = user["repositories"]["nodes"]
    stars = sum(int(r["stargazerCount"]) for r in repos)
    weeks = cal["weeks"][-52:]

    all_days = [d for w in weeks for d in w.get("contributionDays", [])]
    longest_streak, _ = compute_streaks(all_days)
    week_totals = [sum(int(d["contributionCount"]) for d in w["contributionDays"]) for w in weeks]
    if not week_totals:
        week_totals = [0]
    max_w = max(week_totals) if max(week_totals) > 0 else 1

    # Generous panoramic waveform stage
    x0, x1 = 32.0, 868.0
    plot_w = x1 - x0
    y_top, y_bot = 132.0, 244.0
    plot_h = y_bot - y_top
    n = len(week_totals)

    pts = [
        (x0 + (i / max(n - 1, 1)) * plot_w, y_bot - (val / max_w) * plot_h)
        for i, val in enumerate(week_totals)
    ]
    line_d = smooth_path(pts, y_top, y_bot)
    area_d = f"{line_d} L{pts[-1][0]:.1f},{y_bot:.1f} L{pts[0][0]:.1f},{y_bot:.1f} Z"

    # Peak marker + clamped callout
    pk_i = max(range(n), key=lambda i: week_totals[i])
    pk_x, pk_y = pts[pk_i]
    pk_val = week_totals[pk_i]
    label_x = max(x0 + 48.0, min(pk_x, x1 - 48.0))
    label_y = max(108.0, pk_y - 16.0)

    # Sparse quarterly-ish month labels along baseline (zero crowding)
    month_labels = []
    last_month = ""
    last_lx = -999.0
    for wi, w in enumerate(weeks):
        days = w.get("contributionDays", [])
        if not days:
            continue
        m = month_short(days[0].get("date", ""))
        lx = x0 + (wi / max(n - 1, 1)) * plot_w
        if m and m != last_month and (lx - last_lx) >= 120 and lx <= x1 - 24:
            month_labels.append(
                f'<text x="{lx:.1f}" y="{y_bot + 20:.1f}" font-family="ui-monospace, \'SFMono-Regular\', \'JetBrains Mono\', \'Fira Code\', Menlo, monospace" font-size="8.2" font-weight="600" letter-spacing="1.0" fill="#52525b">{m}</text>'
            )
            last_lx = lx
        last_month = m

    # Quiet subtle tick dots along the baseline every 4 weeks
    ticks = [
        f'<line x1="{x0 + (i / max(n - 1, 1)) * plot_w:.1f}" y1="{y_bot:.1f}" x2="{x0 + (i / max(n - 1, 1)) * plot_w:.1f}" y2="{y_bot + 4:.1f}" stroke="#26262e" stroke-width="1"/>'
        for i in range(0, n, 4)
    ]

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="288" viewBox="0 0 900 288" fill="none">
  <defs>
    <linearGradient id="waveStroke" x1="32" y1="0" x2="868" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#8c2600"/>
      <stop offset="45%" stop-color="#ff4500"/>
      <stop offset="100%" stop-color="#ff8a4c"/>
    </linearGradient>
    <linearGradient id="waveArea" x1="0" y1="{y_top:.0f}" x2="0" y2="{y_bot:.0f}" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#ff4500" stop-opacity="0.34"/>
      <stop offset="55%" stop-color="#ff4500" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="pkAmbient" cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="140" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#ff4500" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="waveClip">
      <rect x="0" y="0" width="900" height="288"/>
    </clipPath>
    <filter id="waveGlow" x="-10%" y="-40%" width="120%" height="180%">
      <feGaussianBlur stdDeviation="2.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <g clip-path="url(#waveClip)">
    <rect x="0" y="0" width="900" height="288" fill="#000000"/>
    <rect x="0" y="0" width="900" height="288" fill="url(#pkAmbient)"/>

    <line x1="0" y1="0.5" x2="900" y2="0.5" stroke="#26262e" stroke-width="1"/>
    <line x1="0" y1="287.5" x2="900" y2="287.5" stroke="#26262e" stroke-width="1"/>

    <!-- Minimal Top KPIs -->
    <g font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Inter', 'Helvetica Neue', 'Segoe UI', sans-serif" font-size="38" font-weight="900" letter-spacing="-1.6">
      <text x="32" y="64" fill="#ffffff">{fmt_int(total_contribs)}</text>
      <text x="176" y="64" fill="#ff4500">{fmt_int(stars)}</text>
      <text x="298" y="64" fill="#f4f4f5">{longest_streak}<tspan font-size="22" fill="#71717a">d</tspan></text>
    </g>
    <g font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.4" font-weight="700" letter-spacing="1.2" fill="#63636c">
      <text x="32" y="81">CONTRIBUTIONS</text>
      <text x="176" y="81">STARS</text>
      <text x="298" y="81">BEST STREAK</text>
    </g>

    <rect x="752" y="47" width="5" height="5" fill="#ff4500">
      <animate attributeName="opacity" values="1;0.25;1" dur="2.2s" repeatCount="indefinite"/>
    </rect>
    <text x="868" y="53" text-anchor="end" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.6" font-weight="600" letter-spacing="1.3" fill="#63636c">LAST 12 MONTHS</text>

    <!-- Single Quiet Peak Guideline -->
    <line x1="{x0:.0f}" y1="{y_top:.1f}" x2="{x1:.0f}" y2="{y_top:.1f}" stroke="#18181f" stroke-width="1" stroke-dasharray="2 6"/>
    <line x1="{pk_x:.1f}" y1="{pk_y:.1f}" x2="{pk_x:.1f}" y2="{y_bot:.1f}" stroke="#ff4500" stroke-opacity="0.28" stroke-width="1" stroke-dasharray="2 4"/>

    <!-- Baseline + Minimal Ticks + Month Labels -->
    <line x1="{x0:.0f}" y1="{y_bot:.1f}" x2="{x1:.0f}" y2="{y_bot:.1f}" stroke="#26262e" stroke-width="1"/>
    {"".join(ticks)}
    {"".join(month_labels)}

    <!-- Precision Waveform Area + Luminous Stroke -->
    <path d="{area_d}" fill="url(#waveArea)"/>
    <path d="{line_d}" stroke="url(#waveStroke)" stroke-width="2.2" stroke-linecap="round" fill="none" filter="url(#waveGlow)"/>

    <!-- Smooth Traveling Highlight Pulse -->
    <path d="{line_d}" stroke="#ffebe0" stroke-width="2.2" stroke-linecap="round" stroke-dasharray="64 1200" fill="none">
      <animate attributeName="stroke-dashoffset" from="1264" to="0" dur="5.8s" repeatCount="indefinite"/>
    </path>
    <circle r="3.4" fill="#ffebe0" stroke="#ff4500" stroke-width="1.3">
      <animateMotion dur="5.8s" repeatCount="indefinite" path="{line_d}"/>
    </circle>

    <!-- Peak Dot + Expanding Sonar Ring + Quiet Label -->
    <circle cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="4" fill="none" stroke="#ff4500" stroke-width="1">
      <animate attributeName="r" values="3;13" dur="2.6s" repeatCount="indefinite"/>
      <animate attributeName="stroke-opacity" values="0.7;0" dur="2.6s" repeatCount="indefinite"/>
    </circle>
    <circle cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="3.6" fill="#ffebe0" stroke="#ff4500" stroke-width="1.5"/>
    <text x="{label_x:.1f}" y="{label_y:.1f}" text-anchor="middle" font-family="ui-monospace, 'SFMono-Regular', 'JetBrains Mono', 'Fira Code', Menlo, monospace" font-size="8.2" font-weight="700" letter-spacing="1.0" fill="#ff8a4c">PEAK · {pk_val}/WK</text>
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
