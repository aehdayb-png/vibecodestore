# VibeCodeStore

Browse trending GitHub repos and download them in one click. One list, AI tools and everything else, sorted into categories.
Repos with a release installer get a direct download; the rest offer the source ZIP.

## Go live
1. Settings → Pages → Source: **GitHub Actions**
2. Actions → "Refresh catalog and deploy" → Run workflow

Updates every 6 hours, adding up to 300 new apps to the ones already listed (3000 maximum). Add or block repos, or fix categories, in `curated.json`
(`"include"`, `"exclude"`, `"categories": {"owner/name": "Games"}`).

## Run locally
    GITHUB_TOKEN=... python scripts/crawl.py
    python -m http.server -d site
