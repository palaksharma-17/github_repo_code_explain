"""Dependency injection providers for FastAPI application routes."""

from functools import lru_cache

from fastapi import Depends

from app.api.middleware import InMemoryRateLimiter
from app.chunking.code_chunker import CodeChunker
from app.core.config import Settings, get_settings
from app.embeddings.base import BaseEmbeddingModel
from app.embeddings.feature_embedder import LocalFeatureEmbedder
from app.embeddings.sentence_transformer import SentenceTransformerEmbedder
from app.generation.claude_llm import ClaudeLLMService
from app.ingestion.github_client import GitHubClient
from app.ingestion.indexing_service import IndexingService
from app.ingestion.repo_metadata import RepoMetadataStore
from app.ingestion.state import IndexStateTracker
from app.retrieval.explain_service import RepoExplainService
from app.retrieval.query_service import QueryService
from app.vectorstore.base import BaseVectorStore
from app.vectorstore.chroma import ChromaVectorStore


@lru_cache
def get_state_tracker() -> IndexStateTracker:
    """Singleton tracker for repository indexing status across requests."""
    return IndexStateTracker()


@lru_cache
def get_rate_limiter() -> InMemoryRateLimiter:
    """Singleton rate limiter instance."""
    return InMemoryRateLimiter(max_requests=60, window_seconds=60.0)


@lru_cache
def get_embedding_model_singleton(model_name: str) -> BaseEmbeddingModel:
    """Instantiate and cache the configured embedding model (CPU MiniLM or low-RAM hashing)."""
    normalized = model_name.strip().lower()
    if normalized in {"local-feature", "local-hashing", "hashing"}:
        return LocalFeatureEmbedder(dimension=256)
    return SentenceTransformerEmbedder(model_name=model_name)


@lru_cache
def get_vector_store_singleton(persist_dir: str) -> BaseVectorStore:
    """Instantiate and cache the persistent Chroma vector store."""
    return ChromaVectorStore(persist_dir=persist_dir)


def get_embedding_model(
    settings: Settings = Depends(get_settings),
) -> BaseEmbeddingModel:
    """Provide the configured embedding model."""
    return get_embedding_model_singleton(settings.EMBEDDING_MODEL)


def get_vector_store(
    settings: Settings = Depends(get_settings),
) -> BaseVectorStore:
    """Provide the configured vector store."""
    return get_vector_store_singleton(settings.CHROMA_PATH)


def get_github_client(
    settings: Settings = Depends(get_settings),
) -> GitHubClient:
    """Provide the GitHub REST API client."""
    return GitHubClient(
        token=settings.effective_github_token,
        max_files=settings.MAX_REPO_FILES,
        max_file_bytes=settings.MAX_FILE_BYTES,
        max_repo_bytes=settings.MAX_REPO_BYTES,
    )


def get_code_chunker() -> CodeChunker:
    """Provide the source code chunker."""
    return CodeChunker(chunk_size_lines=60, chunk_overlap_lines=10)


def get_llm_service(
    settings: Settings = Depends(get_settings),
) -> ClaudeLLMService:
    """Provide the Anthropic Claude LLM service."""
    return ClaudeLLMService(
        api_key=settings.ANTHROPIC_API_KEY,
        model=settings.CLAUDE_MODEL,
    )


def get_metadata_store(
    settings: Settings = Depends(get_settings),
) -> RepoMetadataStore:
    """Provide the disk-backed repository metadata store."""
    return RepoMetadataStore(base_dir=settings.CHROMA_PATH)


def get_indexing_service(
    settings: Settings = Depends(get_settings),
    github_client: GitHubClient = Depends(get_github_client),
    chunker: CodeChunker = Depends(get_code_chunker),
    embedding_model: BaseEmbeddingModel = Depends(get_embedding_model),
    vector_store: BaseVectorStore = Depends(get_vector_store),
    metadata_store: RepoMetadataStore = Depends(get_metadata_store),
) -> IndexingService:
    """Provide the repository indexing orchestrator service."""
    import os

    file_storage_dir = os.path.join(settings.CHROMA_PATH, "files")
    return IndexingService(
        github_client=github_client,
        chunker=chunker,
        embedding_model=embedding_model,
        vector_store=vector_store,
        file_storage_dir=file_storage_dir,
        metadata_store=metadata_store,
    )


def get_query_service(
    settings: Settings = Depends(get_settings),
    vector_store: BaseVectorStore = Depends(get_vector_store),
    embedding_model: BaseEmbeddingModel = Depends(get_embedding_model),
    llm_service: ClaudeLLMService = Depends(get_llm_service),
) -> QueryService:
    """Provide the hybrid code retrieval and RAG query service."""
    return QueryService(
        vector_store=vector_store,
        embedding_model=embedding_model,
        llm_service=llm_service,
        default_top_k=settings.RETRIEVAL_TOP_K,
        context_token_budget=settings.CONTEXT_TOKEN_BUDGET,
    )


def get_explain_service(
    settings: Settings = Depends(get_settings),
    vector_store: BaseVectorStore = Depends(get_vector_store),
    embedding_model: BaseEmbeddingModel = Depends(get_embedding_model),
    llm_service: ClaudeLLMService = Depends(get_llm_service),
    indexing_service: IndexingService = Depends(get_indexing_service),
    metadata_store: RepoMetadataStore = Depends(get_metadata_store),
) -> RepoExplainService:
    """Provide the repository explanation generator service."""
    return RepoExplainService(
        vector_store=vector_store,
        embedding_model=embedding_model,
        llm_service=llm_service,
        indexing_service=indexing_service,
        metadata_store=metadata_store,
        context_token_budget=max(settings.CONTEXT_TOKEN_BUDGET * 2, 6000),
    )
