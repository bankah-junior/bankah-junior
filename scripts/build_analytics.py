"""Build the "Dev Terminal" GitHub analytics panel (assets/analytics-{dark,light}.svg).

    GITHUB_TOKEN=... python scripts/build_analytics.py

Runs daily from .github/workflows/analytics.yml. Standard library only.
Panels:
  * quote board   - last 365 days vs the 365 before, with change arrows
  * candles       - weekly candles of 7-day rolling contributions + 4-week MA
  * sessions      - commit times (UTC) by weekday x hour, with market sessions
With the built-in Actions token, commit times come from public repos only; the
contribution counts include private work if "Include private contributions"
is enabled on the GitHub profile.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "bankah-junior")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

SANS = "'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif"
MONO = "Consolas, 'Fira Code', 'Courier New', monospace"
W, H = 900, 430

THEMES = {
    "dark": dict(bg="#0D1117", border="#30363D", panel="#161B22", text="#E6EDF3", muted="#8B949E",
                 grid="#21262D", up="#3FB950", down="#F85149", ma="#D29922", empty="#161B22",
                 heat=["#0E4429", "#006D32", "#26A641", "#39D353"]),
    "light": dict(bg="#FFFFFF", border="#D0D7DE", panel="#F6F8FA", text="#1F2328", muted="#59636E",
                  grid="#EAEEF2", up="#1A7F37", down="#CF222E", ma="#9A6700", empty="#EBEDF0",
                  heat=["#9BE9A8", "#40C463", "#30A14E", "#216E39"]),
}
SESSIONS = [("ASIA", 0, 9, "#BC8CFF"), ("LONDON", 7, 16, "#58A6FF"), ("NEW YORK", 12, 21, "#D29922")]


# ── data ────────────────────────────────────────────────────────────────
def gql(query, **variables):
    if not TOKEN:
        sys.exit("Set GITHUB_TOKEN (or GH_TOKEN) to call the GitHub GraphQL API")
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "dev-terminal"})
    for attempt in range(3):  # GitHub occasionally answers heavy queries with 502
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))
    if body.get("errors"):
        sys.exit(f"GraphQL error: {body['errors']}")
    return body["data"]


COLLECTION = """
  totalCommitContributions totalPullRequestContributions totalIssueContributions
  totalRepositoriesWithContributedCommits restrictedContributionsCount
  contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
"""


def fetch():
    now = datetime.now(timezone.utc)
    cur_from, prev_from = now - timedelta(days=364), now - timedelta(days=729)
    data = gql(f"""query($login:String!, $cf:DateTime!, $ct:DateTime!, $pf:DateTime!, $pt:DateTime!) {{
      user(login:$login) {{ id
        cur: contributionsCollection(from:$cf, to:$ct) {{ {COLLECTION} }}
        prev: contributionsCollection(from:$pf, to:$pt) {{ {COLLECTION} }}
      }} }}""", login=LOGIN, cf=cur_from.isoformat(), ct=now.isoformat(),
               pf=prev_from.isoformat(), pt=(cur_from - timedelta(seconds=1)).isoformat())["user"]

    # commit timestamps for the sessions clock
    times, cursor = [], None
    for _ in range(12):  # up to 300 repos, most recently pushed first
        page = gql("""query($login:String!, $id:ID!, $since:GitTimestamp!, $after:String) {
          user(login:$login) { repositories(first:25, after:$after, ownerAffiliations:OWNER, isFork:false,
                                            orderBy:{field:PUSHED_AT, direction:DESC}) {
            pageInfo { hasNextPage endCursor }
            nodes { pushedAt defaultBranchRef { target { ... on Commit {
              history(first:100, since:$since, author:{id:$id}) { nodes { committedDate } } } } } } } } }""",
                   login=LOGIN, id=data["id"], since=cur_from.isoformat(), after=cursor)["user"]["repositories"]
        for repo in page["nodes"]:
            if repo["pushedAt"] < cur_from.isoformat():
                page["pageInfo"]["hasNextPage"] = False
                break
            ref = repo.get("defaultBranchRef") or {}
            for c in ((ref.get("target") or {}).get("history") or {}).get("nodes", []):
                times.append(datetime.fromisoformat(c["committedDate"].replace("Z", "+00:00")).astimezone(timezone.utc))
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    return data, times


def days_of(coll):
    return [(date.fromisoformat(d["date"]), d["contributionCount"])
            for w in coll["contributionCalendar"]["weeks"] for d in w["contributionDays"]]


def streaks(days):
    counts = [c for _, c in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0:  # today not counted yet
        i -= 1
    while i >= 0 and counts[i]:
        current += 1
        i -= 1
    return current, longest


# ── drawing ─────────────────────────────────────────────────────────────
def T(x, y, s, size=11, weight=400, fill="#000", font=MONO, anchor="start", extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" style="font:{weight} {size}px {font};fill:{fill}" {extra}>{s}</text>'


def change(cur, prev, t):
    if prev == 0:
        return ("NEW", t["up"]) if cur else ("—", t["muted"])
    pct = (cur - prev) / prev * 100
    if abs(pct) < 0.5:
        return ("— 0%", t["muted"])
    return (f"▲ {pct:.0f}%", t["up"]) if pct > 0 else (f"▼ {abs(pct):.0f}%", t["down"])


def quote_board(t, cur, prev, cdays, pdays):
    cs, ls = streaks(cdays)
    active = sum(1 for _, c in cdays if c)
    pactive = sum(1 for _, c in pdays if c)
    tiles = [
        ("CONTRIBUTIONS", cur["contributionCalendar"]["totalContributions"], prev["contributionCalendar"]["totalContributions"]),
        ("COMMITS", cur["totalCommitContributions"], prev["totalCommitContributions"]),
        ("PULL REQUESTS", cur["totalPullRequestContributions"], prev["totalPullRequestContributions"]),
        ("ACTIVE DAYS", active, pactive),
        ("REPOS", cur["totalRepositoriesWithContributedCommits"], prev["totalRepositoriesWithContributedCommits"]),
        ("STREAK", cs, None),
    ]
    tw = (W - 24 - 5 * 8) / 6
    o = []
    for i, (label, v, p) in enumerate(tiles):
        x = 12 + i * (tw + 8)
        if p is None:
            chg, col = f"best {ls}d", t["muted"]
            val = f"{v}d"
        else:
            (chg, col), val = change(v, p, t), f"{v:,}"
        o.append(f'<g class="tile" style="animation-delay:{0.1 + i * 0.08:.2f}s">'
                 f'<rect x="{x:.1f}" y="52" width="{tw:.1f}" height="62" rx="8" fill="{t["panel"]}" stroke="{t["border"]}"/>'
                 f'{T(x + 12, 70, label, 9.5, 700, t["muted"], SANS, extra="letter-spacing=\".05em\"")}'
                 f'{T(x + 12, 99, val, 22, 800, t["text"])}'
                 f'{T(x + tw - 10, 99, chg, 10.5, 700, col, anchor="end")}</g>')
    return o


def candles(t, cdays):
    counts = [c for _, c in cdays]
    roll = [sum(counts[max(0, i - 6):i + 1]) for i in range(len(counts))]
    n = len(roll) // 7
    roll, dts = roll[-n * 7:], [d for d, _ in cdays][-n * 7:]
    weeks = []
    for w in range(n):
        seg = roll[w * 7:(w + 1) * 7]
        weeks.append((seg[0], max(seg), min(seg), seg[-1], dts[w * 7]))
    x0, x1, y0, y1 = 24, 548, 150, 382
    hi = max([wk[1] for wk in weeks] + [5])
    hi = hi * 1.1

    def py(v):
        return y1 - v / hi * (y1 - y0)

    o = [f'<rect x="12" y="124" width="{x1 - 12 + 50}" height="294" rx="8" fill="{t["panel"]}" stroke="{t["border"]}"/>',
         T(24, 142, "CONTRIBUTIONS · WEEKLY CANDLES", 10, 700, t["muted"], SANS, extra='letter-spacing=".05em"'),
         T(x1 + 34, 142, "7-day rolling", 9.5, 500, t["muted"], anchor="end")]
    for k in range(5):
        v = hi / 1.1 * k / 4
        o.append(f'<line x1="{x0}" y1="{py(v):.1f}" x2="{x1}" y2="{py(v):.1f}" stroke="{t["grid"]}" stroke-dasharray="3 4"/>')
        o.append(T(x1 + 6, py(v) + 3.5, f"{v:.0f}", 9.5, 500, t["muted"]))
    step = (x1 - x0) / max(n, 1)
    bw = max(step * 0.62, 2)
    last_month = None
    for i, (op, h, l, cl, d0) in enumerate(weeks):
        cx = x0 + step * (i + 0.5)
        col = t["up"] if cl >= op else t["down"]
        top, bot = py(max(op, cl)), py(min(op, cl))
        o.append(f'<g class="cd" style="animation-delay:{0.4 + i * 0.03:.2f}s">'
                 f'<line x1="{cx:.1f}" y1="{py(h):.1f}" x2="{cx:.1f}" y2="{py(l):.1f}" stroke="{col}" stroke-width="1.4"/>'
                 f'<rect x="{cx - bw / 2:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(bot - top, 1.5):.1f}" rx="1" fill="{col}"/></g>')
        if d0.month != last_month and d0.day <= 7:
            o.append(T(cx, 400, d0.strftime("%b"), 9.5, 500, t["muted"], anchor="middle"))
            last_month = d0.month
    closes = [wk[3] for wk in weeks]
    ma = [sum(closes[max(0, i - 3):i + 1]) / len(closes[max(0, i - 3):i + 1]) for i in range(n)]
    pts = " ".join(f"{x0 + step * (i + 0.5):.1f},{py(v):.1f}" for i, v in enumerate(ma))
    o.append(f'<polyline class="ma" pathLength="1000" points="{pts}" fill="none" stroke="{t["ma"]}" stroke-width="2" stroke-linejoin="round"/>')
    lx, ly = x0 + step * (n - 0.5), py(closes[-1])
    o.append(f'<g class="end"><circle class="pulse" cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="none" stroke="{t["ma"]}" stroke-width="2"/>'
             f'<rect x="{x1 + 2}" y="{ly - 8:.1f}" width="40" height="16" rx="3" fill="{t["up"] if closes[-1] >= closes[-2] else t["down"]}"/>'
             f'{T(x1 + 22, ly + 3.5, f"{closes[-1]}", 10, 800, "#FFFFFF", anchor="middle")}</g>')
    o.append(f'<line x1="{x0}" y1="410" x2="{x0 + 14}" y2="410" stroke="{t["ma"]}" stroke-width="2"/>'
             + T(x0 + 19, 413.5, "4-week MA", 9.5, 500, t["muted"]))
    return o


def sessions(t, times):
    x0, y0 = 622, 196
    cw, ch = 9.6, 21
    grid = [[0] * 24 for _ in range(7)]
    for ts in times:
        grid[ts.weekday()][ts.hour] += 1
    peak = max(max(r) for r in grid) or 1
    o = [f'<rect x="{x0 - 16}" y="124" width="{W - 12 - (x0 - 16)}" height="294" rx="8" fill="{t["panel"]}" stroke="{t["border"]}"/>',
         T(x0 - 4, 142, "COMMIT SESSIONS · UTC", 10, 700, t["muted"], SANS, extra='letter-spacing=".05em"')]
    for k, (name, a, b, col) in enumerate(SESSIONS):
        y = 154 + k * 11
        o.append(f'<rect x="{x0 + 24 + a * cw:.1f}" y="{y - 2}" width="{(b - a) * cw - 1:.1f}" height="10" rx="5" fill="{col}" fill-opacity=".9"/>'
                 + T(x0 + 24 + (a + b) / 2 * cw, y + 5.8, name, 7.5, 800, "#FFFFFF", anchor="middle"))
    for r, day in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
        y = y0 + r * ch
        o.append(T(x0 + 18, y + 14, day, 9, 500, t["muted"], anchor="end"))
        for h in range(24):
            v = grid[r][h]
            fill = t["empty"] if v == 0 else t["heat"][min(3, int(v / peak * 3.999))]
            o.append(f'<rect class="hc" x="{x0 + 24 + h * cw:.1f}" y="{y}" width="{cw - 2:.1f}" height="{ch - 3}" rx="2" '
                     f'fill="{fill}" style="animation-delay:{0.6 + h * 0.04:.2f}s"/>')
    for h in (0, 6, 12, 18):
        o.append(T(x0 + 24 + h * cw, y0 + 7 * ch + 10, f"{h:02d}", 8.5, 500, t["muted"]))
    totals = [(name, sum(grid[r][h] for r in range(7) for h in range(a, b)), col) for name, a, b, col in SESSIONS]
    best = max(totals, key=lambda s: s[1])
    hours = [sum(grid[r][h] for r in range(7)) for h in range(24)]
    ph = hours.index(max(hours))
    if times:
        o.append(T(x0 - 4, 400, f'Most active: <tspan fill="{best[2]}" font-weight="800">{best[0].title()}</tspan>'
                                f' · peak {ph:02d}:00 UTC', 10.5, 600, t["text"], SANS))
        o.append(T(x0 - 4, 413, f"{len(times):,} commits analysed (default branches)", 9.5, 500, t["muted"]))
    return o


def build(t, data, times):
    cur, prev = data["cur"], data["prev"]
    cdays, pdays = days_of(cur), days_of(prev)
    today = datetime.now(timezone.utc).strftime("%d %b %Y").lstrip("0")
    body = quote_board(t, cur, prev, cdays, pdays) + candles(t, cdays) + sessions(t, times)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub activity for {LOGIN} over the last year">
<title>Dev Terminal: GitHub activity for {LOGIN}, last 52 weeks</title>
<style>
  .tile {{ opacity: 0; animation: up .5s ease-out forwards; }}
  .cd {{ opacity: 0; animation: grow .35s ease-out forwards; transform-box: fill-box; transform-origin: center bottom; }}
  .ma {{ stroke-dasharray: 1000; stroke-dashoffset: 1000; animation: draw 1.6s ease-in-out 2.1s forwards; }}
  .end {{ opacity: 0; animation: up .4s ease-out 3.4s forwards; }}
  .pulse {{ transform-box: fill-box; transform-origin: center; animation: pulse 1.6s ease-out 3.6s infinite; }}
  .hc {{ opacity: 0; animation: up .4s ease-out forwards; }}
  .live {{ animation: live 1.4s ease-in-out infinite; }}
  @keyframes up {{ from {{ opacity: 0; transform: translateY(4px); }} to {{ opacity: 1; transform: none; }} }}
  @keyframes grow {{ from {{ opacity: 0; transform: scaleY(.1); }} to {{ opacity: 1; transform: scaleY(1); }} }}
  @keyframes draw {{ to {{ stroke-dashoffset: 0; }} }}
  @keyframes pulse {{ from {{ opacity: .9; transform: scale(.5); }} to {{ opacity: 0; transform: scale(2.6); }} }}
  @keyframes live {{ 50% {{ opacity: .25; }} }}
  @media (prefers-reduced-motion: reduce) {{
    .tile, .cd, .end, .hc, .ma, .pulse, .live {{ animation: none; opacity: 1; stroke-dashoffset: 0; }}
  }}
</style>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="{t["bg"]}" stroke="{t["border"]}"/>
{T(14, 30, "DEV TERMINAL", 15, 800, t["text"], SANS, extra='letter-spacing=".04em"')}
<circle class="live" cx="150" cy="25" r="4" fill="#F85149"/>
{T(159, 29.5, "LIVE", 10, 700, "#F85149")}
{T(W - 14, 30, f"@{LOGIN} · last 52 weeks vs prior · updated {today}", 11, 400, t["muted"], anchor="end")}
{"".join(body)}
</svg>
'''


def main():
    data, times = fetch()
    OUT.mkdir(exist_ok=True)
    for name, t in THEMES.items():
        (OUT / f"analytics-{name}.svg").write_text(build(t, data, times), encoding="utf-8")
    c = data["cur"]
    print(f"contributions {c['contributionCalendar']['totalContributions']} (private {c['restrictedContributionsCount']}), "
          f"commit times {len(times)} -> assets/analytics-*.svg")


if __name__ == "__main__":
    main()
