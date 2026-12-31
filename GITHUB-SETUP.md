# GitHub Setup

1. Create a new empty repository named `somrat-all-in-one-video-downloader-api`.
2. Extract this ZIP.
3. Upload the project files and folders to the repository root (not the enclosing ZIP folder).
4. Commit to the `main` branch.
5. In Railway, deploy that repository and set service Root Directory to `/backend` if you choose the backend-only deployment path. Alternatively, use the included root `railway.json` Dockerfile path.
6. Deploy the Cloudflare Worker separately from `cloudflare-worker/`.

Never commit `.env`, API keys, tokens, cookies, or other credentials.
