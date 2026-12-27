"""Build site/catalog.json from GitHub. Only repos with a ready build or a live site are listed."""
import datetime as dt
import json
import os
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
    created = dt.datetime.fromisoformat(repo["created_at"].replace("Z", "+00:00"))
    age = max((now - created).days, 7)
    return {
        "id": repo["full_name"], "name": repo["name"], "author": repo["owner"]["login"],
        "icon": repo["owner"]["avatar_url"], "description": repo.get("description") or "",
        "stars": repo["stargazers_count"], "trend": round(repo["stargazers_count"] / age, 2),
        "language": repo.get("language"), "license": (repo.get("license") or {}).get("spdx_id"),
        "updated": repo["pushed_at"], "repo": repo["html_url"], "web": web, "downloads": downloads,
    }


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
    for repo in candidates(config):
        release = None
        try:
            release = get(f"/repos/{repo['full_name']}/releases/latest")
        except urllib.error.HTTPError as e:
            if e.code != 404:  # anything else (rate limit, outage) must fail the build
                raise
        app = to_app(repo, release, now)
        if app:
            apps.append(app)
    if not apps:
        sys.exit("no apps found; keeping the previous deployment")
    with open(os.path.join(ROOT, "site", "catalog.json"), "w") as f:
        json.dump({"generated": now.isoformat(), "apps": apps}, f)
    print(f"{len(apps)} apps written")


if __name__ == "__main__":
    main()
