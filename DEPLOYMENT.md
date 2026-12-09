# Production Deployment Guide — GitHub Repo Explainer

This guide covers production deployment configuration prepared across the repository (`Dockerfile`s, `docker-compose.yml`, `render.yaml`, `backend/fly.toml`, and `frontend/vercel.json`).

> **Note:** Configuration files are ready for review and manual provisioning; nothing is deployed automatically.

---

## Architecture Overview

- **Frontend (`./frontend`):** Next.js 16 (standalone output in Docker, or Vercel). Connects to the backend via `NEXT_PUBLIC_API_URL` and streams `/repos/{owner}/{repo}/ask` responses over Server-Sent Events (SSE).
- **Backend (`./backend`):** FastAPI + Uvicorn + ChromaDB + `sentence-transformers` (`all-MiniLM-L6-v2`) + Anthropic Claude (`claude-sonnet-5-5`). Requires persistent disk storage mounted at `CHROMA_PATH` (`/app/chroma_data`) and at least **2 GB RAM** for local embeddings and Chroma HNSW indices.

---

## 1. Container Security & Hardening Summary

Both production images use multi-stage builds and non-root execution:

- **Backend ([backend/Dockerfile](backend/Dockerfile)):**
  - Builds C/C++ extensions (`chroma-hnswlib`, `tree-sitter`) in a `builder` stage containing `build-essential`, then copies `/opt/venv` into a fresh `python:3.12-slim` runtime image without compilers.
  - Runs as non-root `appuser` (`uid 10001`), owns `/app/chroma_data` and `/app/.cache/huggingface`, dynamically binds `${HOST:-0.0.0.0}:${PORT:-8000}`, and includes a `/health` `HEALTHCHECK`.
- **Frontend ([frontend/Dockerfile](frontend/Dockerfile)):**
  - Uses `output: "standalone"` in [frontend/next.config.ts](frontend/next.config.ts) to ship only minimal runtime files in `node:22-alpine` (~150 MB instead of full `node_modules`).
  - Runs as non-root `nextjs` (`uid 1001`) and includes an HTTP `HEALTHCHECK` on `PORT=3000`.
- **`.dockerignore`:** Excludes `.venv`, `.env`, `.env.local`, `chroma_data`, `node_modules`, `.next`, caches, and test files from image build contexts.

---

## 2. Frontend Deployment (Vercel)

1. Import the repository in **Vercel** and set **Root Directory** to `frontend` (Vercel automatically reads [frontend/vercel.json](frontend/vercel.json)).
2. Configure Environment Variables in Vercel Project Settings:
   - `NEXT_PUBLIC_API_URL`: Full public HTTPS URL of your deployed backend (no trailing slash), e.g. `https://api.yourdomain.com` or `https://github-code-explainer-api.onrender.com`.
   - `NEXT_PUBLIC_SITE_URL`: Public frontend URL, e.g. `https://codeexplainer.yourdomain.com`.
3. Update `ALLOWED_ORIGINS` on the backend to include your exact Vercel domain (e.g. `["https://your-app.vercel.app"]`).
4. Deploy with `vercel --prod` or via GitHub integration once verified.

---

## 3. Backend Deployment Options

### Option A: Render ([render.yaml](render.yaml))

1. In the Render dashboard, select **New + -> Blueprint** and point to this repository.
2. Render creates `github-code-explainer-api` using [backend/Dockerfile](backend/Dockerfile) with a **10 GB persistent disk** at `/app/chroma_data` (`standard` plan recommended for >=2 GB RAM).
3. Fill in prompted secret values (`sync: false`):
   - `ANTHROPIC_API_KEY`: `sk-ant-...`
   - `GITHUB_TOKEN`: `ghp_...` (recommended to raise GitHub rate limits to 5,000 req/hr)
   - `ALLOWED_ORIGINS`: JSON array matching your Vercel URL, e.g. `["https://your-app.vercel.app"]`
4. Verify `GET /health` returns `{"status": "ok", ...}` and submit a small public repo to test persistence across restarts.

### Option B: Fly.io ([backend/fly.toml](backend/fly.toml))

1. From `backend/`, create the Fly app and persistent volume:
   ```bash
   cd backend
   fly launch --no-deploy --copy-config
   fly volumes create chroma_data --size 10 --region iad
   ```
2. Set production secrets:
   ```bash
   fly secrets set \
     ANTHROPIC_API_KEY="sk-ant-..." \
     GITHUB_TOKEN="ghp_..." \
     ALLOWED_ORIGINS='["https://your-app.vercel.app"]'
   ```
3. Review [backend/fly.toml](backend/fly.toml) (`shared-cpu-2x`, `2048mb` RAM, `/health` check) and deploy when ready:
   ```bash
   fly deploy
   ```

### Option C: Self-Hosted VM (Docker Compose + Reverse Proxy)

1. Provision an Ubuntu/Debian VM (2 vCPU, >=2 GB RAM) with Docker Engine + Compose plugin.
2. Copy the repo, configure `backend/.env` with real `ANTHROPIC_API_KEY`, `GITHUB_TOKEN`, `CLAUDE_MODEL=claude-sonnet-5-5`, and `ALLOWED_ORIGINS`.
3. Build and run with production frontend URL:
   ```bash
   docker compose build --build-arg NEXT_PUBLIC_API_URL=https://api.yourdomain.com frontend
   docker compose up -d
   ```
4. Configure **Nginx** or **Caddy** with TLS (`443 -> localhost:3000` for frontend, `api.yourdomain.com -> localhost:8000` for backend). Ensure **proxy buffering is disabled** for SSE streaming:
   ```nginx
   location / {
       proxy_pass http://127.0.0.1:8000;
       proxy_http_version 1.1;
       proxy_set_header Host $host;
       proxy_set_header Connection "";
       proxy_buffering off;
       proxy_cache off;
       proxy_read_timeout 300s;
   }
   ```

---

## 4. Pre-Deployment Verification Checklist

- [ ] `ANTHROPIC_API_KEY` set (non-placeholder) and `CLAUDE_MODEL=claude-sonnet-5-5` verified
- [ ] `GITHUB_TOKEN` configured for 5,000 req/hr API quota
- [ ] `ALLOWED_ORIGINS` restricted from `["*"]` to exact production frontend origin(s)
- [ ] Persistent storage mounted at `CHROMA_PATH=/app/chroma_data` (survives restarts/deploys)
- [ ] Backend unit/integration suite + `scripts/evaluate.py` passing (`>= 80%` hit rate, `100%` citation validity)
- [ ] Frontend `npm run test`, `npm run typecheck`, `npm run lint`, and `npm run build` passing
