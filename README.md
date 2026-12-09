# GitHub Repo Explainer

An end-to-end RAG-powered web application that indexes public GitHub repositories into ChromaDB and generates a grounded technical breakdown—**summary, tech stack, architecture, folder structure, how to run it, key modules, notable dependencies, Mermaid diagrams, and an onboarding reading guide**—plus a multi-turn follow-up chat with commit-pinned GitHub citations and on-click single-file/folder explanations.

## Project Structure

```text
github-repo-explainer/
├── backend/                     # FastAPI RAG backend service
│   ├── app/
│   │   ├── api/                 # Routes, Pydantic schemas, DI, security middleware
│   │   ├── chunking/            # Tree-sitter AST chunker, repo map, Mermaid diagrams
│   │   ├── core/                # Config Settings, domain dataclasses
│   │   ├── embeddings/          # sentence-transformers embedder & offline feature stub
│   │   ├── generation/          # Anthropic Claude client (sync + SSE streaming)
│   │   ├── ingestion/           # GitHub fetcher, SHA dedupe, secrets scanner, metadata
│   │   ├── retrieval/           # Hybrid BM25 + vector search, token budget, prompt hygiene
│   │   └── vectorstore/         # ChromaDB persistent store
│   ├── scripts/                 # seed_demo.py & evaluate.py benchmark
│   ├── tests/                   # 160+ pytest unit & integration tests
│   ├── Dockerfile               # Non-root multi-stage slim Python runtime
│   ├── fly.toml                 # Fly.io backend service + volume configuration
│   └── pyproject.toml           # Dependencies, Ruff, Mypy, Pytest settings
├── frontend/                    # Next.js 16 + React 19 + Tailwind CSS v4 app
│   ├── src/app/                 # App Router pages (/, /repos, /repos/[owner]/[repo], legal)
│   ├── src/components/          # RepoForm, FolderTree, RepoExplanation, QASection, etc.
│   ├── src/lib/                 # Typed API client, SSE stream client, Markdown export, URL utils
│   ├── Dockerfile               # Minimal standalone Node Alpine container (~150 MB)
│   ├── vercel.json              # Vercel config + security headers
│   └── next.config.ts           # Standalone output & compiler config
├── docker-compose.yml           # Local multi-container orchestration (backend + frontend)
├── render.yaml                  # Render Blueprint (backend Docker service + persistent disk)
├── DEPLOYMENT.md                # Full-stack deployment guide (Vercel, Render, Fly.io, VM)
└── README.md                    # This file
```

## Architecture & Stack

- **Backend (`./backend`):** Python 3.11+, FastAPI, Uvicorn (port `8000`)
- **Frontend (`./frontend`):** Next.js 16 (standalone), React 19, Tailwind CSS v4 (port `3000`)
- **Vector Store:** ChromaDB persisted at `CHROMA_PATH` (`/app/chroma_data` in containers, `./chroma_data` locally)
- **Embeddings:** `sentence-transformers` (`all-MiniLM-L6-v2` by default via `EMBEDDING_MODEL`)
- **LLM:** Anthropic Claude API (`ANTHROPIC_API_KEY`, `CLAUDE_MODEL=claude-sonnet-5-5`)
- **GitHub Access:** GitHub REST API (`GITHUB_TOKEN`, optional for public repos)

## Quick Start

### 1. Configure Environment Variables

1. Copy `backend/.env.example` to `backend/.env` and configure:
   - `ANTHROPIC_API_KEY`: required for AI repository explanations and Q&A
   - `GITHUB_TOKEN`: optional for public repos (recommended for 5,000 req/hr quota)
2. Copy `frontend/.env.example` to `frontend/.env.local` (`NEXT_PUBLIC_API_URL=http://localhost:8000`).

### 2. Run Locally (Without Docker)

**Backend:**

```powershell
cd backend
.venv\Scripts\python.exe scripts\seed_demo.py   # optional offline demo repo
.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

**Frontend:**

```powershell
cd frontend
npm run dev
```

### 3. Run with Docker Compose

```bash
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000` (Swagger UI at `/docs`, liveness `/health`, readiness `/health/ready`)

## Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for deployment configurations prepared for **Vercel** ([frontend/vercel.json](frontend/vercel.json)), **Render** ([render.yaml](render.yaml)), **Fly.io** ([backend/fly.toml](backend/fly.toml)), and **VM/Docker Compose + Nginx/Caddy**.

## Verification Checks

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
