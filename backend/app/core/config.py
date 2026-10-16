"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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
        default="claude-3-7-sonnet-20250219",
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

    # CORS origins
    ALLOWED_ORIGINS: list[str] = Field(
        default=["*"],
        description="Allowed CORS origins list",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
