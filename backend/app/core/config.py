"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PLACEHOLDER_PREFIXES = (
    "ghp_your_",
    "sk-ant-your_",
    "your_",
)


def is_placeholder_secret(value: str) -> bool:
    """Return True if a credential value is empty or an unconfigured template placeholder."""
    cleaned = value.strip()
    if not cleaned:
        return True
    lowered = cleaned.lower()
    return any(lowered.startswith(prefix) for prefix in PLACEHOLDER_PREFIXES) or (
        "your_" in lowered and "_here" in lowered
    )


class Settings(BaseSettings):
    """Configuration loaded strictly from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Required credentials
    GITHUB_TOKEN: str = Field(description="GitHub personal access token for REST API access")
    ANTHROPIC_API_KEY: str = Field(description="Anthropic API key for Claude model inference")

    # Models & storage (configurable via env, defaults provided)
    CLAUDE_MODEL: str = Field(
        default="claude-sonnet-5-5",
        description="Anthropic Claude model identifier",
    )
    EMBEDDING_MODEL: str = Field(
        default="all-MiniLM-L6-v2",
        description="Local sentence-transformers embedding model name",
    )
    CHROMA_PATH: str = Field(
        default="./chroma_data",
        description="Local filesystem directory path for ChromaDB persistence",
    )

    # RAG retrieval & context configuration
    RETRIEVAL_TOP_K: int = Field(
        default=6,
        ge=1,
        le=20,
        description="Default number of hybrid-retrieved chunks passed to Claude",
    )
    CONTEXT_TOKEN_BUDGET: int = Field(
        default=4000,
        ge=500,
        le=32000,
        description="Approximate token budget allocated for retrieved code context",
    )

    # Ingestion constraints
    MAX_REPO_FILES: int = Field(
        default=500,
        gt=0,
        description="Maximum number of files to process per indexed repository",
    )
    MAX_FILE_BYTES: int = Field(
        default=200_000,
        gt=0,
        description="Maximum file size in bytes to index",
    )
    MAX_REPO_BYTES: int = Field(
        default=10_000_000,
        gt=0,
        description="Maximum total source bytes to ingest per repository",
    )

    # CORS origins
    ALLOWED_ORIGINS: list[str] = Field(
        default=["*"],
        description="Allowed CORS origins list",
    )

    @property
    def effective_github_token(self) -> str:
        """Return usable GitHub token or empty string when unconfigured/placeholder."""
        return "" if is_placeholder_secret(self.GITHUB_TOKEN) else self.GITHUB_TOKEN.strip()

    @property
    def has_anthropic_api_key(self) -> bool:
        """Return True when ANTHROPIC_API_KEY appears configured beyond template values."""
        return not is_placeholder_secret(self.ANTHROPIC_API_KEY)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()  # type: ignore[call-arg]
