# SOMRAT ALL-IN-ONE VIDEO DOWNLOADER API

Cloudflare Worker API gateway + Railway-hosted Python/FastAPI backend.

Supports metadata and downloadable media from supported public URLs on YouTube, Facebook, Instagram, TikTok, X/Twitter, Pinterest, Reddit, Vimeo, Dailymotion, SoundCloud, and direct MP4/MP3 URLs through `yt-dlp`.

> Use only for content you own, have permission to download, or that is otherwise legally available for download. This project does not bypass DRM, paywalls, private-account restrictions, login requirements, or access controls. Platform availability can change and some sites may block automated access.

## Architecture

`Client -> Cloudflare Worker -> Railway FastAPI backend -> yt-dlp / FFmpeg`

The Worker validates the API key and proxies `/api/*` to Railway. Railway performs metadata extraction and downloads.

## Project layout

- `backend/` - FastAPI + yt-dlp service for Railway
- `cloudflare-worker/` - Cloudflare Worker gateway
- `docs/API.md` - API usage
- `railway.json` - Railway deployment configuration
- `.env.example` - local environment template

## 1. Deploy backend to Railway

1. Create a GitHub repository and upload the contents of this ZIP.
2. In Railway, choose **New Project -> Deploy from GitHub repo**.
3. Select this repository and keep the service Root Directory at the repository root (`/`). The included root `railway.json` builds with `backend/Dockerfile`.
5. Add variables:
   - `API_KEY` = a long random secret (32+ characters)
   - `MAX_DOWNLOAD_MB` = `500`
   - `DOWNLOAD_TIMEOUT_SECONDS` = `300`
   - `ALLOWED_ORIGINS` = `*` (or your exact website origin)
6. Generate a Railway public domain.
7. Test `https://YOUR-RAILWAY-DOMAIN/health`.

If you prefer setting the Root Directory to `/backend`, remove or adjust the root `railway.json` Dockerfile path and use `Dockerfile` as the Dockerfile path.

## 2. Deploy Cloudflare Worker

Install Wrangler locally:

```bash
cd cloudflare-worker
npm install
npx wrangler login
```

Edit `wrangler.toml` and set a unique Worker name. Then set secrets:

```bash
npx wrangler secret put API_KEY
npx wrangler secret put RAILWAY_API_URL
```

For `API_KEY`, use the exact same secret configured on Railway.
For `RAILWAY_API_URL`, enter the Railway origin only, e.g. `https://your-service.up.railway.app` (no trailing slash).

Deploy:

```bash
npx wrangler deploy
```

Your public API will be:

`https://YOUR-WORKER.YOUR-SUBDOMAIN.workers.dev`

## 3. Quick test

```bash
curl https://YOUR-WORKER.YOUR-SUBDOMAIN.workers.dev/health
```

Metadata:

```bash
curl -H "x-api-key: YOUR_API_KEY" \
  "https://YOUR-WORKER.YOUR-SUBDOMAIN.workers.dev/api/info?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DVIDEO_ID"
```

Download:

```bash
curl -L -H "x-api-key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://www.youtube.com/watch?v=VIDEO_ID","format":"best"}' \
  "https://YOUR-WORKER.YOUR-SUBDOMAIN.workers.dev/api/download" \
  -o video.mp4
```

## Important notes

- This is a starter API project, not a guarantee that every URL on every platform will work. Extractor support depends on the upstream site and yt-dlp version.
- Some sources require cookies or authenticated access. This project intentionally does not accept cookies or credentials and will not bypass private or protected content.
- Downloading large files consumes Railway bandwidth, CPU, disk and memory. Set usage limits and monitor Railway billing.
- The backend currently processes one download per request and returns the file. For high traffic, add a queue and object storage (for example Cloudflare R2) rather than keeping large files on the app filesystem.
- The included in-memory rate limiter is per process and resets on restart. For production-scale abuse prevention, add Cloudflare rate limiting or a shared store.
- Do not expose your API key in a public browser app. Call the Worker from a trusted server or add user authentication and per-user quotas.
