"""Build the stack heatmap SVGs from owned, non-fork GitHub repositories.

    GITHUB_TOKEN=... python scripts/build_stack_heatmap.py

An optional read-only STATS_TOKEN can be used to include private repositories.
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
LOGIN = os.environ.get("GITHUB_REPOSITORY_OWNER", "bankah-junior")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
API = "https://api.github.com"
W, H = 900, 470
SANS = "'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif"
MONO = "Consolas, 'Fira Code', 'Courier New', monospace"

THEMES = {
    "dark": {
        "bg": "#0D1117", "border": "#30363D", "text": "#E6EDF3", "muted": "#8B949E",
        "recent": "#2EA043", "active": "#238636", "old": "#414852", "idle": "#8E2B2B",
    },
    "light": {
        "bg": "#FFFFFF", "border": "#D0D7DE", "text": "#1F2328", "muted": "#59636E",
        "recent": "#1A7F37", "active": "#2DA44E", "old": "#8C959F", "idle": "#CF222E",
    },
}

# Each technology is inferred from committed file paths or dependency manifests.
TECH = [
    ("FRONTEND & MOBILE", "React", (), ("react",)),
    ("FRONTEND & MOBILE", "Tailwind", ("tailwind.config",), ("tailwindcss",)),
    ("FRONTEND & MOBILE", "Flutter", ("pubspec.yaml",), ("flutter",)),
    ("FRONTEND & MOBILE", "JavaFX", (), ("javafx",)),
    ("FRONTEND & MOBILE", "Next.js", (), ("next",)),
    ("FRONTEND & MOBILE", "Vue", (), ("vue",)),
    ("FRONTEND & MOBILE", "Electron", (), ("electron",)),
    ("FRONTEND & MOBILE", "React Native", (), ("react-native",)),
    ("LANGUAGES", "JavaScript", (".js", ".jsx", ".mjs", ".cjs")),
    ("LANGUAGES", "TypeScript", (".ts", ".tsx", ".mts", ".cts")),
    ("LANGUAGES", "Java", (".java",)),
    ("LANGUAGES", "Python", (".py",)),
    ("LANGUAGES", "Dart", (".dart",)),
    ("LANGUAGES", "MQL5", (".mq5", ".mqh")),
    ("LANGUAGES", "Pine Script", (".pine",)),
    ("BACKEND & APIs", "Spring Boot", (), ("spring-boot",)),
    ("BACKEND & APIs", "JPA / Hibernate", (), ("hibernate", "jakarta.persistence", "javax.persistence")),
    ("BACKEND & APIs", "Node.js", ("package.json",)),
    ("BACKEND & APIs", "Express", (), ("express",)),
    ("BACKEND & APIs", "REST / OpenAPI", ("openapi.", "swagger."), ("openapi", "swagger")),
    ("BACKEND & APIs", "GraphQL", (".graphql", ".gql"), ("graphql",)),
    ("BACKEND & APIs", "Socket.IO", (), ("socket.io",)),
    ("BACKEND & APIs", "RabbitMQ", (), ("rabbitmq", "amqp")),
    ("CLOUD & DEVOPS", "GitHub Actions", (".github/workflows/",)),
    ("CLOUD & DEVOPS", "Docker", ("dockerfile", "docker-compose", "compose.yaml", "compose.yml")),
    ("CLOUD & DEVOPS", "AWS", (), ("boto3", "aws-sdk")),
    ("CLOUD & DEVOPS", "CloudFormation", ("cloudformation",)),
    ("CLOUD & DEVOPS", "Nginx", ("nginx.conf",)),
    ("CLOUD & DEVOPS", "AWS CDK", (), ("aws-cdk",)),
    ("DATA", "MongoDB", (), ("mongodb", "mongoose", "pymongo")),
    ("DATA", "PostgreSQL", (), ("postgresql", "psycopg", '"pg"')),
    ("DATA", "Firebase", (), ("firebase",)),
    ("DATA", "Redis", (), ("redis", "ioredis")),
    ("DATA", "Streamlit", (), ("streamlit",)),
    ("TESTING", "Jest", (), ("jest",)),
    ("TESTING", "JUnit", (), ("junit",)),
    ("TESTING", "Vitest", (), ("vitest",)),
    ("TESTING", "Playwright", (), ("playwright",)),
    ("TESTING", "axe", (), ("axe-core",)),
    ("TRADING", "MQL5", (".mq5", ".mqh")),
    ("TRADING", "Pine", (".pine",)),
    ("TRADING", "MT5 Python", (), ("metatrader5",)),
]
MANIFESTS = {
    "package.json", "requirements.txt", "pyproject.toml", "pom.xml",
    "build.gradle", "build.gradle.kts", "pubspec.yaml",
}
CATEGORIES = list(dict.fromkeys(item[0] for item in TECH))


class GitHubAPIError(RuntimeError):
    def __init__(self, status, message):
        self.status = status
        self.message = message
        detail = f": {message}" if message else ""
        super().__init__(f"GitHub API returned HTTP {status}{detail}")


def api_json(url):
    if not TOKEN:
        sys.exit("Set GITHUB_TOKEN (or GH_TOKEN) to call the GitHub API")
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "User-Agent": "stack-heatmap",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        try:
            message = json.loads(error.read()).get("message", "")
        except (json.JSONDecodeError, AttributeError):
            message = ""
        raise GitHubAPIError(error.code, message) from error


def owned_repositories():
    repositories = []
    page = 1
    while True:
        url = f"{API}/users/{urllib.parse.quote(LOGIN)}/repos?type=owner&per_page=100&page={page}"
        batch = api_json(url)
        repositories.extend(repo for repo in batch if not repo["fork"])
        if len(batch) < 100:
            return repositories
        page += 1


def repository_tree(repo):
    if not repo.get("default_branch"):
        return []
    owner = urllib.parse.quote(repo["owner"]["login"], safe="")
    name = urllib.parse.quote(repo["name"], safe="")
    branch = urllib.parse.quote(repo["default_branch"], safe="")
    try:
        tree = api_json(f"{API}/repos/{owner}/{name}/git/trees/{branch}?recursive=1")
    except GitHubAPIError as error:
        if error.status == 409 and error.message == "Git Repository is empty.":
            return []
        raise
    if tree.get("truncated"):
        raise RuntimeError("GitHub returned a truncated file tree; refusing to publish partial results")
    return tree["tree"]


def manifest_texts(repo, tree):
    owner = urllib.parse.quote(repo["owner"]["login"], safe="")
    name = urllib.parse.quote(repo["name"], safe="")
    candidates = [
        item for item in tree
        if item["type"] == "blob"
        and Path(item["path"]).name.lower() in MANIFESTS
        and item.get("size", 0) <= 200_000
    ]
    candidates.sort(key=lambda item: (item["path"].count("/"), item["path"]))
    # Bound API use while covering the common frontend, backend and mobile manifests.
    selected = []
    kinds = set()
    for item in candidates:
        filename = Path(item["path"]).name.lower()
        kind = (
            "javascript" if filename == "package.json"
            else "python" if filename in ("requirements.txt", "pyproject.toml")
            else "java" if filename in ("pom.xml", "build.gradle", "build.gradle.kts")
            else "flutter"
        )
        if kind in kinds:
            continue
        kinds.add(kind)
        selected.append(item)
        if len(selected) == 4:
            break

    texts = []
    for item in selected:
        blob = api_json(f"{API}/repos/{owner}/{name}/git/blobs/{item['sha']}")
        if blob.get("encoding") != "base64":
            continue
        texts.append(base64.b64decode(blob["content"]).decode("utf-8", errors="replace").lower())
    return texts


def detect_technologies(paths, manifest_text):
    normalized = [path.lower() for path in paths]
    path_text = "\n".join(normalized)
    found = set()
    for category, name, *markers in TECH:
        path_markers = markers[0]
        dependency_markers = markers[1] if len(markers) > 1 else ()
        path_match = any(
            any(path.endswith(marker) for path in normalized)
            if marker.startswith(".") and "/" not in marker
            else marker in path_text
            for marker in path_markers
        )
        if path_match:
            found.add((category, name))
        elif any(marker in manifest_text for marker in dependency_markers):
            found.add((category, name))
    return found


def scan_repositories(now):
    counts = {}
    repositories = owned_repositories()
    for index, repo in enumerate(repositories, 1):
        tree = repository_tree(repo)
        paths = [entry["path"] for entry in tree if entry["type"] == "blob"]
        text = "\n".join(manifest_texts(repo, tree))
        technologies = detect_technologies(paths, text)
        pushed_at = repo.get("pushed_at")
        pushed = (datetime.fromisoformat(pushed_at.replace("Z", "+00:00")) if pushed_at
                  else datetime.min.replace(tzinfo=timezone.utc))
        recently_active = pushed >= now - timedelta(days=90)
        active_this_year = pushed >= now - timedelta(days=365)
        for technology in technologies:
            item = counts.setdefault(
                technology, {"repos": 0, "recent": 0, "this_year": 0, "old": False}
            )
            item["repos"] += 1
            item["recent"] += int(recently_active)
            item["this_year"] += int(active_this_year)
            item["old"] |= not active_this_year
        print(f"Scanned {index}/{len(repositories)} repositories")
    return len(repositories), counts


def treemap(items, x, y, width, height):
    if len(items) == 1:
        return [(items[0], x, y, width, height)]
    total = sum(item[1]["repos"] for item in items)
    running = 0
    split = 1
    for index, item in enumerate(items[:-1], 1):
        running += item[1]["repos"]
        split = index
        if running * 2 >= total:
            break
    first, second = items[:split], items[split:]
    first_total = sum(item[1]["repos"] for item in first)
    ratio = first_total / total
    if width >= height:
        cut = width * ratio
        return (treemap(first, x, y, cut, height)
                + treemap(second, x + cut, y, width - cut, height))
    cut = height * ratio
    return (treemap(first, x, y, width, cut)
            + treemap(second, x, y + cut, width, height - cut))


def tile_color(item, theme):
    if item["recent"] == item["repos"]:
        return theme["recent"]
    if item["recent"] or item["this_year"]:
        return theme["active"]
    return theme["old"] if item["old"] else theme["idle"]


def render_svg(theme, repo_count, counts, now):
    bg = theme["bg"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Heatmap of the technologies used across my repositories">',
        f'<title>Stack heatmap: technologies used across {repo_count} repositories</title>',
        '<style>.live{animation:live 1.4s ease-in-out infinite}@keyframes live{50%{opacity:.25}}'
        '@media(prefers-reduced-motion:reduce){.live{animation:none}}</style>',
        f'<rect x="1" y="1" width="898" height="468" rx="12" fill="{bg}" stroke="{theme["border"]}"/>',
        f'<text x="14" y="28" style="font:800 15px {SANS};fill:{theme["text"]};letter-spacing:.04em">STACK HEATMAP</text>',
        '<circle class="live" cx="163" cy="23" r="4" fill="#F85149"/>',
        '<text x="172" y="27.5" style="font:700 10px Consolas, monospace;fill:#F85149">LIVE</text>',
        f'<text x="886" y="28" text-anchor="end" style="font:400 11.5px {MONO};fill:{theme["muted"]}">{repo_count} repos scanned · updated {now.day} {now.strftime("%b %Y")}</text>',
    ]
    # Use four category panels on the first row and three wider panels below.
    for row, categories in enumerate((CATEGORIES[:4], CATEGORIES[4:])):
        y = 42 + row * 197
        panel_width = (872 - 8 * (len(categories) - 1)) / len(categories)
        tile_y, tile_height = y + 23, 166
        for column, category in enumerate(categories):
            x = 14 + column * (panel_width + 8)
            title = escape(category)
            parts.append(f'<text x="{x + 2:.1f}" y="{y + 13}" style="font:700 10px {SANS};fill:{theme["text"]};letter-spacing:.04em">{title}</text>')
            items = [(name, counts[(category, name)]) for cat, name, *_ in TECH
                     if cat == category and counts.get((category, name), {}).get("repos", 0)]
            items.sort(key=lambda item: (-item[1]["repos"], item[0]))
            for (name, stats), tx, ty, tw, th in treemap(items, x, tile_y, panel_width, tile_height) if items else []:
                color = tile_color(stats, theme)
                label_size = max(8, min(16, tw / max(len(name) * 0.62, 1)))
                parts.append(
                    f'<g><title>{escape(name)}: {stats["repos"]} repos, {stats["recent"]} active in the last 90 days</title>'
                    f'<rect x="{tx + 1:.1f}" y="{ty + 1:.1f}" width="{max(tw - 2, 1):.1f}" height="{max(th - 2, 1):.1f}" rx="3" fill="{color}"/>'
                )
                if tw >= 34 and th >= 21:
                    parts.append(
                        f'<text x="{tx + tw / 2:.1f}" y="{ty + th / 2 + 3:.1f}" text-anchor="middle" '
                        f'textLength="{max(tw - 8, 1):.1f}" lengthAdjust="spacingAndGlyphs" '
                        f'style="font:700 {label_size:.1f}px {SANS};fill:#FFFFFF">{escape(name)}</text>'
                    )
                if tw >= 58 and th >= 39:
                    parts.append(
                        f'<text x="{tx + tw / 2:.1f}" y="{ty + th - 8:.1f}" text-anchor="middle" '
                        f'style="font:500 8px {MONO};fill:#FFFFFF">{stats["repos"]} repos · ▲{stats["recent"]}</text>'
                    )
                parts.append('</g>')
    legend_y = 449
    for index, (label, color_key) in enumerate((
        ("active in last 90 days", "recent"),
        ("active in last year", "active"),
        ("over a year", "old"),
        ("no recent activity", "idle"),
    )):
        x = 12 + index * 204
        parts.append(f'<rect x="{x}" y="{legend_y}" width="12" height="12" rx="2" fill="{theme[color_key]}"/>')
        parts.append(f'<text x="{x + 18}" y="{legend_y + 10}" style="font:500 9px {MONO};fill:{theme["muted"]}">{label}</text>')
    parts.append(
        f'<text x="888" y="466" text-anchor="end" style="font:400 8px {MONO};fill:{theme["muted"]}">larger tiles = more repositories · ▲ = recently active</text>'
        '</svg>'
    )
    return "\n".join(parts)


def main():
    now = datetime.now(timezone.utc)
    repo_count, counts = scan_repositories(now)
    OUT.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        (OUT / f"stack-heatmap-{name}.svg").write_text(
            render_svg(theme, repo_count, counts, now), encoding="utf-8"
        )
    print(f"Scanned {repo_count} repositories; wrote assets/stack-heatmap-*.svg")


if __name__ == "__main__":
    main()
