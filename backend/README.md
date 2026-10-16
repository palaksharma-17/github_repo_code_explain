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
```
backend/
├── app/
│   ├── main.py             # FastAPI app & /health endpoint
│   ├── core/
│   │   ├── config.py       # Pydantic Settings configuration
│   ├── ingestion/          # GitHub repo fetching & file tree processing
│   ├── chunking/           # Source code chunker with line tracking
│   ├── embeddings/         # Embedding interfaces & implementations
│   ├── vectorstore/        # Vector store interfaces & ChromaDB
│   ├── retrieval/          # Semantic code search & ranking
│   ├── generation/         # Claude prompt synthesis & citations
│   └── api/                # API route handlers & schemas
├── tests/                  # Unit and integration tests
├── .env.example            # Environment configuration template
├── .gitignore              # Git ignore file (excludes secrets & Chroma data)
├── pyproject.toml          # Project dependencies, Ruff & Pytest configs
└── README.md               # Run instructions & documentation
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

### Run Ruff (Linter & Formatter)
```powershell
# Check for lint errors
.venv\Scripts\ruff.exe check .

# Check formatting
.venv\Scripts\ruff.exe format --check .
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

- **Security Review:** Detailed in [`SECURITY.md`](file:///c:/github_codeexplainer/backend/SECURITY.md) covering SSRF defense, prompt injection isolation, automated secrets scanning, path traversal rejection, and resource limits.
- **Production Deployment:** Detailed in [`DEPLOYMENT.md`](file:///c:/github_codeexplainer/backend/DEPLOYMENT.md) including complete environment variable documentation, Dockerfile usage, and Docker Compose configurations.

