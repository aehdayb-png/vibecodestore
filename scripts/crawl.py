"""Build site/catalog.json: GitHub trending and socially shared repos, with direct download links."""
import base64
import datetime as dt
import http.client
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
TRENDING_LANGUAGES = ["", "python", "typescript", "javascript", "rust", "go", "c++", "c%23", "java", "kotlin", "swift"]
NEW_PER_RUN = 300
CALL_BUDGET = 900  # the Actions token allows 1000 API calls per hour
MAX_CATALOG = 3000  # keeps the file the visitor downloads to a few MB
PLATFORMS = {".exe": "Windows", ".msi": "Windows", ".apk": "Android", ".dmg": "macOS",
             ".appimage": "Linux", ".deb": "Linux", ".rpm": "Linux"}
ZIP_HINTS = {"windows": "Windows", "win64": "Windows", "win32": "Windows",
             "macos": "macOS", "darwin": "macOS", "linux": "Linux"}

# Order matters for ties: specific categories come before broad ones (developer tools, AI).
CATEGORIES = {
    "Games": "game games gaming puzzle arcade rpg chess emulator",
    "Music & Audio": "music audio song songs spotify podcast synth midi mp3 sound voice tts speech transcription",
    "Video & Photo": "video videos photo photos image images camera youtube screenshot wallpaper gif drawing",
    "Network & Security": "network networking vpn proxy dns wifi firewall security privacy password encryption ssh pentest penetration hacking",
    "Browsers": "browser browsers web-browser chromium",
    "System & OS": "os operating-system kernel linux-distro system driver disk backup cleaner launcher file-manager monitor coreutils",
    "Productivity": "productivity todo notes note calendar task tasks habit pomodoro planner email clipboard markdown",
    "Education": "education learn learning study flashcards course quiz language-learning",
    "Finance": "finance budget expense invoice trading stock stocks crypto accounting",
    "Health & Fitness": "health fitness workout diet sleep meditation nutrition",
    "Developer Tools": "developer devtools cli sdk api ide terminal git database framework library mcp code kubernetes docker container compiler sdk simulation deployment",
    "AI & Chat": "ai llm llms chatbot chat agent agents gpt claude gemini machine-learning deep-learning",
}
# Looser hints, used only when nothing above matched, to keep "Other" small.
FALLBACK = {
    "AI & Chat": "model models inference huggingface embedding embeddings prompt prompts skill skills",
    "Developer Tools": "react vue svelte angular typescript javascript python rust golang web frontend backend server engine "
                       "build builds runtime action actions automation testing debugger programming software package",
}
# Discovery topics say how a repo was made, not what it does.
IGNORED = re.compile(r"(vibe[- ]?cod\w*|built[- ]with[- ]\w+|ai[- ]generated|claude[- ]code)")


def category_of(repo):
    def words(text):
        text = IGNORED.sub(" ", text.lower())
        # "deep learning" is AI rather than education; a "design system" is not an operating system.
        text = re.sub(r"\b(machine|deep|reinforcement)[- ]learning\b", r"\1-learning", text)
        text = re.sub(r"\bdesign[- ]systems?\b", "library", text)
        # "runs in your browser" does not make something a browser.
        text = re.sub(r"\b(in (the|a|your) browser|browser[- ](automation|extension|based))\b", " ", text)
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
    if scores[best]:
        return best
    for category, keywords in FALLBACK.items():
        if set(keywords.split()) & (topics | prose):
            return category
    return "Other"


CALLS = {"n": 0}


def get(path):
    CALLS["n"] += 1
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "vibecodestore"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, headers=headers), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError:
            raise  # a real answer from GitHub; callers handle it
        except (OSError, http.client.HTTPException):  # dropped connection or timeout
            if attempt == 3:
                raise
            time.sleep(5 * attempt)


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
            digest = a.get("digest") or ""
            if re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                found[-1]["sha256"] = digest[7:]
    return found


def parse_trending(html):
    """Return {owner/name: stars gained} from a github.com/trending page."""
    found = {}
    for article in re.findall(r"<article\b.*?</article>", html, re.S):
        name = re.search(r'<h2\b.*?href="/([\w.-]+/[\w.-]+)"', article, re.S)
        gained = re.search(r"([\d,]+)\s+stars\s+(?:today|this week|this month)", article)
        if name:
            found[name.group(1)] = int(gained.group(1).replace(",", "")) if gained else 0
    return found


def trending():
    """{owner/name: {"today": n, "week": n}}. A failed page is skipped, not fatal."""
    result = {}
    for since, key in (("daily", "today"), ("weekly", "week"), ("monthly", "month")):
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


def repo_from_url(url):
    """owner/name for a link to a repository front page, else None (issues, files, gists, ...)."""
    match = re.fullmatch(r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?(?:[?#].*)?", url or "")
    if not match or match.group(1).lower() in ("sponsors", "features", "about", "topics", "orgs", "apps", "marketplace", "collections"):
        return None
    return f"{match.group(1)}/{match.group(2)}"


def fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "vibecodestore"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return json.load(r)


def social(now):
    """{key: (owner/name, buzz)} for repos people shared this week. A failing source is skipped."""
    found = {}

    def add(url, source, points, discussion):
        name = repo_from_url(url)
        if name and points > (found.get(name.lower(), (None, {"points": -1}))[1]["points"]):
            found[name.lower()] = (name, {"source": source, "points": points, "url": discussion})

    week_ago = int((now - dt.timedelta(days=7)).timestamp())
    try:
        query = urllib.parse.urlencode({"tags": "story", "query": "github.com", "restrictSearchableAttributes": "url",
                                        "numericFilters": f"created_at_i>{week_ago},points>20", "hitsPerPage": 200})
        for hit in fetch_json("https://hn.algolia.com/api/v1/search?" + query)["hits"]:
            add(hit.get("url"), "Hacker News", hit.get("points") or 0, f"https://news.ycombinator.com/item?id={hit['objectID']}")
    except (OSError, ValueError, KeyError) as e:
        print(f"Hacker News failed: {e}", file=sys.stderr)
    hn = len(found)
    try:
        for page in ("hottest", "newest"):
            for story in fetch_json(f"https://lobste.rs/{page}.json"):
                add(story.get("url"), "Lobsters", story.get("score") or 0, story["comments_url"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"Lobsters failed: {e}", file=sys.stderr)
    print(f"social: {hn} repos from Hacker News, {len(found) - hn} more from Lobsters")
    return found


def previous_apps():
    """The published catalog, which new apps are stacked on. Any failure to read it stops the build."""
    url = os.environ.get("PREVIOUS_CATALOG_URL")
    if not url:
        return {}
    # No "start empty" on errors (a 404 during a domain move would wipe everything collected so far).
    return {a["id"].lower(): a for a in fetch_json(url)["apps"]}


def popular(now, known, wanted):
    """Popular, recently active repos not listed yet, walking down the star ranking."""
    since = (now - dt.timedelta(days=90)).date()
    found, ceiling = {}, None
    while len(found) < wanted:
        stars = f"100..{ceiling}" if ceiling else ">=100"
        query = urllib.parse.quote(f"stars:{stars} pushed:>{since} archived:false fork:false")
        for page in range(1, 11):  # search returns at most 1000 results per query
            items = get(f"/search/repositories?q={query}&sort=stars&per_page=100&page={page}")["items"]
            time.sleep(2.5)  # search limit: 30 per minute
            for repo in items:
                key = repo["full_name"].lower()
                if key not in known and len(found) < wanted:
                    found[key] = repo
            if len(found) >= wanted or len(items) < 100:
                break
        if not items or len(items) < 100 or items[-1]["stargazers_count"] == ceiling:
            break
        ceiling = items[-1]["stargazers_count"]
    return found


def trim(apps):
    """Over the limit, drop apps that are no longer trending or shared, oldest additions first."""
    keep = sorted(apps, key=lambda a: a.get("added") or "", reverse=True)
    keep.sort(key=lambda a: not any(a.get(k) is not None for k in ("today", "week", "month", "social")))
    return keep[:MAX_CATALOG]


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
    except (OSError, http.client.HTTPException, KeyError, TypeError, ValueError) as e:
        print(f"no screenshot for {full_name}: {e}", file=sys.stderr)  # optional, never fails the build
        return None


def to_app(repo, release, gained=None):
    downloads = downloads_from(release)
    web = web_url(repo)
    return {
        "id": repo["full_name"], "name": repo["name"], "author": repo["owner"]["login"],
        "icon": repo["owner"]["avatar_url"], "description": repo.get("description") or "",
        "stars": repo["stargazers_count"], "today": (gained or {}).get("today"), "week": (gained or {}).get("week"), "month": (gained or {}).get("month"),
        "source": repo["html_url"] + "/archive/HEAD.zip",
        "category": category_of(repo), "language": repo.get("language"), "license": (repo.get("license") or {}).get("spdx_id"),
        "updated": repo["pushed_at"], "created": repo.get("created_at"), "repo": repo["html_url"], "web": web, "downloads": downloads,
        "release": ({"tag": release.get("tag_name"), "name": release.get("name") or release.get("tag_name"),
                     "published": release.get("published_at"), "url": release.get("html_url")}
                    if release and release.get("tag_name") else None),
    }


def fetch_app(full_name, repo, old):
    """Current details for one repo, or None if it no longer exists."""
    try:
        repo = repo or get("/repos/" + full_name)
    except urllib.error.HTTPError as e:
        if e.code in (404, 451):
            return None
        raise
    release = None
    try:
        release = get(f"/repos/{repo['full_name']}/releases/latest")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    app = to_app(repo, release)
    same = old and "shot" in old and old.get("updated") == app["updated"]
    app["shot"] = old["shot"] if same else screenshot(repo["full_name"])
    return app


def main():
    with open(os.path.join(ROOT, "curated.json")) as f:
        config = json.load(f)
    now = dt.datetime.now(dt.timezone.utc)
    stamp = now.isoformat()
    blocked = {n.lower() for n in config.get("exclude", [])}
    overrides = {k.lower(): v for k, v in config.get("categories", {}).items()}
    catalog = {k: v for k, v in previous_apps().items() if k not in blocked}
    hot = {k.lower(): (k, v) for k, v in trending().items() if k.lower() not in blocked}
    backup = not hot
    for full_name in config.get("include", []):
        hot.setdefault(full_name.lower(), (full_name, {}))
    buzz = {k: v for k, v in social(now).items() if k not in blocked}
    names = {**{k: v[0] for k, v in buzz.items()}, **{k: v[0] for k, v in hot.items()}}
    added = updated = 0
    try:
        # New apps first: trending, then shared, then popular ones to fill the batch.
        fresh = [k for k in dict.fromkeys([*hot, *buzz]) if k not in catalog][:NEW_PER_RUN]
        queue = [(k, names[k], None) for k in fresh]
        if len(queue) < NEW_PER_RUN:
            try:
                more = popular(now, set(catalog) | set(fresh) | blocked, NEW_PER_RUN - len(queue))
                queue += [(k, r["full_name"], r) for k, r in more.items()]
            except (OSError, http.client.HTTPException) as e:  # still add the trending ones
                print(f"popular search failed: {e}", file=sys.stderr)
        # Then refresh listed apps with whatever budget is left, trending and longest unchecked first.
        stale = sorted(catalog, key=lambda k: (k not in names, catalog[k].get("checked") or ""))
        queue += [(k, catalog[k]["id"], None) for k in stale]
        for key, full_name, repo in queue:
            if CALLS["n"] >= CALL_BUDGET:
                break
            old = catalog.get(key)
            try:
                app = fetch_app(full_name, repo, old)
            except urllib.error.HTTPError:
                raise
            except (OSError, http.client.HTTPException) as e:  # skip one repo, not the whole update
                print(f"skip {full_name}: {e}", file=sys.stderr)
                continue
            if app is None:
                catalog.pop(key, None)
                continue
            app["added"], app["checked"] = (old or {}).get("added") or stamp, stamp
            catalog[key] = app
            added, updated = added + (not old), updated + bool(old)
    except urllib.error.HTTPError as e:
        if e.code not in (403, 429) or not catalog:
            raise
        print(f"rate limited, keeping what we have: HTTP {e.code}", file=sys.stderr)
    # Trending and social numbers only describe this run, so reset them on every app.
    for key, app in catalog.items():
        gained = hot.get(key, (None, {}))[1]
        for period in ("today", "week", "month"):
            app[period] = gained.get(period)
        app["buzz"] = buzz.get(key, (None, None))[1]
        app["social"] = app["buzz"]["points"] if app["buzz"] else None
        app["category"] = overrides.get(key, app["category"])
        app.setdefault("added", "")
    apps = trim(catalog.values())
    if not apps:
        sys.exit("no apps found; keeping the previous deployment")
    with open(os.path.join(ROOT, "site", "catalog.json"), "w") as f:
        json.dump({"generated": stamp, "backup": backup, "apps": apps}, f)
    print(f"{len(apps)} apps written: {added} new, {updated} refreshed, {CALLS['n']} API calls")


if __name__ == "__main__":
    main()
