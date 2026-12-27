# VibeCodeStore

An app store for vibecoded projects on GitHub. Lists only repos with a ready build (release asset) or a live web app.

## Go live
1. Settings → Pages → Source: **GitHub Actions**
2. Actions → "Refresh catalog and deploy" → Run workflow

The catalog refreshes daily. Add or block repos in `curated.json` (`"owner/name"`). Categories are guessed from keywords; fix one with `"categories": {"owner/name": "Games"}`.

## Run locally
    GITHUB_TOKEN=... python scripts/crawl.py
    python -m http.server -d site
