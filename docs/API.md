# API Reference

Base URL: `https://YOUR-WORKER.YOUR-SUBDOMAIN.workers.dev`

All `/api/*` routes require:

`x-api-key: YOUR_API_KEY`

## Health

`GET /health`

No API key required. Returns gateway health.

## Extract media information

`GET /api/info?url=ENCODED_URL`

Example:

```bash
curl -H "x-api-key: YOUR_API_KEY" \
  "https://YOUR-WORKER.YOUR-SUBDOMAIN.workers.dev/api/info?url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3DVIDEO_ID"
```

Successful response:

```json
{
  "success": true,
  "data": {
    "id": "example",
    "title": "Example title",
    "uploader": "Channel",
    "duration": 120,
    "thumbnail": "https://...",
    "extractor": "Youtube",
    "formats": []
  }
}
```

## Download media

`POST /api/download`

Headers:
- `x-api-key: YOUR_API_KEY`
- `Content-Type: application/json`

JSON body:

```json
{
  "url": "https://example.com/public-video",
  "format": "best"
}
```

For MP3 audio:

```json
{
  "url": "https://example.com/public-audio-or-video",
  "format": "audio"
}
```

The response is a binary file attachment. `format` can be `best` or `audio`.

## Errors

- `400` invalid or non-public URL
- `401` missing/invalid API key
- `422` extraction or download failure
- `429` per-process rate limit reached
- `503` missing server configuration

## Supported source families

yt-dlp extractor support is used for YouTube, Facebook, Instagram, TikTok, X/Twitter, Pinterest, Reddit, Vimeo, Dailymotion, SoundCloud and other supported public pages. Exact support varies by platform, region, content type and upstream changes. Direct public HTTP(S) media URLs are also supported.

The API intentionally does not accept cookies, login credentials or browser session data and does not bypass DRM, paywalls, private content or access controls.
