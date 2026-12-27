"""Build site/catalog.json: GitHub trending repos, with direct download links."""
import base64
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
TRENDING_LANGUAGES = ["", "python", "typescript", "javascript", "rust", "go"]
PLATFORMS = {".exe": "Windows", ".msi": "Windows", ".apk": "Android", ".dmg": "macOS",
             ".appimage": "Linux", ".deb": "Linux", ".rpm": "Linux"}
ZIP_HINTS = {"windows": "Windows", "win64": "Windows", "win32": "Windows",
             "macos": "macOS", "darwin": "macOS", "linux": "Linux"}

# Order matters for ties: specific categories come before broad ones (developer tools, AI).
CATEGORIES = {
    "Games": "game games gaming puzzle arcade rpg chess emulator",
    "Music & Audio": "music audio song songs spotify podcast synth midi mp3 sound voice tts speech transcription",
    "Video & Photo": "video videos photo photos image images camera youtube screenshot wallpaper gif drawing",
    "Network & Security": "network networking vpn proxy dns wifi firewall security privacy password encryption ssh",
    "System & OS": "os operating-system kernel linux-distro system driver disk backup cleaner launcher file-manager monitor coreutils",
    "Productivity": "productivity todo notes note calendar task tasks habit pomodoro planner email clipboard markdown",
    "Education": "education learn learning study flashcards course quiz language-learning",
    "Finance": "finance budget expense invoice trading stock stocks crypto accounting",
    "Health & Fitness": "health fitness workout diet sleep meditation nutrition",
    "Developer Tools": "developer devtools cli sdk api ide terminal git database framework library mcp code kubernetes docker container compiler sdk simulation deployment",
    "AI & Chat": "ai llm llms chatbot chat agent agents gpt claude gemini machine-learning deep-learning",
}
# Discovery topics say how a repo was made, not what it does.
IGNORED = re.compile(r"(vibe[- ]?cod\w*|built[- ]with[- ]\w+|ai[- ]generated|claude[- ]code)")


def category_of(repo):
    def words(text):
        text = IGNORED.sub(" ", text.lower())
        # "deep learning" is AI rather than education; a "design system" is not an operating system.
        text = re.sub(r"\b(machine|deep|reinforcement)[- ]learning\b", r"\1-learning", text)
        text = re.sub(r"\bdesign[- ]systems?\b", "library", text)
        whole = set(re.findall(r"[a-z0-9-]+", text))
        parts = set(re.findall(r"[a-z0-9]+", re.sub(r"\b\w+-learning\b", " ", text)))
        return whole | parts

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


def screenshot_from(markdown, base_url):
    """Pick a likely screenshot from a README: skip badges and logos, prefer names that say so."""
    found = re.findall(r'!\[([^\]]*)\]\(\s*<?([^)\s>]+)|<img\b([^>]*?)\bsrc=["\']([^"\']+)', markdown, re.I)
    best = None
    for md_alt, md_url, attrs, html_url in found:
        url = urllib.parse.urljoin(base_url, md_url or html_url)
        url = re.sub(r"^https://github\.com/([^/]+/[^/]+)/blob/", r"https://github.com/\1/raw/", url)
        label = f"{md_alt} {attrs} {url}".lower()
        path = urllib.parse.urlparse(url).path.lower()
        image = path.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")) or "/user-attachments/assets/" in path
        if not url.startswith("https://") or not image:
            continue
        if re.search(r"badge|shields\.io|logo|icon|sponsor|avatar|contrib|star-history|banner|qrcode|wechat-group|trendshift", label):
            continue
        if re.search(r"screenshot|screen-shot|demo|preview|interface|dashboard", label):
            return url
        best = best or url
    return best


def screenshot(full_name):
    try:
        readme = get(f"/repos/{full_name}/readme")
        text = base64.b64decode(readme["content"]).decode("utf-8", "replace")
        return screenshot_from(text, readme["download_url"])
    except (urllib.error.URLError, KeyError, TypeError, ValueError) as e:
        print(f"no screenshot for {full_name}: {e}", file=sys.stderr)  # optional, never fails the build
        return None


def to_app(repo, release, gained=None):
    downloads = downloads_from(release)
    web = web_url(repo)
    return {
        "id": repo["full_name"], "name": repo["name"], "author": repo["owner"]["login"],
        "icon": repo["owner"]["avatar_url"], "description": repo.get("description") or "",
        "stars": repo["stargazers_count"], "today": (gained or {}).get("today"), "week": (gained or {}).get("week"),
        "source": repo["html_url"] + "/archive/HEAD.zip",
        "category": category_of(repo), "language": repo.get("language"), "license": (repo.get("license") or {}).get("spdx_id"),
        "updated": repo["pushed_at"], "repo": repo["html_url"], "web": web, "downloads": downloads,
    }


def recent_popular(now):
    """Backup when the trending pages cannot be read: popular repos created in the last 30 days."""
    since = (now - dt.timedelta(days=30)).date()
    query = urllib.parse.quote(f"created:>{since} stars:>100 archived:false fork:false")
    return get(f"/search/repositories?q={query}&sort=stars&per_page=100")["items"]


def main():
    with open(os.path.join(ROOT, "curated.json")) as f:
        config = json.load(f)
    now = dt.datetime.now(dt.timezone.utc)
    blocked = {n.lower() for n in config.get("exclude", [])}
    overrides = {k.lower(): v for k, v in config.get("categories", {}).items()}
    hot = {k.lower(): (k, v) for k, v in trending().items() if k.lower() not in blocked}
    repos, gains, backup = {}, {}, not hot
    if backup:
        print("WARNING: no trending data, using recently created popular repos", file=sys.stderr)
        for r in recent_popular(now):
            key = r["full_name"].lower()
            if key not in blocked:
                repos[key], gains[key] = r, {}
    for full_name in config.get("include", []):
        hot.setdefault(full_name.lower(), (full_name, {}))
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
        app = to_app(repo, release, gains.get(key))
        app["category"] = overrides.get(key, app["category"])
        app["shot"] = screenshot(repo["full_name"])
        apps.append(app)
    if not apps:
        sys.exit("no apps found; keeping the previous deployment")
    with open(os.path.join(ROOT, "site", "catalog.json"), "w") as f:
        json.dump({"generated": now.isoformat(), "backup": backup, "apps": apps}, f)
    print(f"{len(apps)} apps written, {len(gains)} trending")


if __name__ == "__main__":
    main()
