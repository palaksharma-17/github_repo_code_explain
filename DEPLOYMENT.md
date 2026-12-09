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

1. **Blueprint deploy:** Select **New + -> Blueprint** and point to this repository. Render reads `render.yaml` (`rootDir: backend`, `dockerfilePath: ./Dockerfile`, 10 GB `/app/chroma_data` persistent disk, `standard` plan recommended for >=2 GB RAM).
2. **Manual Web Service deploy (important):** If creating a Web Service manually in Render UI instead of a Blueprint:
   - Set **Language** to `Docker`.
   - Set **Root Directory** to `backend` (leaving Root Directory empty makes Docker look for `./Dockerfile` at the repo root and fail with `open Dockerfile: no such file or directory`).
   - Keep **Dockerfile Path** as `Dockerfile` (or leave Root Directory empty and set both **Dockerfile Path** to `backend/Dockerfile` and **Docker Build Context Directory** to `backend`).
   - Set **Health Check Path** to `/health`.
   - **If deploying on Render Free tier (512 MB RAM):** set `EMBEDDING_MODEL=local-feature` (lightweight built-in embedder + BM25 hybrid retrieval, avoiding PyTorch OOM crashes on 512 MB RAM). Note that Free tier disks reset on spin-down; upgrade to Starter/Standard (`all-MiniLM-L6-v2`) for persistent `/app/chroma_data`.
3. Fill in secret values (`sync: false`):
   - `ANTHROPIC_API_KEY`: `sk-ant-...`
   - `GITHUB_TOKEN`: `ghp_...` (recommended to raise GitHub rate limits to 5,000 req/hr)
   - `ALLOWED_ORIGINS`: JSON array matching your Vercel URL, e.g. `["https://your-app.vercel.app"]`
4. Verify `GET /health` returns `{"status": "ok", ...}` and `GET /health/ready` reports ready.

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

### Option D: Railway (Backend + Optional Frontend Monorepo Services)

Railway cannot auto-detect an application at the repository root `/` because this is a monorepo (`backend/` + `frontend/`), which causes `Railpack failed to prepare the build` unless each service points to its subdirectory:

1. **Backend Service (`backend/`):**
   - In the Railway service **Settings** -> **Source**, set **Root Directory** to `/backend` (Railway automatically detects [backend/Dockerfile](backend/Dockerfile) and builds with Docker instead of Railpack).
   - Under **Settings** -> **Deploy**, set **Healthcheck Path** to `/health`.
   - Under **Networking**, click **Generate Domain** and copy the public `https://...up.railway.app` URL.
   - Add required **Variables**:
     - `ANTHROPIC_API_KEY`: `sk-ant-...`
     - `GITHUB_TOKEN`: `ghp_...` (required key in `Settings`; pass a PAT for 5,000 req/hr quota)
     - `ALLOWED_ORIGINS`: JSON array matching your frontend URL, e.g. `["https://your-frontend.up.railway.app"]`
     - **Low-memory Free/Trial fallback (512 MB–1 GB RAM):** set `EMBEDDING_MODEL=local-feature` if `all-MiniLM-L6-v2` exceeds service RAM.
     - **If attaching a Railway Volume at `/app/chroma_data`:** also set `RAILWAY_RUN_UID=0` (Railway mounts volumes as `root`, whereas `backend/Dockerfile` runs as non-root `appuser`).
2. **Frontend Service (deploy on Vercel above, OR add a 2nd Railway Service):**
   - Create a second service from the same GitHub repo and set **Root Directory** to `/frontend` (uses [frontend/Dockerfile](frontend/Dockerfile)).
   - Under **Variables**, set `NEXT_PUBLIC_API_URL` to the backend public domain (no trailing slash) and `NEXT_PUBLIC_SITE_URL` to the frontend public domain, then trigger a redeploy so Next.js bakes `NEXT_PUBLIC_API_URL` into the build.

---

## 4. Pre-Deployment Verification Checklist

- [ ] `ANTHROPIC_API_KEY` set (non-placeholder) and `CLAUDE_MODEL=claude-sonnet-5-5` verified
- [ ] `GITHUB_TOKEN` configured for 5,000 req/hr API quota
- [ ] `ALLOWED_ORIGINS` restricted from `["*"]` to exact production frontend origin(s)
- [ ] Persistent storage mounted at `CHROMA_PATH=/app/chroma_data` (survives restarts/deploys)
- [ ] Backend unit/integration suite + `scripts/evaluate.py` passing (`>= 80%` hit rate, `100%` citation validity)
- [ ] Frontend `npm run test`, `npm run typecheck`, `npm run lint`, and `npm run build` passing
