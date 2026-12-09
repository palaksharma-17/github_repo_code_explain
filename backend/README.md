# GitHub Code Repo Explainer (Backend)

A RAG-powered backend service that indexes GitHub repositories and answers technical questions about their codebase with exact file and line-range citations.

## Tech Stack
- **Framework:** FastAPI + Uvicorn
- **Language:** Python 3.11+ (Python 3.12 recommended)
- **Settings:** Pydantic Settings
- **LLM:** Anthropic Claude API
- **Embeddings:** Local Sentence-Transformers (`all-MiniLM-L6-v2`)
- **Vector DB:** ChromaDB (local persistence)
- **Code Quality:** Ruff & Pytest

---

## Directory Structure
```text
backend/
├── app/
│   ├── main.py             # FastAPI app, CORS, /health & /health/ready endpoints
│   ├── core/               # Pydantic Settings & domain models
│   ├── ingestion/          # GitHub fetcher, SHA dedupe, secrets scanner, metadata
│   ├── chunking/           # Tree-sitter AST chunker, doc/config split, repo map, diagrams
│   ├── embeddings/         # sentence-transformers & offline local feature embedder
│   ├── vectorstore/        # Abstract interface & persistent ChromaDB store
│   ├── retrieval/          # Hybrid BM25+vector RRF search, prompt hygiene, explain service
│   ├── generation/         # Anthropic Claude async & streaming client
│   └── api/                # Routes, schemas, DI providers, security middleware
├── scripts/                # seed_demo.py & evaluate.py benchmark
├── tests/                  # Pytest unit & integration suite
├── .env.example            # Environment configuration template
├── .dockerignore           # Excludes caches, .env, .venv, and tests from Docker context
├── .gitignore              # Git ignore file (excludes secrets, .venv, chroma_data)
├── Dockerfile              # Multi-stage slim Python container running as non-root appuser
├── fly.toml                # Fly.io service + Chroma volume configuration
├── pyproject.toml          # Dependencies, Ruff, Mypy & Pytest settings
├── DEPLOYMENT.md           # Backend deployment reference (see also ../DEPLOYMENT.md)
├── SECURITY.md             # Security architecture & threat review
└── README.md               # This file
```

---

## Quick Start Guide

### 1. Prerequisites
- Python 3.11 or Python 3.12
- Git

### 2. Virtual Environment Setup
```powershell
# From the backend directory:
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 3. Environment Configuration
Copy the template and configure your credentials:
```powershell
Copy-Item .env.example .env
```
Edit `.env` and fill in:
- `GITHUB_TOKEN`: Personal access token with repo read permissions
- `ANTHROPIC_API_KEY`: Anthropic API key for Claude models

### 4. Run the Development Server
```powershell
.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
Verify the health check endpoint:
```powershell
curl http://127.0.0.1:8000/health
# Response: {"status":"ok","service":"github-code-explainer"}
```

API documentation is automatically available at:
- Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- ReDoc: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

## Testing & Linting

### Run Tests
```powershell
.venv\Scripts\pytest.exe -v
```

### Run Ruff & Mypy
```powershell
# Check lint errors and formatting
.venv\Scripts\ruff.exe check .
.venv\Scripts\ruff.exe format --check .

# Strict type checking
.venv\Scripts\mypy.exe app
```

---

## Evaluation Benchmark

An automated benchmark evaluates retrieval hit rate and citation validity over 15 technical questions against a sample microservice codebase:

```powershell
.venv\Scripts\python.exe scripts\evaluate.py
```

Criteria:
- Retrieval Hit Rate: Target >= 80% (Achieved: 100.0%)
- Citation Validity: Target 100% (Achieved: 100.0%)

---

## Security & Deployment

- **Security Review:** See [SECURITY.md](SECURITY.md) covering SSRF defense, XML delimiter prompt-injection isolation, automated secrets redaction, path traversal rejection, and rate/payload limits.
- **Deployment Guide:** See [DEPLOYMENT.md](DEPLOYMENT.md) and the full-stack guide in [../DEPLOYMENT.md](../DEPLOYMENT.md) (Vercel, Render, Fly.io, and Docker Compose).

