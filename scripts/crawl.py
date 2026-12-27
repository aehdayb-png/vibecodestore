"""Build site/catalog.json: GitHub trending repos plus vibecoded ones, with direct download links."""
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
MAX_VIBE = 250  # with ~200 trending repos this stays under the Actions limit of 1000 requests/hour
TRENDING_LANGUAGES = ["", "python", "typescript", "javascript", "rust", "go"]
AI_WORDS = re.compile(r"\b(ai|a\.i\.|llms?|agents?|agentic|gpt|claude|gemini|openai|anthropic|chatbot|mcp|rag|"
                      r"diffusion|machine[- ]learning|deep[- ]learning|neural|text[- ]to[- ]\w+)\b", re.I)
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


def is_ai(repo):
    text = " ".join([repo.get("name") or "", repo.get("description") or "", *(repo.get("topics") or [])])
    return bool(AI_WORDS.search(text.replace("-", " ").replace("_", " ")))


def parse_trending(html):
    """Return {owner/name: stars gained} from a github.com/trending page."""
    found = {}
    for article in re.findall(r"<article\b.*?</article>", html, re.S):
        name = re.search(r'<h2\b.*?href="/([\w.-]+/[\w.-]+)"', article, re.S)
        gained = re.search(r"([\d,]+)\s+stars\s+(?:today|this week)", article)
        if name:
            found[name.group(1)] = int(gained.group(1).replace(",", "")) if gained else 0
    return found


def trending():
    """{owner/name: {"today": n, "week": n}}. A failed page is skipped, not fatal."""
    result = {}
    for since, key in (("daily", "today"), ("weekly", "week")):
        for language in TRENDING_LANGUAGES:
            url = f"https://github.com/trending/{language}?since={since}"
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "vibecodestore"})
                with urllib.request.urlopen(request, timeout=30) as r:
                    page = parse_trending(r.read().decode("utf-8", "replace"))
            except OSError as e:
                print(f"trending page failed ({url}): {e}", file=sys.stderr)
                continue
            for full_name, gained in page.items():
                result.setdefault(full_name, {})[key] = gained
            time.sleep(1)
    return result


def web_url(repo):
    url = (repo.get("homepage") or "").strip()
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    # A homepage pointing back to GitHub or a video/social page is not a runnable app.
    skip = ("github.com", "youtube.com", "youtu.be", "x.com", "twitter.com", "discord.gg", "npmjs.com")
    if parsed.scheme != "https" or not host or any(host == s or host.endswith("." + s) for s in skip):
        return None
    return url


def to_app(repo, release, gained=None, vibe=False):
    downloads = downloads_from(release)
    web = web_url(repo)
    return {
        "id": repo["full_name"], "name": repo["name"], "author": repo["owner"]["login"],
        "icon": repo["owner"]["avatar_url"], "description": repo.get("description") or "",
        "stars": repo["stargazers_count"], "today": (gained or {}).get("today"), "week": (gained or {}).get("week"),
        "trending": gained is not None, "ai": is_ai(repo), "vibe": vibe,
        "source": repo["html_url"] + "/archive/HEAD.zip",
        "category": category_of(repo), "language": repo.get("language"), "license": (repo.get("license") or {}).get("spdx_id"),
        "updated": repo["pushed_at"], "repo": repo["html_url"], "web": web, "downloads": downloads,
    }


def recent_popular(now):
    """Backup when the trending pages cannot be read: popular repos created in the last 30 days."""
    since = (now - dt.timedelta(days=30)).date()
    query = urllib.parse.quote(f"created:>{since} stars:>100 archived:false fork:false")
    return get(f"/search/repositories?q={query}&sort=stars&per_page=100")["items"]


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
    return keep[:MAX_VIBE]


def main():
    with open(os.path.join(ROOT, "curated.json")) as f:
        config = json.load(f)
    now = dt.datetime.now(dt.timezone.utc)
    blocked = {n.lower() for n in config.get("exclude", [])}
    overrides = {k.lower(): v for k, v in config.get("categories", {}).items()}
    vibe = {r["full_name"].lower(): r for r in candidates(config)}
    hot = {k.lower(): (k, v) for k, v in trending().items() if k.lower() not in blocked}
    repos, gains, backup = dict(vibe), {}, not hot
    if backup:
        print("WARNING: no trending data, using recently created popular repos", file=sys.stderr)
        for r in recent_popular(now):
            key = r["full_name"].lower()
            if key not in blocked:
                repos[key], gains[key] = r, {}
    for key, (full_name, gained) in hot.items():
        try:
            repos[key] = repos.get(key) or get("/repos/" + full_name)
            gains[key] = gained
        except urllib.error.HTTPError as e:
            if e.code not in (404, 451):
                raise
    apps = []
    for key, repo in repos.items():
        release = None
        try:
            release = get(f"/repos/{repo['full_name']}/releases/latest")
        except urllib.error.HTTPError as e:
            if e.code != 404:  # anything else (rate limit, outage) must fail the build
                raise
        app = to_app(repo, release, gains.get(key), key in vibe)
        app["category"] = overrides.get(key, app["category"])
        apps.append(app)
    if not apps:
        sys.exit("no apps found; keeping the previous deployment")
    with open(os.path.join(ROOT, "site", "catalog.json"), "w") as f:
        json.dump({"generated": now.isoformat(), "backup": backup, "apps": apps}, f)
    print(f"{len(apps)} apps written, {len(gains)} trending")


if __name__ == "__main__":
    main()
