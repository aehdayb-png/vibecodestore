"""Build site/catalog.json from GitHub. Only repos with a ready build or a live site are listed."""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.github.com"
TOPICS = ["vibe-coding", "vibecoding", "vibe-coded", "vibecoded", "built-with-ai", "ai-generated"]
MAX_CANDIDATES = 600  # Actions token allows 1000 requests/hour
PLATFORMS = {".exe": "Windows", ".msi": "Windows", ".apk": "Android", ".dmg": "macOS",
             ".appimage": "Linux", ".deb": "Linux", ".rpm": "Linux"}
ZIP_HINTS = {"windows": "Windows", "win64": "Windows", "win32": "Windows",
             "macos": "macOS", "darwin": "macOS", "linux": "Linux"}

# Order matters for ties: specific categories come before broad ones (developer tools, AI).
CATEGORIES = {
    "Games": "game games gaming puzzle arcade rpg chess emulator",
    "Music & Audio": "music audio song songs spotify podcast synth midi mp3 sound voice tts",
    "Video & Photo": "video videos photo photos image images camera youtube screenshot wallpaper gif drawing",
    "Network & Security": "network networking vpn proxy dns wifi firewall security privacy password encryption ssh",
    "System & OS": "os operating-system kernel linux-distro system driver disk backup cleaner launcher file-manager monitor",
    "Productivity": "productivity todo notes note calendar task tasks habit pomodoro planner email clipboard markdown",
    "Education": "education learn learning study flashcards course quiz language-learning",
    "Finance": "finance budget expense invoice trading stock stocks crypto accounting",
    "Health & Fitness": "health fitness workout diet sleep meditation nutrition",
    "Developer Tools": "developer devtools cli sdk api ide terminal git database framework library mcp code",
    "AI & Chat": "ai llm chatbot chat agent agents gpt claude gemini",
}
# Discovery topics say how a repo was made, not what it does.
IGNORED = re.compile(r"(vibe[- ]?cod\w*|built[- ]with[- ]\w+|ai[- ]generated|claude[- ]code)")


def category_of(repo):
    def words(text):
        text = IGNORED.sub(" ", text.lower())
        return set(re.findall(r"[a-z0-9-]+", text)) | set(re.findall(r"[a-z0-9]+", text))

    topics = words(" ".join(repo.get("topics") or []))
    prose = words(f"{repo.get('name') or ''} {repo.get('description') or ''}")
    scores = {}
    for category, keywords in CATEGORIES.items():
        keys = set(keywords.split())
        scores[category] = 2 * len(keys & topics) + len(keys & prose)
    best = max(scores, key=scores.get)
    return best if scores[best] else "Other"


def get(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "vibecodestore"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(API + path, headers=headers), timeout=30) as r:
        return json.load(r)


def platform_of(filename):
    name = filename.lower()
    for ext, platform in PLATFORMS.items():
        if name.endswith(ext):
            return platform
    if name.endswith((".zip", ".tar.gz", ".7z")):
        for hint, platform in ZIP_HINTS.items():
            if hint in name:
                return platform
    return None


def downloads_from(release):
    found = []
    for a in (release or {}).get("assets", []):
        platform = platform_of(a["name"])
        if platform:
            found.append({"platform": platform, "name": a["name"], "size": a["size"],
                          "url": a["browser_download_url"], "count": a["download_count"]})
    return found


def web_url(repo):
    url = (repo.get("homepage") or "").strip()
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    # A homepage pointing back to GitHub or a video/social page is not a runnable app.
    skip = ("github.com", "youtube.com", "youtu.be", "x.com", "twitter.com", "discord.gg", "npmjs.com")
    if parsed.scheme != "https" or not host or any(host == s or host.endswith("." + s) for s in skip):
        return None
    return url


def to_app(repo, release, now):
    downloads = downloads_from(release)
    web = web_url(repo)
    if not downloads and not web:
        return None
    return {
        "id": repo["full_name"], "name": repo["name"], "author": repo["owner"]["login"],
        "icon": repo["owner"]["avatar_url"], "description": repo.get("description") or "",
        "stars": repo["stargazers_count"], "trend": None,
        "category": category_of(repo), "language": repo.get("language"), "license": (repo.get("license") or {}).get("spdx_id"),
        "updated": repo["pushed_at"], "repo": repo["html_url"], "web": web, "downloads": downloads,
    }


def add_trend(app, previous, now):
    """Stars gained per day over the last week. Needs history from earlier runs."""
    today = now.date()
    history = [[day, stars] for day, stars in (previous or {}).get("history", [])
               if 0 < (today - dt.date.fromisoformat(day)).days <= 7]
    if history:
        day, stars = min(history)
        app["trend"] = round((app["stars"] - stars) / (today - dt.date.fromisoformat(day)).days, 2)
    else:
        app["trend"] = None
    app["history"] = history + [[today.isoformat(), app["stars"]]]


def previous_apps():
    url = os.environ.get("PREVIOUS_CATALOG_URL")
    if not url:
        return {}
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return {a["id"]: a for a in json.load(r)["apps"]}
    except (OSError, ValueError, KeyError) as e:  # first run has nothing published yet
        print(f"no previous catalog: {e}", file=sys.stderr)
        return {}


def candidates(config):
    repos = {}
    for full_name in config.get("include", []):
        try:
            repos[full_name.lower()] = get("/repos/" + full_name)
        except urllib.error.HTTPError as e:
            print(f"skip {full_name}: HTTP {e.code}", file=sys.stderr)
    for topic in TOPICS:
        for sort in ("stars", "updated"):
            query = urllib.parse.quote(f"topic:{topic} archived:false fork:false stars:>=5")
            for repo in get(f"/search/repositories?q={query}&sort={sort}&per_page=100")["items"]:
                repos.setdefault(repo["full_name"].lower(), repo)
            time.sleep(2.5)  # search limit: 30/minute
    blocked = {n.lower() for n in config.get("exclude", [])}
    keep = [r for k, r in repos.items() if k not in blocked]
    keep.sort(key=lambda r: r["stargazers_count"], reverse=True)
    return keep[:MAX_CANDIDATES]


def main():
    with open(os.path.join(ROOT, "curated.json")) as f:
        config = json.load(f)
    now = dt.datetime.now(dt.timezone.utc)
    apps = []
    overrides = {k.lower(): v for k, v in config.get("categories", {}).items()}
    previous = previous_apps()
    for repo in candidates(config):
        release = None
        try:
            release = get(f"/repos/{repo['full_name']}/releases/latest")
        except urllib.error.HTTPError as e:
            if e.code != 404:  # anything else (rate limit, outage) must fail the build
                raise
        app = to_app(repo, release, now)
        if app:
            app["category"] = overrides.get(app["id"].lower(), app["category"])
            add_trend(app, previous.get(app["id"]), now)
            apps.append(app)
    if not apps:
        sys.exit("no apps found; keeping the previous deployment")
    with open(os.path.join(ROOT, "site", "catalog.json"), "w") as f:
        json.dump({"generated": now.isoformat(), "apps": apps}, f)
    print(f"{len(apps)} apps written")


if __name__ == "__main__":
    main()
