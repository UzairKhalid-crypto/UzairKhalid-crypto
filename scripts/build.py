#!/usr/bin/env python3
"""Draws the SVG cards used by README.md from live GitHub contribution data.

Usage: python3 scripts/build.py        (needs the `gh` CLI, logged in)
"""
import base64
import hashlib
import datetime as dt
import json
import pathlib
import re
import subprocess
import urllib.request
from xml.sax.saxutils import escape as esc

LOGIN = "UzairKhalid-crypto"
OUT = pathlib.Path(__file__).resolve().parent.parent / "assets"

W = 840
BG, TILE, LINE = "#0c0c0e", "#141417", "#26262b"
TEXT, MUTED, DIM = "#ffffff", "#b4b4bb", "#6b6b73"
ACC, ON_ACC = "#ffd60a", "#141100"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

QUERY = """query($login:String!){user(login:$login){
  contributionsCollection{contributionCalendar{totalContributions
    weeks{contributionDays{date contributionCount}}}}}}"""


def fetch():
    out = subprocess.run(
        ["gh", "api", "graphql", "-f", "query=" + QUERY, "-f", "login=" + LOGIN],
        check=True, capture_output=True, text=True).stdout
    return json.loads(out)["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def svg(w, h, body, label, frame=True):
    bg = ""
    if frame:
        bg = (f'<defs><pattern id="d" width="14" height="14" patternUnits="userSpaceOnUse">'
              f'<circle cx="1" cy="1" r=".7" fill="#1d1d21"/></pattern></defs>'
              f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="{BG}" stroke="{LINE}"/>'
              f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="14" fill="url(#d)"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">'
            f'<title>{esc(label)}</title>{bg}{body}</svg>\n')


def t(x, y, s, size=13, fill=TEXT, font=MONO, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{esc(s)}</text>')


def mono_w(s, size):
    return len(s) * size * 0.602


def fmt(n):
    return f"{n:,}"


def day(d):
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


# ---------------------------------------------------------------- cards

def avatar():
    """The GitHub profile photo as a data URI, or None when it can't be fetched."""
    try:
        with urllib.request.urlopen(f"https://github.com/{LOGIN}.png?size=192", timeout=20) as r:
            kind = r.headers.get_content_type()
            return f"data:{kind};base64,{base64.b64encode(r.read()).decode()}"
    except OSError:
        return None


def header():
    photo = avatar()
    if photo:
        face = (f'<clipPath id="face"><circle cx="84" cy="88" r="44"/></clipPath>'
                f'<image href="{photo}" x="40" y="44" width="88" height="88" clip-path="url(#face)" '
                f'preserveAspectRatio="xMidYMid slice"/>')
    else:
        face = (f'<circle cx="84" cy="88" r="44" fill="{TILE}"/>'
                + t(84, 99, "UK", 30, TEXT, SANS, 800, "middle"))
    b = [face,
         f'<circle cx="84" cy="88" r="44.5" fill="none" stroke="#34343c"/>',
         t(159, 72, "Uzair Khalid", 34, TEXT, SANS, 800, extra='letter-spacing="-0.5"'),
         f'<text x="160" y="99" font-family="{SANS}" font-size="15" fill="{MUTED}">'
         f'<tspan fill="{TEXT}" font-weight="600">Lead iOS Developer</tspan> at '
         f'<tspan fill="{ACC}" font-weight="600">TripShepherd</tspan>'
         f'<tspan fill="{DIM}">  ·  </tspan><tspan fill="{TEXT}" font-weight="600">UI Designer</tspan></text>',
         t(160, 124, "6+ years designing and shipping iOS apps, plus the cross-platform apps and backend around them.",
           14, MUTED, SANS),
         f'<rect x="160" y="138" width="{W - 192}" height="1" fill="{LINE}"/>',
         t(160, 160, "Swift  /  SwiftUI  /  UI Design  /  Kotlin Multiplatform  /  React Native  /  Node.js", 11.5, DIM,
           extra='xml:space="preserve"')]
    return svg(W, 184, "".join(b), "Uzair Khalid. Lead iOS Developer at TripShepherd and UI Designer.")


ICONS = {
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18"/>',
    "linkedin": '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10.5v6M8 7.5v.1M12 16.5v-6M12 13c0-3.4 4.5-3.4 4.5 0v3.5"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 7.5l8.5 6 8.5-6"/>',
}


def link_tile(icon, label, detail):
    w, h = 272, 60
    body = (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{BG}" stroke="{LINE}"/>'
            f'<g transform="translate(18 18)" fill="none" stroke="{MUTED}" stroke-width="1.6" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</g>'
            + t(56, 26, label, 14, TEXT, SANS, 600)
            + t(56, 43, detail, 10.5, DIM)
            + f'<path d="M{w - 28} 34l8-8m-6 0h6v6" fill="none" stroke="{DIM}" stroke-width="1.5" '
              f'stroke-linecap="round" stroke-linejoin="round"/>')
    return svg(w, h, body, f"{label}: {detail}", frame=False)


def stats(total, months, days, today):
    (by, bm), bv = max(months.items(), key=lambda kv: kv[1])
    top = max(days, key=lambda d: d[1])
    tiles = [(fmt(total), "contributions in", "the last year"),
             (fmt(bv), "my most productive month,", f"{MONTHS[bm - 1]} {by}"),
             (fmt(top[1]), "my record for a single day,", day(top[0]))]
    b = [t(32, 46, "On GitHub", 20, TEXT, SANS, 800),
         t(W - 32, 44, f"redrawn every night · {day(today)}", 11, DIM, anchor="end")]
    for i, (num, l1, l2) in enumerate(tiles):
        x, hot = 32 + i * 263, i == 0
        ink, sub = (ON_ACC, ON_ACC) if hot else (TEXT, MUTED)
        b.append(f'<rect x="{x}" y="64" width="250" height="104" rx="10" fill="{ACC if hot else TILE}" '
                 f'stroke="{ACC if hot else LINE}"/>')
        b.append(t(x + 16, 108, num, 38, ink, SANS, 800))
        b.append(t(x + 16, 132, l1, 11, sub))
        b.append(t(x + 16, 148, l2, 11, sub))
    run = best = current = 0
    for d, c in days:
        run = run + 1 if c else 0
        best = max(best, run)
    for d, c in reversed(days[:-1] if not days[-1][1] else days):
        if not c:
            break
        current += 1
    active = sum(1 for _, c in days if c)
    row = [(f"{active}", "active days", "in the last year"),
           (f"{best}", "days in a row,", "my longest streak"),
           (f"{current}", "days in a row", "right now")]
    for i, (num, l1, l2) in enumerate(row):
        x = 32 + i * 263
        b.append(f'<rect x="{x}" y="180" width="250" height="72" rx="10" fill="{TILE}" stroke="{LINE}"/>')
        b.append(t(x + 16, 226, num, 30, TEXT, SANS, 800))
        b.append(t(x + 104, 212, l1, 11, MUTED))
        b.append(t(x + 104, 228, l2, 11, MUTED))
    return svg(W, 280, "".join(b), f"{fmt(total)} contributions in the last year, "
               f"{active} active days, longest streak {best} days")


def weekdays(days):
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    sums = [0] * 7
    for d, c in days:
        sums[d.weekday()] += c
    peak = max(range(7), key=sums.__getitem__)
    b = [f'<text x="32" y="46" font-family="{SANS}" font-size="20" font-weight="800" fill="{TEXT}">'
         f'Busiest on <tspan fill="{ACC}">{names[peak]}s</tspan></text>',
         t(W - 32, 44, "contributions by weekday, last year", 11, DIM, anchor="end")]
    base, top_h, slot, mx = 196, 104, (W - 64) / 7, max(sums) or 1
    b.append(f'<rect x="32" y="{base}" width="{W - 64}" height="1" fill="{LINE}"/>')
    for i, v in enumerate(sums):
        cx, h = 32 + slot * (i + 0.5), max(2, round(top_h * v / mx))
        b.append(f'<rect x="{cx - 38:.1f}" y="{base - h}" width="76" height="{h}" rx="4" '
                 f'fill="{ACC if i == peak else "#2c2c33"}"/>')
        b.append(t(cx, base - h - 7, fmt(v), 10, ACC if i == peak else TEXT, weight=700, anchor="middle"))
        b.append(t(cx, base + 20, names[i][:3], 10, DIM, anchor="middle"))
    return svg(W, 232, "".join(b), f"Contributions by weekday, busiest on {names[peak]}s")


def heatmap(weeks):
    weeks = weeks[-27:]
    cells = [d for w in weeks for d in w]
    total = sum(c for _, c in cells)
    vals = sorted(c for _, c in cells if c)
    cuts = [vals[int(len(vals) * q)] for q in (0.25, 0.5, 0.75)] if vals else [1, 2, 3]
    shades = [(0.22, ACC), (0.45, ACC), (0.72, ON_ACC), (1, ON_ACC)]
    num = fmt(total)
    b = [t(32, 46, num, 22, ACC, SANS, 800),
         t(40 + len(num) * 13.5, 46, "contributions in the last 6 months", 15, TEXT, SANS, 600)]
    x0, y0, step, size = 30, 86, 29, 26
    seen = None
    for i, w in enumerate(weeks):
        m = w[0][0].month
        if m != seen:
            if seen is not None or w[0][0].day <= 7:
                b.append(t(x0 + i * step, 76, MONTHS[m - 1], 10, DIM))
            seen = m
        for d, c in w:
            x, y = x0 + i * step, y0 + d.isoweekday() % 7 * step
            if not c:
                b.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="5" fill="{TILE}"/>')
                continue
            op, ink = shades[sum(c > k for k in cuts)]
            b.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="5" fill="{ACC}" fill-opacity="{op}"/>')
            b.append(t(x + size / 2, y + 17, str(c), 9, ink, weight=700, anchor="middle"))
    yb = y0 + 7 * step + 18
    b.append(t(32, yb, "contributions per day", 10, DIM))
    b.append(t(W - 118, yb, "less", 10, DIM, anchor="end"))
    for i, (op, _) in enumerate(shades):
        b.append(f'<rect x="{W - 110 + i * 15}" y="{yb - 10}" width="11" height="11" rx="3" fill="{ACC}" fill-opacity="{op}"/>')
    b.append(t(W - 46, yb, "more", 10, DIM))
    return svg(W, yb + 22, "".join(b), f"{num} contributions in the last 6 months")


def monthly(months, today):
    year = {m: months.get((today.year, m), 0) for m in range(1, today.month + 1)}
    past = {m: v for m, v in year.items() if m < today.month} or year
    peak = max(past, key=past.get)
    low = min((v for m, v in past.items() if m <= peak and v), default=0)
    head = f"From {fmt(low)} to "
    b = [f'<text x="32" y="48" font-family="{SANS}" font-size="20" font-weight="800" fill="{TEXT}">'
         f'{esc(head)}<tspan fill="{ACC}">{fmt(past[peak])}</tspan> a month</text>']
    base, top_h, slot = 214, 120, (W - 64) / 12
    b.append(f'<rect x="32" y="{base}" width="{W - 64}" height="1" fill="{LINE}"/>')
    mx = max(year.values()) or 1
    for m in range(1, 13):
        cx = 32 + slot * (m - 0.5)
        b.append(t(cx, base + 20, MONTHS[m - 1], 10, DIM, anchor="middle"))
        if m not in year:
            continue
        v = year[m]
        h = max(2, round(top_h * v / mx))
        b.append(f'<rect x="{cx - 22:.1f}" y="{base - h}" width="44" height="{h}" rx="4" '
                 f'fill="{ACC if m == peak else "#2c2c33"}"/>')
        b.append(t(cx, base - h - 7, fmt(v), 10, ACC if m == peak else TEXT, weight=700, anchor="middle"))
        if m == today.month:
            b.append(t(cx, base + 33, "so far", 9, DIM, anchor="middle"))
    return svg(W, 262, "".join(b), f"Contributions per month in {today.year}, peaking at {fmt(past[peak])}")


SKILLS = [
    ("Design", ["UI design", "Design systems", "Motion + animation", "Prototyping in SwiftUI"]),
    ("AI", ["Claude", "Claude Code", "Codex", "Claude API", "OpenAI API", "Gemini API",
            "On-device LLMs", "AI-assisted development"]),
    ("iOS", ["Swift", "SwiftUI", "UIKit", "Combine", "Swift Concurrency", "SwiftData", "MapKit",
             "CoreLocation", "AVFoundation", "AVKit", "PhotosUI", "WebKit", "CallKit", "Keychain",
             "UserNotifications"]),
    ("Architecture", ["MVVM", "Modular Swift packages", "URLSession + Codable", "REST APIs",
                      "WebSockets", "Deep links", "XCTest"]),
    ("iOS SDKs", ["Firebase", "Stripe", "Sign in with Apple", "Google Sign-In", "Facebook SDK",
                  "AWS S3", "Google Maps", "Adjust", "Kingfisher", "Lottie", "Google Mobile Ads"]),
    ("Kotlin Multiplatform", ["Kotlin", "Compose Multiplatform", "Ktor", "Koin", "SQLDelight",
                              "Coroutines", "Media3", "CameraX", "Twilio Voice"]),
    ("React Native", ["React Native", "Expo", "Expo Router", "TypeScript", "Zustand", "TanStack Query",
                      "React Hook Form", "Zod", "Reanimated", "SQLite"]),
    ("Web", ["Next.js", "React", "Tailwind CSS", "Mapbox", "Recharts", "Socket.IO", "Stripe Connect",
             "Clerk", "Drizzle"]),
    ("Backend", ["Node.js", "NestJS", "PostgreSQL", "Prisma", "Redis", "BullMQ", "AWS S3 + SES",
                 "Twilio", "OpenTelemetry", "Docker"]),
    ("Testing + shipping", ["Jest", "Vitest", "Playwright", "GitHub Actions", "Fastlane", "Bitrise",
                            "TestFlight", "Sentry"]),
]


# Commits in the private repositories I work in, grouped by area (counted 9 Dec 2026).
WORK = [("iOS", 1385), ("Backend", 414), ("React Native", 228), ("Web", 139), ("Kotlin Multiplatform", 82)]


def work():
    total = sum(n for _, n in WORK)
    b = [f'<text x="32" y="46" font-family="{SANS}" font-size="20" font-weight="800" fill="{TEXT}">'
         f'<tspan fill="{ACC}">{fmt(total)}</tspan> commits of private work</text>',
         t(W - 32, 44, "by area · Dec 2026", 11, DIM, anchor="end")]
    x0, span, y = 206, W - 32 - 206 - 56, 72
    top = max(n for _, n in WORK)
    for i, (area, n) in enumerate(WORK):
        w = max(4, span * n / top)
        b.append(t(32, y + 15, area, 12, TEXT))
        b.append(f'<rect x="{x0}" y="{y}" width="{span}" height="22" rx="5" fill="{TILE}"/>')
        b.append(f'<rect x="{x0}" y="{y}" width="{w:.0f}" height="22" rx="5" fill="{ACC if i == 0 else "#3a3a42"}"/>')
        b.append(t(W - 32, y + 15, fmt(n), 12, ACC if i == 0 else TEXT, weight=700, anchor="end"))
        y += 34
    return svg(W, y + 14, "".join(b),
               f"{fmt(total)} commits of private work: " + ", ".join(f"{a} {fmt(n)}" for a, n in WORK))


def skills():
    b = [t(32, 46, "Skills", 20, TEXT, SANS, 800),
         t(W - 32, 44, "what I build with", 11, DIM, anchor="end")]
    x0, y, right = 206, 70, W - 32
    for group, items in SKILLS:
        b.append(t(32, y + 17, group.upper(), 10.5, ACC, weight=700, extra='letter-spacing="1"'))
        x = x0
        for item in items:
            w = mono_w(item, 11.5) + 22
            if x + w > right:
                x, y = x0, y + 34
            b.append(f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="26" rx="6" fill="{TILE}" stroke="{LINE}"/>')
            b.append(t(x + w / 2, y + 17.5, item, 11.5, TEXT, anchor="middle"))
            x += w + 8
        y += 46
        b.append(f'<rect x="32" y="{y - 10}" width="{W - 64}" height="1" fill="{LINE}" opacity=".6"/>')
    b.pop()
    return svg(W, y + 8, "".join(b),
               "Skills: " + "; ".join(f"{g}: {', '.join(i)}" for g, i in SKILLS))


PROJECTS = [
    ("PhotoPickerSwiftUI", "Photo library, camera and cropping", "behind a single SwiftUI modifier.",
     "Swift Package · PhotosUI"),
    ("ToDo-List-App", "A to-do app built on SwiftData,", "written right after WWDC 2023.",
     "SwiftUI · SwiftData"),
    ("TabBar-with-KeyFrame-Animation", "A custom SwiftUI tab bar", "animated with keyframes.",
     "SwiftUI · Animation"),
    ("MTrack", "A movie browser with lists,", "detail pages and search.",
     "SwiftUI · Combine · REST"),
    ("UberClone-Map-", "The map and search screens", "of a ride-hailing app.",
     "SwiftUI · MapKit · CoreLocation"),
    ("QuranLink-Website", "The site for QuranLink: live", "one-to-one Quran classes.",
     "Next.js · TypeScript · Tailwind"),
]


def project_tile(name, line1, line2, stack):
    w, h = 414, 118
    body = (f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="{BG}" stroke="{LINE}"/>'
            f'<path d="M20 20h6.5l2 2.5H36v9.5H20z" fill="none" stroke="{ACC}" stroke-width="1.6" stroke-linejoin="round"/>'
            + t(46, 32, name, 15, TEXT, SANS, 700)
            + t(20, 58, line1, 12.5, MUTED, SANS)
            + t(20, 76, line2, 12.5, MUTED, SANS)
            + t(20, 101, stack, 10.5, ACC)
            + f'<path d="M{w - 30} 32l9-9m-6.5 0h6.5v6.5" fill="none" stroke="{DIM}" stroke-width="1.6" '
              f'stroke-linecap="round" stroke-linejoin="round"/>')
    return svg(w, h, body, f"{name}: {line1} {line2}", frame=False)


def now():
    steps = [("Track", "real-time location"), ("Map", "clustering, MapKit"), ("Modules", "swift packages"),
             ("Reels", "AVFoundation"), ("Upload", "background, cached"), ("Ship", "fastlane, bitrise")]
    b = [t(32, 46, "NOW AT TRIPSHEPHERD", 11, ACC, weight=700, extra='letter-spacing="1"'),
         t(32, 86, "Lead iOS developer", 30, TEXT, SANS, 800),
         t(32, 118, "I lead development of the TripShepherd iOS app: live location, clustered maps,", 14, MUTED, SANS),
         t(32, 138, "custom video reels and a modular codebase that ships through CI/CD to TestFlight.", 14, MUTED, SANS),
         t(32, 176, "what I build there", 11, DIM)]
    for i, (name, sub) in enumerate(steps):
        x, last = 32 + i * 131, i == len(steps) - 1
        b.append(f'<rect x="{x}" y="190" width="121" height="52" rx="8" fill="{TILE}" '
                 f'stroke="{ACC if last else LINE}" stroke-width="{1.5 if last else 1}"/>')
        b.append(t(x + 10, 211, f"0{i + 1}", 9, DIM))
        b.append(t(x + 28, 211, name, 12, TEXT, weight=700))
        b.append(t(x + 10, 230, sub, 9, MUTED))
    return svg(W, 270, "".join(b), "Now at TripShepherd: lead iOS developer")


def main():
    cal = fetch()
    weeks = [[(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for d in w["contributionDays"]]
             for w in cal["weeks"]]
    days = [d for w in weeks for d in w]
    months = {}
    for d, c in days:
        months[(d.year, d.month)] = months.get((d.year, d.month), 0) + c
    today = days[-1][0]
    OUT.mkdir(exist_ok=True)
    files = {"header": header(), "stats": stats(cal["totalContributions"], months, days, today),
             "heatmap": heatmap(weeks), "monthly": monthly(months, today),
             "weekdays": weekdays(days),
             "skills": skills(), "work": work(), "now": now(),
             "link-portfolio": link_tile("globe", "Portfolio", "uzairkhalid-crypto.github.io"),
             "link-linkedin": link_tile("linkedin", "LinkedIn", "in/uzair-khalid"),
             "link-email": link_tile("mail", "Email", "uzairkhalid802@gmail.com")}
    for proj in PROJECTS:
        files["project-" + proj[0].lower().strip("-")] = project_tile(*proj)
    # Each card is saved under a name that contains a hash of its content
    # (header.1a2b3c4d.svg). A changed card gets a new URL, so neither browsers
    # nor GitHub's image CDN can keep showing the previous drawing.
    readme = OUT.parent / "README.md"
    text = readme.read_text(encoding="utf-8")
    for old in OUT.glob("*.svg"):
        old.unlink()
    for name, body in files.items():
        stamp = hashlib.sha1(body.encode()).hexdigest()[:8]
        (OUT / f"{name}.{stamp}.svg").write_text(body, encoding="utf-8")
        text, n = re.subn(rf'assets/{re.escape(name)}(\.\w{{8}})?\.svg(\?v=\w+)?"',
                          f'assets/{name}.{stamp}.svg"', text)
        if n != 1:
            raise SystemExit(f"README.md should reference {name}.svg exactly once, found {n}")
    readme.write_text(text, encoding="utf-8")
    print(f"wrote {len(files)} cards to {OUT}")


if __name__ == "__main__":
    main()
