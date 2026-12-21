#!/usr/bin/env python3
"""Draws README.md and the animated SVG cards it shows from live GitHub data.

The look: black terminal, red pixel squares, monospace type, and cards that
build themselves when the page loads.

Usage: python3 scripts/build.py        (needs the `gh` CLI, logged in, and Pillow)
"""
import base64
import datetime as dt
import hashlib
import io
import json
import math
import pathlib
import random
import subprocess
import urllib.request
from xml.sax.saxutils import escape as esc

LOGIN = "UzairKhalid-crypto"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
ICON_PATHS = json.loads((ROOT / "scripts" / "icons.json").read_text())

W = 840
BG, TILE, LINE = "#09090a", "#111113", "#232327"
TEXT, MUTED, DIM = "#f4f4f5", "#a1a1aa", "#5b5b64"
RED, RED_HI, OFF = "#ff2b2b", "#ff6b6b", "#17171a"
RAMP = ["#2a0909", "#4a0e0e", "#771313", "#a51717", "#d41d1d", "#ff2b2b", "#ff7070"]
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

CSS = """<style>
.a{animation:fade .5s ease-out both}
.r{animation:rise .55s cubic-bezier(.2,.7,.2,1) both}
.p{animation:pop .35s cubic-bezier(.3,1.6,.5,1) both;transform-box:fill-box;transform-origin:center}
.g{animation:gather 1.1s cubic-bezier(.2,.8,.2,1) both}
.c{animation:curtain 1.8s steps(40,end) both;transform-box:fill-box;transform-origin:bottom}
.b{animation:blink 1.1s steps(1,end) infinite}
.k{animation:flick 2.4s ease-in-out infinite}
.s{animation:scan 5s linear infinite}
.t{animation:travel 3.2s linear infinite}
@keyframes fade{from{opacity:0}}
@keyframes rise{from{opacity:0;transform:translateY(8px)}}
@keyframes pop{from{opacity:0;transform:scale(.2)}}
@keyframes gather{from{opacity:0;transform:translate(var(--x),var(--y))}}
@keyframes curtain{to{transform:scaleY(0)}}
@keyframes blink{50%{opacity:0}}
@keyframes flick{0%,100%{opacity:.12}50%{opacity:1}}
@keyframes scan{0%{transform:translateY(0);opacity:0}5%{opacity:.55}60%{opacity:.55}65%,100%{transform:translateY(var(--h));opacity:0}}
@keyframes travel{from{transform:translateX(0)}to{transform:translateX(var(--w))}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
</style>"""

QUERY = """query($login:String!){user(login:$login){
  followers{totalCount} pullRequests{totalCount}
  repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){totalCount
    nodes{name stargazerCount languages(first:10){edges{size node{name}}}}}
  contributionsCollection{contributionCalendar{totalContributions
    weeks{contributionDays{date contributionCount}}}}}}"""


def fetch():
    out = subprocess.run(
        ["gh", "api", "graphql", "-f", "query=" + QUERY, "-f", "login=" + LOGIN],
        check=True, capture_output=True, text=True).stdout
    return json.loads(out)["data"]["user"]


# ---------------------------------------------------------------- drawing helpers

def svg(w, h, body, label, frame=True):
    bg = ""
    if frame:
        bg = (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="{BG}" stroke="{LINE}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">'
            f'<title>{esc(label)}</title>{CSS}{bg}{body}</svg>\n')


def t(x, y, s, size=12, fill=TEXT, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" xml:space="preserve" {extra}>{esc(s)}</text>')


def anim(cls, delay, more=""):
    return f'class="{cls}" style="animation-delay:{delay:.2f}s;{more}"'


def sq(x, y, s, fill, extra=""):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{s}" height="{s}" fill="{fill}" {extra}/>'


def head(x, y, label, cmd="", delay=0.0):
    """A section label in the style of `■ about  git log --graph`."""
    lw = len(label) * 15 * 0.61
    return (f'<g {anim("a", delay)}>' + sq(x, y - 11, 10, RED)
            + t(x + 18, y, label, 15, TEXT, 700)
            + (t(x + 30 + lw, y, cmd, 11.5, DIM) if cmd else "") + '</g>')


def mono_w(s, size):
    return len(s) * size * 0.602


def fmt(n):
    return f"{n:,}"


def day(d):
    return f"{MONTHS[d.month - 1]} {d.day}"


# ---------------------------------------------------------------- header

GLYPHS = {
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
}


def portrait_cells(n=40):
    """The GitHub photo cut out from its sky and reduced to n x n red levels, or None."""
    try:
        from PIL import Image
        with urllib.request.urlopen(f"https://github.com/{LOGIN}.png?size=256", timeout=20) as r:
            img = Image.open(io.BytesIO(r.read())).convert("RGB").resize((n * 4, n * 4))
    except Exception:  # no network, no Pillow: the header falls back to initials
        return None
    px = img.load()
    cells = {}
    for cy in range(n):
        for cx in range(n):
            lum = []
            for y in range(cy * 4, cy * 4 + 4):
                for x in range(cx * 4, cx * 4 + 4):
                    r, g, b = px[x, y]
                    sky = b > r + 8 or (min(r, g, b) > 195 and b >= r - 12)
                    if not sky:
                        lum.append(0.299 * r + 0.587 * g + 0.114 * b)
            if len(lum) >= 9:
                cells[(cx, cy)] = sum(lum) / len(lum)
    # keep the largest connected shape: drops leftover specks of cloud
    best, seen = set(), set()
    for start in cells:
        if start in seen:
            continue
        group, todo = set(), [start]
        while todo:
            c = todo.pop()
            if c in seen or c not in cells:
                continue
            seen.add(c)
            group.add(c)
            todo += [(c[0] + dx, c[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        if len(group) > len(best):
            best = group
    cells = {k: v for k, v in cells.items() if k in best}
    if not cells:
        return None
    lo, hi = min(cells.values()), max(cells.values())
    top = len(RAMP) - 1
    return {k: round(top * (v - lo) / ((hi - lo) or 1)) for k, v in cells.items()}


def header():
    rng = random.Random(7)
    b = []
    # portrait: one path per shade, uncovered top to bottom by a stepped curtain
    px0, py0, cell, n = 32, 32, 5, 40
    cells = portrait_cells(n)
    if cells:
        paths = {}
        for (cx, cy), lv in cells.items():
            paths.setdefault(lv, []).append(f"M{px0 + cx * cell} {py0 + cy * cell}h4v4h-4z")
        for lv, d in sorted(paths.items()):
            b.append(f'<path d="{"".join(d)}" fill="{RAMP[lv]}"/>')
    else:
        for i, ch in enumerate("UK"):
            for ry, row in enumerate(GLYPHS[ch]):
                for rx, on in enumerate(row):
                    if on == "1":
                        b.append(sq(px0 + 40 + i * 72 + rx * 12, py0 + 58 + ry * 12, 10, RED))
    side = n * cell
    b.append(f'<rect x="{px0}" y="{py0}" width="{side}" height="{side}" fill="{BG}" class="c"/>')
    b.append(f'<rect x="{px0}" y="{py0}" width="{side}" height="2" fill="{RED_HI}" class="s" '
             f'style="--h:{side}px;animation-delay:2s"/>')

    # name: every pixel flies in from somewhere else and settles
    nx, ny, s = 268, 40, 13
    for i, ch in enumerate("UZAIR"):
        for ry, row in enumerate(GLYPHS[ch]):
            for rx, on in enumerate(row):
                if on != "1":
                    continue
                x, y = nx + (i * 6 + rx) * s, ny + ry * s
                dx, dy = rng.randint(-160, 160), rng.randint(-60, 90)
                b.append(sq(x, y, s - 2, RED, anim("g", 0.25 + rng.random() * 0.7,
                                                   f"--x:{dx}px;--y:{dy}px")))
    # stray pixels that keep flickering after the name is built
    for _ in range(16):
        x = nx + rng.randint(31, 40) * s
        y = ny + rng.randint(0, 6) * s
        b.append(sq(x, y, s - 2, RAMP[rng.choice([3, 4, 5])], anim("k", rng.random() * 2.4)))

    b.append(f'<g {anim("r", 1.3)}>'
             f'<text x="{nx}" y="158" font-family="{MONO}" font-size="15" font-weight="700" fill="{TEXT}">'
             f'Lead iOS Developer <tspan fill="{DIM}">@</tspan> <tspan fill="{RED}">TripShepherd</tspan></text>'
             + sq(nx + mono_w("Lead iOS Developer @ TripShepherd ", 15), 145, 9, RED, 'class="b"') + '</g>')
    b.append(f'<g {anim("r", 1.5)}>' + t(nx, 182, "UI Designer. 6+ years designing and shipping iOS apps,", 12.5, MUTED)
             + t(nx, 200, "plus the cross-platform apps and backend around them.", 12.5, MUTED) + '</g>')
    b.append(f'<g {anim("r", 1.7)}>' + sq(nx, 222, 7, RED) + t(nx + 14, 230, "Islamabad, Pakistan", 11.5, DIM) + '</g>')
    return svg(W, 264, "".join(b), "Uzair Khalid. Lead iOS Developer at TripShepherd and UI Designer, "
               "with 6+ years of designing and shipping iOS apps.")


# ---------------------------------------------------------------- about: git log --graph

LOG = [
    ("now", "leading the TripShepherd iOS app: live location, clustered maps, reels"),
    ("2026", "ship: modular Swift packages through Fastlane + Bitrise to TestFlight"),
    ("2026", "feat: QuranLink website in Next.js, TypeScript and Tailwind"),
    ("2025", "feat: PhotoPickerSwiftUI, photos + camera + crop in one modifier"),
    ("2023", "feat: SwiftData to-do app, the week after WWDC23"),
    ("2022", "feat: first SwiftUI apps: a movie browser and a ride-hailing map"),
    ("2020", "init: iOS developer, Islamabad"),
]


def about():
    b = [head(32, 46, "about", "git log --graph")]
    y0, step = 84, 30
    last = y0 + (len(LOG) - 1) * step
    b.append(f'<rect x="38" y="{y0}" width="2" height="{last - y0}" fill="{RAMP[3]}" class="c" '
             f'style="transform-origin:top;animation-direction:reverse;animation-duration:1s"/>')
    for i, (when, msg) in enumerate(LOG):
        y, d = y0 + i * step, 0.2 + i * 0.12
        sha = hashlib.sha1(msg.encode()).hexdigest()[:7]
        node = (f'<rect x="33" y="{y - 6}" width="12" height="12" fill="{BG}" stroke="{RED}" stroke-width="2"/>'
                if i == 0 else sq(34, y - 5, 10, RED))
        line = (f'<text x="60" y="{y + 4}" font-family="{MONO}" font-size="12" fill="{TEXT}">'
                f'<tspan fill="{DIM}">{sha}</tspan> ')
        if i == 0:
            line += f'<tspan fill="{RED}">(HEAD → main)</tspan> '
        line += f'{esc(msg)}</text>'
        b.append(f'<g {anim("r", d)}>{node}{line}{t(W - 32, y + 4, when, 10.5, DIM, anchor="end")}</g>')
    return svg(W, last + 34, "".join(b), "About me, as a git log: " + "; ".join(m for _, m in LOG))


# ---------------------------------------------------------------- stack

STACK = [("swift", "Swift", "#F05138"), ("xcode", "Xcode", "#1C8CFF"), ("kotlin", "Kotlin MP", "#7F52FF"),
         ("react", "React Native", "#61DAFB"), ("typescript", "TypeScript", "#3178C6"),
         ("nextdotjs", "Next.js", "#FFFFFF"), ("nodedotjs", "Node.js", "#5FA04E"), ("nestjs", "NestJS", "#E0234E"),
         ("postgresql", "Postgres", "#4D7FE8"), ("firebase", "Firebase", "#FFCA28"), ("docker", "Docker", "#2496ED"),
         ("githubactions", "Actions", "#2F8CFF"), ("fastlane", "fastlane", "#00D000"), ("figma", "Figma", "#F24E1E"),
         ("tailwindcss", "Tailwind", "#06B6D4"), ("claude", "Claude", "#D97757")]


def stack():
    b = [head(32, 46, "stack", f"ls ~/stack | wc -l   {len(STACK)}")]
    tw, th, gap = 92, 86, 5.71
    for i, (slug, label, color) in enumerate(STACK):
        x, y = 32 + (i % 8) * (tw + gap), 68 + (i // 8) * (th + 8)
        b.append(f'<g {anim("p", 0.2 + i * 0.06)}>'
                 f'<rect x="{x:.1f}" y="{y}" width="{tw}" height="{th}" fill="{TILE}" stroke="{LINE}"/>'
                 f'<g transform="translate({x + tw / 2 - 15:.1f} {y + 14}) scale(1.25)">'
                 f'<path d="{ICON_PATHS[slug]}" fill="{color}"/></g>'
                 + t(x + tw / 2, y + 70, label, 10.5, MUTED, anchor="middle") + '</g>')
    return svg(W, 68 + 2 * th + 8 + 24, "".join(b), "My stack: " + ", ".join(s[1] for s in STACK))


# ---------------------------------------------------------------- skills

SKILLS = [
    ("design", ["UI design", "Design systems", "Motion + animation", "Prototyping in SwiftUI"]),
    ("ai", ["Claude", "Claude Code", "Codex", "Claude API", "OpenAI API", "Gemini API",
            "On-device LLMs", "AI-assisted development"]),
    ("ios", ["Swift", "SwiftUI", "UIKit", "Combine", "Swift Concurrency", "SwiftData", "MapKit",
             "CoreLocation", "AVFoundation", "AVKit", "PhotosUI", "WebKit", "CallKit", "Keychain",
             "UserNotifications"]),
    ("architecture", ["MVVM", "Modular Swift packages", "URLSession + Codable", "REST APIs",
                      "WebSockets", "Deep links", "XCTest"]),
    ("ios-sdks", ["Firebase", "Stripe", "Sign in with Apple", "Google Sign-In", "Facebook SDK",
                  "AWS S3", "Google Maps", "Adjust", "Kingfisher", "Lottie", "Google Mobile Ads"]),
    ("kmp", ["Kotlin", "Compose Multiplatform", "Ktor", "Koin", "SQLDelight",
             "Coroutines", "Media3", "CameraX", "Twilio Voice"]),
    ("react-native", ["React Native", "Expo", "Expo Router", "TypeScript", "Zustand", "TanStack Query",
                      "React Hook Form", "Zod", "Reanimated", "SQLite"]),
    ("web", ["Next.js", "React", "Tailwind CSS", "Mapbox", "Recharts", "Socket.IO", "Stripe Connect",
             "Clerk", "Drizzle"]),
    ("backend", ["Node.js", "NestJS", "PostgreSQL", "Prisma", "Redis", "BullMQ", "AWS S3 + SES",
                 "Twilio", "OpenTelemetry", "Docker"]),
    ("ship", ["Jest", "Vitest", "Playwright", "GitHub Actions", "Fastlane", "Bitrise",
              "TestFlight", "Sentry"]),
]


def skills():
    b = [head(32, 46, "skills", "tree ~/skills")]
    x0, y, right, k = 196, 70, W - 32, 0
    for gi, (group, items) in enumerate(SKILLS):
        last = gi == len(SKILLS) - 1
        g = [t(32, y + 17, ("└── " if last else "├── "), 12, DIM), t(68, y + 17, group + "/", 12, RED, 700)]
        x = x0
        for item in items:
            w = mono_w(item, 11) + 20
            if x + w > right:
                x, y = x0, y + 32
            g.append(f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="25" fill="{TILE}" stroke="{LINE}"/>')
            g.append(t(x + w / 2, y + 16.5, item, 11, TEXT, anchor="middle"))
            x += w + 7
        b.append(f'<g {anim("r", 0.15 + gi * 0.08)}>{"".join(g)}</g>')
        y += 42
    return svg(W, y + 10, "".join(b), "Skills: " + "; ".join(f"{g}: {', '.join(i)}" for g, i in SKILLS))


# ---------------------------------------------------------------- stats + languages

def stats(user, total):
    repos = user["repositories"]
    stars = sum(r["stargazerCount"] for r in repos["nodes"])
    bars = [(total, "contribs"), (user["pullRequests"]["totalCount"], "PRs"),
            (repos["totalCount"], "repos"), (user["followers"]["totalCount"], "followers"), (stars, "stars")]
    b = [head(32, 46, "stats"), head(504, 46, "languages", "", 0.1)]
    base, seg, top_n = 258, 9, 18
    mx = max(math.sqrt(v) for v, _ in bars) or 1
    for i, (v, label) in enumerate(bars):
        x = 40 + i * 88
        n = max(1, round(top_n * math.sqrt(v) / mx))
        for k in range(n):
            shade = RAMP[min(6, 2 + round(4 * k / max(1, top_n - 1)))]
            b.append(f'<rect x="{x}" y="{base - (k + 1) * seg + 2}" width="56" height="{seg - 2}" fill="{shade}" '
                     f'{anim("a", 0.2 + i * 0.1 + k * 0.035)}/>')
        b.append(f'<g {anim("r", 0.3 + i * 0.1 + n * 0.035)}>'
                 + t(x + 28, base - n * seg - 8, fmt(v), 14, TEXT, 700, "middle") + '</g>')
        b.append(t(x + 28, base + 20, label, 11, MUTED, anchor="middle"))

    sizes = {}
    for r in repos["nodes"]:
        if r["name"] == LOGIN:
            continue
        for e in r["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    ranked = sorted(sizes.items(), key=lambda kv: -kv[1])
    main_langs, rest = ranked[:4], sum(v for _, v in ranked[4:])
    if rest:
        main_langs.append(("Other", rest))
    whole = sum(v for _, v in main_langs) or 1
    colors = [RED, "#ececec", RED_HI, RAMP[2], "#3a3a40"]
    counts = [round(100 * v / whole) for _, v in main_langs]
    counts[0] += 100 - sum(counts)
    fills = [colors[i] for i, c in enumerate(counts) for _ in range(c)]
    wx, wy, step = 504, 76, 17
    for k, fill in enumerate(fills):
        cx, cy = k % 10, k // 10
        b.append(sq(wx + cx * step, wy + cy * step, 15, fill, anim("p", 0.3 + k * 0.012)))
    for i, ((name, v), fill) in enumerate(zip(main_langs, colors)):
        y = wy + 12 + i * 22
        b.append(f'<g {anim("r", 0.6 + i * 0.1)}>' + sq(686, y - 9, 9, fill)
                 + t(700, y, name, 11, TEXT) + t(W - 32, y, f"{100 * v / whole:.1f}%", 10.5, DIM, anchor="end")
                 + '</g>')
    label = ", ".join(f"{fmt(v)} {n}" for v, n in bars)
    langs = ", ".join(f"{n} {100 * v / whole:.0f}%" for n, v in main_langs)
    return svg(W, 300, "".join(b), f"GitHub stats: {label}. Languages in my public repos: {langs}.")


# ---------------------------------------------------------------- streak heatmap

def streak(weeks, days, total):
    run = best = 0
    best_end = days[0][0]
    for d, c in days:
        run = run + 1 if c else 0
        if run > best:
            best, best_end = run, d
    current = 0
    for d, c in reversed(days[:-1] if not days[-1][1] else days):
        if not c:
            break
        current += 1
    last_active = max((d for d, c in days if c), default=days[-1][0])
    best_start = best_end - dt.timedelta(days=max(0, best - 1))
    vals = sorted(c for _, c in days if c)
    cuts = [vals[int(len(vals) * q)] for q in (0.25, 0.5, 0.75, 0.93)] if vals else [1, 2, 3, 4]
    shades = [RAMP[1], RAMP[2], RAMP[4], RAMP[5], RAMP[6]]
    record = max(days, key=lambda dc: dc[1])

    b = [head(32, 46, "streak", "git log --since='1 year ago' | heatmap")]
    x0, y0, step, size = 62, 84, 14, 11
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        b.append(t(32, y0 + r * step + 9, name, 9.5, DIM))
    seen = None
    for i, w in enumerate(weeks):
        m = w[0][0].month
        if m != seen and (seen is not None or w[0][0].day <= 7):
            b.append(t(x0 + i * step, y0 - 8, MONTHS[m - 1], 9.5, DIM))
        seen = m
        cells = []
        for d, c in w:
            y = y0 + d.isoweekday() % 7 * step
            fill = shades[sum(c > k for k in cuts)] if c else OFF
            cells.append(sq(x0 + i * step, y, size, fill))
            if (d, c) == record and c:
                cells.append(f'<rect x="{x0 + i * step - 1.5}" y="{y - 1.5}" width="{size + 3}" height="{size + 3}" '
                             f'fill="none" stroke="{TEXT}" stroke-width="1.2" class="b"/>')
        b.append(f'<g {anim("a", 0.15 + i * 0.022)}>{"".join(cells)}</g>')
    yb = y0 + 7 * step + 34
    tiles = [(fmt(total), "contributions", "in the last year"),
             (f"{current} days", "current streak", "still going" if current else f"last: {day(last_active)}"),
             (f"{best} days", "longest streak", f"{day(best_start)} – {day(best_end)}"),
             (fmt(record[1]), "record day", day(record[0]))]
    for i, (num, l1, l2) in enumerate(tiles):
        x = 32 + i * 196
        b.append(f'<g {anim("r", 1.3 + i * 0.1)}>'
                 f'<rect x="{x}" y="{yb}" width="186" height="64" fill="{TILE}" stroke="{LINE}"/>'
                 + sq(x + 12, yb + 14, 6, RED) + t(x + 26, yb + 21, l1, 10.5, MUTED)
                 + t(x + 12, yb + 47, num, 18, RED if i == 0 else TEXT, 700)
                 + t(x + 174, yb + 47, l2, 9.5, DIM, anchor="end") + '</g>')
    return svg(W, yb + 90, "".join(b),
               f"{fmt(total)} contributions in the last year; current streak {current} days, "
               f"longest streak {best} days, record day {record[1]} contributions")


# ---------------------------------------------------------------- private work

# Commits in the private repositories I work in, grouped by area (counted 9 Dec 2026).
WORK = [("iOS", 1385), ("Backend", 414), ("React Native", 228), ("Web", 139), ("Kotlin MP", 82)]


def work():
    total = sum(n for _, n in WORK)
    b = [head(32, 46, "work", "git shortlog -s  # private repos"),
         t(W - 32, 46, f"{fmt(total)} commits", 13, RED, 700, "end")]
    per = math.ceil(max(n for _, n in WORK) / 54)
    y = 78
    for i, (area, n) in enumerate(WORK):
        b.append(t(32, y + 11, area, 12, TEXT))
        for k in range(math.ceil(n / per)):
            b.append(sq(164 + k * 10, y, 8, RED if i == 0 else RAMP[3],
                        anim("a", 0.2 + i * 0.12 + k * 0.012)))
        b.append(t(W - 32, y + 11, fmt(n), 12, RED if i == 0 else MUTED, 700, "end"))
        y += 28
    b.append(t(164, y + 12, f"■ = {per} commits", 9.5, DIM))
    return svg(W, y + 34, "".join(b),
               f"{fmt(total)} commits of private work: " + ", ".join(f"{a} {fmt(n)}" for a, n in WORK))


# ---------------------------------------------------------------- projects

PROJECTS = [
    ("PhotoPickerSwiftUI", "Photo library, camera and cropping", "behind a single SwiftUI modifier.",
     "Swift", ["Swift Package", "PhotosUI"]),
    ("ToDo-List-App", "A to-do app built on SwiftData,", "written right after WWDC 2023.",
     "Swift", ["SwiftUI", "SwiftData"]),
    ("TabBar-with-KeyFrame-Animation", "A custom SwiftUI tab bar", "animated with keyframes.",
     "Swift", ["SwiftUI", "Animation"]),
    ("MTrack", "A movie browser with lists,", "detail pages and search.",
     "Swift", ["SwiftUI", "Combine", "REST"]),
    ("UberClone-Map-", "The map and search screens", "of a ride-hailing app.",
     "Swift", ["MapKit", "CoreLocation"]),
    ("QuranLink-Website", "The site for QuranLink: live", "one-to-one Quran classes.",
     "TypeScript", ["Next.js", "Tailwind"]),
]


def projects_head():
    return svg(W, 44, head(4, 30, "projects", "gh repo list --pinned"), "Projects", frame=False)


def project_tile(i, name, line1, line2, lang, tags):
    w, h = 414, 128
    rng = random.Random(name)
    dots = "".join(sq(w - 22 - k * 9, 18, 7, RED, anim("k", rng.random() * 2.4)) for k in range(3))
    tag_x = 42 + mono_w(lang, 11)
    tag_text = "   ".join(tags)
    body = (f'<g {anim("r", 0.1 + (i % 2) * 0.12)}>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" fill="{BG}" stroke="{LINE}"/>'
            f'<path d="M18 16h11v14H18zM18 26h11" fill="none" stroke="{DIM}" stroke-width="1.4"/>'
            + t(38, 28, name, 13.5, RED, 700)
            + f'<rect x="{46 + mono_w(name, 13.5):.0f}" y="16" width="46" height="16" rx="8" fill="none" stroke="{LINE}"/>'
            + t(69 + mono_w(name, 13.5), 28, "Public", 9.5, DIM, anchor="middle")
            + dots
            + t(18, 60, line1, 12, MUTED) + t(18, 78, line2, 12, MUTED)
            + sq(18, 100, 9, RED) + t(33, 109, lang, 11, TEXT)
            + t(tag_x + 12, 109, tag_text, 10.5, DIM) + '</g>')
    return svg(w, h, body, f"{name}: {line1} {line2}", frame=False)


# ---------------------------------------------------------------- now

def now():
    steps = [("track", "live location"), ("map", "clustering"), ("modules", "swift packages"),
             ("reels", "AVFoundation"), ("upload", "background"), ("ship", "fastlane, bitrise")]
    b = [head(32, 46, "now", "cat ~/now.md"),
         f'<text x="32" y="88" font-family="{MONO}" font-size="22" font-weight="700" fill="{TEXT}" {anim("r", 0.1)}>'
         f'Lead iOS developer <tspan fill="{DIM}">@</tspan> <tspan fill="{RED}">TripShepherd</tspan></text>',
         f'<g {anim("r", 0.25)}>'
         + t(32, 116, "I lead the TripShepherd iOS app: live location, clustered maps, custom video", 12, MUTED)
         + t(32, 134, "reels and a modular codebase that ships through CI/CD to TestFlight.", 12, MUTED) + '</g>']
    y, tw, gap = 162, 118, 13.6
    b.append(f'<rect x="32" y="{y + 25}" width="{W - 64}" height="2" fill="{RAMP[2]}"/>')
    b.append(sq(28, y + 22, 8, RED_HI, f'class="t" style="--w:{W - 56}px"'))
    for i, (name, sub) in enumerate(steps):
        x, last = 32 + i * (tw + gap), i == len(steps) - 1
        b.append(f'<g {anim("p", 0.4 + i * 0.1)}>'
                 f'<rect x="{x:.1f}" y="{y}" width="{tw}" height="52" fill="{TILE}" '
                 f'stroke="{RED if last else LINE}" stroke-width="{1.5 if last else 1}"/>'
                 + t(x + 10, y + 21, f"0{i + 1}", 9.5, RED) + t(x + 30, y + 21, name, 12, TEXT, 700)
                 + t(x + 10, y + 39, sub, 9.5, DIM) + '</g>')
    return svg(W, y + 78, "".join(b), "Now: lead iOS developer at TripShepherd, building live location, "
               "clustered maps, video reels, background uploads, modular Swift packages and CI/CD.")


# ---------------------------------------------------------------- links + push

ICONS = {
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18"/>',
    "linkedin": '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10.5v6M8 7.5v.1M12 16.5v-6M12 13c0-3.4 4.5-3.4 4.5 0v3.5"/>',
    "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17 7v.1"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 7.5l8.5 6 8.5-6"/>',
}


def link_tile(i, icon, label, detail):
    w, h = 414, 62
    body = (f'<g {anim("r", 0.1 + i * 0.1)}>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" fill="{BG}" stroke="{LINE}"/>'
            f'<g transform="translate(18 19)" fill="none" stroke="{RED}" stroke-width="1.7" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</g>'
            + t(56, 28, label, 13.5, TEXT, 700) + t(56, 45, detail, 10.5, DIM)
            + f'<path d="M{w - 30} 36l9-9m-6.5 0h6.5v6.5" fill="none" stroke="{DIM}" stroke-width="1.6"/></g>')
    return svg(w, h, body, f"{label}: {detail}", frame=False)


def push(total):
    n = 52
    b = [f'<text x="32" y="40" font-family="{MONO}" font-size="13" font-weight="700" fill="{TEXT}">'
         f'<tspan fill="{RED}">$</tspan> git push origin main</text>',
         f'<g {anim("a", 0.4)}>' + t(32, 62, f"Enumerating objects: {fmt(total)}, done.", 11, DIM) + '</g>',
         f'<g {anim("a", 0.7)}>' + t(32, 80, f"Writing objects: 100% ({total}/{total}), done.", 11, DIM) + '</g>']
    for k in range(n):
        b.append(sq(32 + k * 15, 94, 12, RAMP[min(6, 2 + k * 5 // n)], anim("a", 0.8 + k * 0.03)))
    end = 0.8 + n * 0.03
    b.append(f'<g {anim("r", end)}>' + t(32, 134, f"To github.com/{LOGIN}", 11, DIM)
             + t(32, 152, "   main -> main", 11, RED, 700) + '</g>')
    return svg(W, 176, "".join(b), f"git push origin main: {fmt(total)} contributions pushed this year")


# ---------------------------------------------------------------- README

README = """<div align="center">

<img src="{header}" width="100%" alt="Uzair Khalid. Lead iOS Developer at TripShepherd and UI Designer, with 6+ years of designing and shipping iOS apps.">

<img src="{about}" width="100%" alt="About me as a git log: from iOS developer in Islamabad to leading the TripShepherd iOS app.">

<img src="{stack}" width="100%" alt="My stack: Swift, Xcode, Kotlin Multiplatform, React Native, TypeScript, Next.js, Node.js, NestJS, Postgres, Firebase, Docker, GitHub Actions, fastlane, Figma, Tailwind and Claude.">

<img src="{skills}" width="100%" alt="My skills across design, AI, iOS, architecture, SDKs, Kotlin Multiplatform, React Native, web, backend, testing and shipping.">

<img src="{stats}" width="100%" alt="My GitHub stats and the languages in my public repositories.">

<img src="{streak}" width="100%" alt="Heatmap of my contributions over the last year, with my current and longest streaks.">

<img src="{work}" width="100%" alt="My commits in private repositories by area: iOS, backend, React Native, web and Kotlin Multiplatform.">

<img src="{projects}" width="100%" alt="Projects">

{tiles}

<img src="{now}" width="100%" alt="Now at TripShepherd as lead iOS developer: real-time location tracking, map clustering, modular Swift packages, video reels, background uploads and CI/CD.">

<a href="https://uzairkhalid-crypto.github.io/Portfolio/"><img src="{link-portfolio}" width="49.3%" alt="Portfolio"></a>
<a href="https://www.linkedin.com/in/uzair-khalid-937727173"><img src="{link-linkedin}" width="49.3%" alt="LinkedIn"></a>
<a href="https://www.instagram.com/devolper.scorpio"><img src="{link-instagram}" width="49.3%" alt="Instagram"></a>
<a href="mailto:uzairkhalid802@gmail.com"><img src="{link-email}" width="49.3%" alt="Email"></a>

<img src="{push}" width="100%" alt="git push origin main">

Thanks for visiting. Check out my projects or <a href="mailto:uzairkhalid802@gmail.com">get in touch</a> to collaborate.

</div>
"""


def slug(name):
    return "project-" + name.lower().strip("-")


def main():
    user = fetch()
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = [[(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for d in w["contributionDays"]]
             for w in cal["weeks"]]
    days = [d for w in weeks for d in w]
    total = cal["totalContributions"]
    files = {"header": header(), "about": about(), "stack": stack(), "skills": skills(),
             "stats": stats(user, total), "streak": streak(weeks, days, total), "work": work(),
             "projects": projects_head(), "now": now(), "push": push(total),
             "link-portfolio": link_tile(0, "globe", "Portfolio", "uzairkhalid-crypto.github.io/Portfolio"),
             "link-linkedin": link_tile(1, "linkedin", "LinkedIn", "in/uzair-khalid"),
             "link-instagram": link_tile(2, "instagram", "Instagram", "@devolper.scorpio"),
             "link-email": link_tile(3, "mail", "Email", "uzairkhalid802@gmail.com")}
    for i, proj in enumerate(PROJECTS):
        files[slug(proj[0])] = project_tile(i, *proj)
    # Each card is saved under a name that contains a hash of its content
    # (header.1a2b3c4d.svg). A changed card gets a new URL, so neither browsers
    # nor GitHub's image CDN can keep showing the previous drawing.
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    paths = {}
    for name, body in files.items():
        stamp = hashlib.sha1(body.encode()).hexdigest()[:8]
        (OUT / f"{name}.{stamp}.svg").write_text(body, encoding="utf-8")
        paths[name] = f"assets/{name}.{stamp}.svg"
    tiles = "\n".join(
        f'<a href="https://github.com/{LOGIN}/{p[0]}"><img src="{paths[slug(p[0])]}" width="49.3%" alt="{p[0]}"></a>'
        for p in PROJECTS)
    text = README.replace("{tiles}", tiles)
    for name, path in paths.items():
        text = text.replace("{" + name + "}", path)
    (ROOT / "README.md").write_text(text, encoding="utf-8")
    print(f"wrote {len(files)} cards to {OUT}")


if __name__ == "__main__":
    main()
