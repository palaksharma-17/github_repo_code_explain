# Deployment Guide: GitHub Code Repo Explainer

This guide covers deployment procedures, container configuration, and the comprehensive reference of all environment variables.

---

## 1. Environment Variables Reference

All configuration settings are managed via typed Pydantic settings (`app.core.config.Settings`). Values are loaded from system environment variables or a local `.env` file.

| Variable | Type | Required | Default | Description |
|---|---|---|---|---|
| `GITHUB_TOKEN` | String | **Yes** | *None* | GitHub Personal Access Token (classic or fine-grained) used to authenticate against the GitHub REST API (Tree and Blob endpoints). Increases rate limits from 60 to 5,000 requests/hour. |
| `ANTHROPIC_API_KEY` | String | **Yes** | *None* | Anthropic API key (format: `sk-ant-...`) used for Claude LLM inference and token-streaming responses. |
| `CLAUDE_MODEL` | String | No | `claude-sonnet-5-5` | The Anthropic Claude model identifier used for RAG code synthesis. |
| `EMBEDDING_MODEL` | String | No | `all-MiniLM-L6-v2` | Sentence-transformers model name or local feature embedder used to generate dense vector embeddings for code chunks. |
| `CHROMA_PATH` | String | No | `./chroma_data` | Path on the local filesystem where ChromaDB stores its persistent vector collections and HNSW indices. |
| `RETRIEVAL_TOP_K` | Integer | No | `6` | Default number of hybrid-retrieved chunks passed to Claude for Q&A context. |
| `CONTEXT_TOKEN_BUDGET` | Integer | No | `4000` | Approximate token budget allocated for retrieved `<code_context>` chunks. |
| `MAX_REPO_FILES` | Integer | No | `500` | Upper limit on the number of text files parsed and indexed per repository. Guards against DoS and memory exhaustion. |
| `MAX_FILE_BYTES` | Integer | No | `200000` | Maximum file size in bytes (200 KB) indexed. Larger files are safely skipped during ingestion. |
| `ALLOWED_ORIGINS` | List[String] | No | `["*"]` | Allowed CORS origins for browser clients. In production, configure to specific frontend domains (e.g., `["https://app.yourdomain.com"]`). |
| `PORT` | Integer | No | `8000` | HTTP port on which Uvicorn binds and listens. |
| `HOST` | String | No | `0.0.0.0` | Network interface address to bind Uvicorn. |
| `PYTHONUNBUFFERED` | Integer | No | `1` | Ensures real-time stream output in container log collectors. |

---

## 2. Docker Deployment

### 2.1 Building the Container Image

```bash
docker build -t github-code-explainer:latest -f Dockerfile .
```

### 2.2 Running the Container

```bash
docker run -d \
  --name code-explainer-backend \
  -p 8000:8000 \
  -e GITHUB_TOKEN="ghp_yourActualTokenHere" \
  -e ANTHROPIC_API_KEY="sk-ant-yourKeyHere" \
  -e CLAUDE_MODEL="claude-sonnet-5-5" \
  -e CHROMA_PATH="/app/chroma_data" \
  -v $(pwd)/chroma_data:/app/chroma_data \
  --restart unless-stopped \
  github-code-explainer:latest
```

### 2.3 Docker Compose (`docker-compose.yml`)

```yaml
version: "3.8"

services:
  backend:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: code-explainer-backend
    ports:
      - "8000:8000"
    environment:
      - GITHUB_TOKEN=${GITHUB_TOKEN}
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
      - CLAUDE_MODEL=claude-sonnet-5-5
      - EMBEDDING_MODEL=all-MiniLM-L6-v2
      - CHROMA_PATH=/app/chroma_data
      - MAX_REPO_FILES=500
      - MAX_FILE_BYTES=200000
      - ALLOWED_ORIGINS=["https://app.yourdomain.com"]
    volumes:
      - chroma_storage:/app/chroma_data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s

volumes:
  chroma_storage:
    driver: local
```

---

## 3. Health Checks & Monitoring

The service exposes an active health endpoint:
- **`GET /health`**: Returns `{"status": "healthy"}` with `200 OK`.
- Excluded from rate-limiting to prevent false negative load balancer health checks.

---

## 4. Evaluation Benchmark

To verify RAG retrieval accuracy and citation integrity in any environment:

```bash
# Execute the offline-first evaluation benchmark across 15 technical questions
python scripts/evaluate.py
```

Expected output:
- Retrieval Hit Rate: >= 80% (typically 100%)
- Citation Validity: 100%
