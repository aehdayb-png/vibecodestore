# VibeCodeStore

An app store for vibecoded projects on GitHub. Lists only repos with a ready build (release asset) or a live web app.

## Go live
1. Settings → Pages → Source: **GitHub Actions**
2. Actions → "Refresh catalog and deploy" → Run workflow

The catalog refreshes daily. Add or block repos in `curated.json` (`"owner/name"`).

## Run locally
    GITHUB_TOKEN=... python scripts/crawl.py
    python -m http.server -d site
