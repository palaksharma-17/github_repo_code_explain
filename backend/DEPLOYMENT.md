# Backend Deployment Guide

For the full-stack guide covering **Vercel (frontend)**, **Render**, **Fly.io**, and **VM/Docker Compose**, see [../DEPLOYMENT.md](../DEPLOYMENT.md).

---

## 1. Environment Variables Reference

All settings are validated via `app.core.config.Settings` (loaded from OS environment or `.env`):

| Variable | Type | Required | Default | Description |
|---|---|---|---|---|
| `ANTHROPIC_API_KEY` | String | **Yes** | *None* | Anthropic API key (`sk-ant-...`) for Claude overview generation and Q&A streaming. |
| `GITHUB_TOKEN` | String | Recommended | *None* | GitHub PAT; raises REST rate limit from 60 to 5,000 req/hr and enables private access if granted. |
| `CLAUDE_MODEL` | String | No | `claude-sonnet-5-5` | Anthropic Claude model ID used for synthesis and streaming. |
| `EMBEDDING_MODEL` | String | No | `all-MiniLM-L6-v2` | Sentence-transformers model name stored/cached locally under `HF_HOME`. |
| `CHROMA_PATH` | String | No | `./chroma_data` | Persistent filesystem path for ChromaDB collections, cached files, and metadata JSON. |
| `HF_HOME` | String | No | `/app/.cache/huggingface` (Docker) | Hugging Face model cache directory (`mount` or persist to avoid re-downloads). |
| `RETRIEVAL_TOP_K` | Integer | No | `6` | Default top-k hybrid chunks passed to Claude. |
| `CONTEXT_TOKEN_BUDGET` | Integer | No | `4000` | Approximate token cap for retrieved `<code_context>` blocks. |
| `MAX_REPO_FILES` | Integer | No | `500` | Maximum eligible files indexed per repository. |
| `MAX_FILE_BYTES` | Integer | No | `200000` | Maximum single file size (200 KB) indexed. |
| `MAX_REPO_BYTES` | Integer | No | `10000000` | Maximum total source bytes (10 MB) ingested per repository. |
| `ALLOWED_ORIGINS` | JSON array or CSV | No | `["*"]` | Allowed CORS origins (set to your Vercel/domain URL in production). |
| `PORT` | Integer | No | `8000` | HTTP bind port (dynamically honored from `$PORT` on Render/Fly). |
| `HOST` | String | No | `0.0.0.0` | Network interface bind address. |

---

## 2. Docker & Platform Files

- **Dockerfile ([Dockerfile](Dockerfile)):** Two-stage `python:3.12-slim` image compiling extensions cleanly in `builder`, copying only `/opt/venv` to runtime, running as non-root `appuser` (`uid 10001`), and exposing `/health`.
- **Render Blueprint ([../render.yaml](../render.yaml)):** Pre-configured backend service with 10 GB `/app/chroma_data` persistent disk.
- **Fly.io ([fly.toml](fly.toml)):** Pre-configured service (`shared-cpu-2x`, 2048 MB RAM) with `chroma_data` volume mount and HTTP `/health` check.

---

## 3. Health & Readiness Endpoints

- **`GET /health`:** Liveness probe returning `200 OK` (`{"status": "ok", "service": "github-code-explainer"}`). Excluded from rate limiting.
- **`GET /health/ready`:** Readiness probe verifying `CHROMA_PATH` writability, active model names, and boolean credential status (`anthropic_configured`, `github_token_configured`) without exposing secret values.
