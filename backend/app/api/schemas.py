"""Pydantic schemas for API request and response serialization."""

from pydantic import BaseModel, Field

from app.ingestion.state import IndexStatus


class CreateRepoRequest(BaseModel):
    """Payload for submitting a repository to index."""

    url: str = Field(
        min_length=1,
        description="GitHub repository URL (e.g. 'https://github.com/owner/repo') or 'owner/repo'",
        examples=["https://github.com/pallets/flask"],
    )
    force: bool = Field(
        default=False,
        description="When True, forces re-indexing and overwrites existing embeddings",
    )


class CreateRepoResponse(BaseModel):
    """Response returned when indexing is accepted or initiated."""

    repo_id: str = Field(description="Normalized repository identifier: 'owner/repo'")
    status: IndexStatus = Field(description="Current indexing status of the repository")
    message: str = Field(description="Informative summary message")


class StatusResponse(BaseModel):
    """Status details for a repository's indexing lifecycle."""

    repo_id: str = Field(description="Repository identifier")
    status: IndexStatus = Field(description="Current index lifecycle state")
    files_indexed: int = Field(default=0, description="Total files fetched and indexed")
    chunks_indexed: int = Field(default=0, description="Total chunks embedded in vector store")
    duration_seconds: float = Field(default=0.0, description="Elapsed or total processing time")
    error: str | None = Field(default=None, description="Error message if indexing failed")


class AskRequest(BaseModel):
    """Payload for submitting technical questions about an indexed repository."""

    question: str = Field(
        min_length=1,
        description="Technical question to ask about the codebase",
        examples=["How is error handling implemented in this codebase?"],
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of relevant code chunks to retrieve for context",
    )
    stream: bool = Field(
        default=False,
        description="When True, response is streamed via Server-Sent Events (SSE)",
    )


class CitationSchema(BaseModel):
    """Details for a single code snippet citation."""

    file_path: str = Field(description="Relative path of the source file in the repository")
    start_line: int = Field(description="1-indexed starting line number of the snippet")
    end_line: int = Field(description="1-indexed ending line number of the snippet")
    label: str = Field(description="Standard citation format: 'file_path#Lstart-Lend'")
    snippet: str = Field(description="Exact source code lines included in the citation")


class AskResponse(BaseModel):
    """Complete technical answer with citations and model information."""

    repo_id: str = Field(description="Repository queried: 'owner/repo'")
    question: str = Field(description="Original user question")
    answer: str = Field(description="Answer synthesized by Claude based on retrieved code")
    citations: list[CitationSchema] = Field(
        description="List of cited code chunks with line ranges"
    )
    model: str = Field(description="Name of the Claude model used for synthesis")


class FileContentResponse(BaseModel):
    """File content and metadata for source inspection."""

    repo_id: str = Field(description="Repository identifier: 'owner/repo'")
    path: str = Field(description="Relative path of the source file")
    content: str = Field(description="Full text content of the file")
    total_lines: int = Field(description="Total number of lines in the file")
