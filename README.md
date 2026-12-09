# GitHub Repo Explainer

An end-to-end RAG-powered web application that indexes any public GitHub repository into ChromaDB and generates a grounded technical breakdown—**summary, tech stack, architecture, folder structure, how to run it, and key modules**—plus a multi-turn follow-up chat with clickable file and line-range citations.

## Architecture & Stack

- **Backend (`./backend`):** Python 3.11+, FastAPI, Uvicorn (port `8000`)
- **Frontend (`./frontend`):** Next.js 16, React 19, Tailwind CSS v4 (port `3000`)
- **Vector Store:** ChromaDB persisted at `CHROMA_PATH` (`/app/chroma_data` in Docker, `./chroma_data` locally)
- **Embeddings:** `sentence-transformers` (`all-MiniLM-L6-v2` by default via `EMBEDDING_MODEL`)
- **LLM:** Anthropic Claude API (`ANTHROPIC_API_KEY`, `CLAUDE_MODEL`)
- **GitHub Ingestion:** GitHub REST API (`GITHUB_TOKEN`, optional for public repos)

## Prerequisites

1. Copy `backend/.env.example` to `backend/.env` and set:
   - `ANTHROPIC_API_KEY`: required for AI repository explanations and follow-up chat
   - `GITHUB_TOKEN`: optional for public repositories (recommended for higher rate limits and private access)
2. Copy `frontend/.env.example` to `frontend/.env.local` (defaults to `NEXT_PUBLIC_API_URL=http://localhost:8000`).

## Running with Docker Compose

```bash
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000` (Swagger UI at `http://localhost:8000/docs`, health check at `http://localhost:8000/health`)

## Production Deployment Prep

See [DEPLOYMENT.md](DEPLOYMENT.md) for non-root multi-stage container builds (`backend/Dockerfile`, `frontend/Dockerfile`) and ready-to-review configurations for **Vercel** (`frontend/vercel.json`), **Render** (`render.yaml`), **Fly.io** (`backend/fly.toml`), and **VM/VPS** reverse proxies.

## Running Locally (Without Docker)

### Backend

```powershell
cd backend
.venv\Scripts\python.exe scripts\seed_demo.py   # optional offline demo repo
.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### Frontend

```powershell
cd frontend
npm run dev
```

## Verification & Quality Checks

### Backend (`./backend`)

```powershell
.venv\Scripts\ruff.exe check .
.venv\Scripts\ruff.exe format --check .
.venv\Scripts\mypy.exe app
.venv\Scripts\pytest.exe -q
.venv\Scripts\python.exe scripts\evaluate.py
```

### Frontend (`./frontend`)

```powershell
npm run test
npm run typecheck
npm run lint
npm run build
```
