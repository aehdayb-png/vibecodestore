"""Write one plain HTML page per app, plus sitemap.xml and robots.txt, so search engines can find them."""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_URL = "https://vibecodestore.net"


def path_of(app_id):
    """app/owner/name/ for a safe GitHub id, else None."""
    parts = app_id.lower().split("/")
    if len(parts) != 2 or not all(re.fullmatch(r"[a-z0-9_.-]+", p) and p not in (".", "..") for p in parts):
        return None
    return f"app/{parts[0]}/{parts[1]}/"


def link(url, text, cls=""):
    if not str(url or "").startswith("https://"):
        return ""
    return f'<a class="{cls}" href="{html.escape(url)}" rel="nofollow noopener">{html.escape(text)}</a>'


def page(app):
    e = html.escape
    url = f"{SITE_URL}/{path_of(app['id'])}"
    platforms = ", ".join(sorted({d["platform"] for d in app.get("downloads", [])}))
    title = f"Download {app['name']}" + (f" for {platforms}" if platforms else " source code")
    summary = (app.get("description") or f"{app['name']} by {app['author']} on GitHub.")[:300]
    files = "".join(
        link(d["url"], f"{d['platform']}: {d['name']}", "btn alt")
        + (f'<p class="meta">SHA-256: <code>{e(d["sha256"])}</code></p>'
           if re.fullmatch(r"[a-fA-F0-9]{64}", str(d.get("sha256") or "")) else "")
        for d in app.get("downloads", [])
    )
    release = app.get("release") or {}
    release_info = ""
    if release.get("tag"):
        release_label = release.get("name") or release["tag"]
        release_link = link(release.get("url"), release_label)
        release_info = f'<p class="meta">Latest release: {release_link or e(release_label)}'
        if release.get("published"):
            release_info += f' · Published {e(release["published"][:10])}'
        release_info += "</p>"
    shot = app.get("shot") or ""
    image = f'<img class="shot" src="{e(shot)}" alt="Screenshot of {e(app["name"])}" referrerpolicy="no-referrer">' if shot.startswith("https://") else ""
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)} | VibeCodeStore</title>
<meta name="description" content="{e(summary)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(summary)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{SITE_URL}/card.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/icon.svg">
<link rel="stylesheet" href="/style.css">
</head>
<body class="about">
<p><a href="/">← All apps</a></p>
<h1>{e(app['name'])}</h1>
<p class="meta">by {e(app['author'])} · ★ {app['stars']:,} · {e(app.get('category') or 'Other')} · {e(app.get('license') or 'no license')}</p>
<p>{e(app.get('description') or '')}</p>
{release_info}
{image}
<div class="actions">{link(f"{SITE_URL}/#app={app['id']}", "Open in the store", "btn")}{files}{link(app.get("source"), "Download source code (ZIP)", "btn alt")}</div>
<p>{link(app.get("repo"), "Source code on GitHub")}</p>
<p class="caution">Made by a third party. Not reviewed or scanned by this site. Download and run at your own risk.</p>
<p><a href="/about.html">About and disclaimer</a></p>
</body>
</html>
'''


def build(site):
    with open(os.path.join(site, "catalog.json")) as f:
        apps = json.load(f)["apps"]
    urls = [f"{SITE_URL}/", f"{SITE_URL}/about.html"]
    for app in apps:
        path = path_of(app["id"])
        if not path:
            continue
        os.makedirs(os.path.join(site, path), exist_ok=True)
        with open(os.path.join(site, path, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(app))
        urls.append(f"{SITE_URL}/{path}")
    with open(os.path.join(site, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "".join(f"<url><loc>{html.escape(u)}</loc></url>\n" for u in urls) + "</urlset>\n")
    with open(os.path.join(site, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    print(f"{len(urls) - 2} app pages written")


if __name__ == "__main__":
    build(os.path.join(ROOT, "site"))
