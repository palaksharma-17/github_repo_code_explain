"""Pydantic schemas for API request and response serialization."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.ingestion.state import IndexStatus


class ChatMessageSchema(BaseModel):
    """A single prior message in a multi-turn repository Q&A session."""

    role: Literal["user", "assistant"] = Field(description="Message author role")
    content: str = Field(
        min_length=1,
        max_length=12000,
        description="Message text content",
    )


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
    progress: int = Field(default=0, ge=0, le=100, description="Ingestion progress percentage")
    commit_sha: str | None = Field(default=None, description="Indexed commit SHA if available")
    branch: str | None = Field(default=None, description="Target or indexed branch name")
    message: str = Field(description="Informative summary message")


class StatusResponse(BaseModel):
    """Status details and progress metrics for a repository's indexing lifecycle."""

    repo_id: str = Field(description="Repository identifier")
    status: IndexStatus = Field(description="Current index lifecycle state")
    progress: int = Field(default=0, ge=0, le=100, description="Ingestion progress percentage")
    message: str | None = Field(default=None, description="Current stage or completion message")
    commit_sha: str | None = Field(default=None, description="Indexed commit SHA")
    branch: str | None = Field(default=None, description="Indexed branch name")
    files_indexed: int = Field(default=0, description="Total files fetched and indexed")
    chunks_indexed: int = Field(default=0, description="Total chunks embedded in vector store")
    total_bytes: int = Field(default=0, description="Total source bytes indexed")
    truncated: bool = Field(default=False, description="Whether repo ingestion hit size/file caps")
    truncation_reason: str | None = Field(
        default=None, description="Human-readable explanation if repository was truncated"
    )
    duration_seconds: float = Field(default=0.0, description="Elapsed or total processing time")
    error: str | None = Field(default=None, description="Error message if indexing failed")


class AskRequest(BaseModel):
    """Payload for submitting technical questions about an indexed repository."""

    question: str = Field(
        min_length=1,
        description="Technical question to ask about the codebase",
        examples=["How is error handling implemented in this codebase?"],
    )
    top_k: int | None = Field(
        default=None,
        ge=1,
        le=20,
        description="Number of relevant code chunks to retrieve (defaults to RETRIEVAL_TOP_K)",
    )
    stream: bool = Field(
        default=False,
        description="When True, response is streamed via Server-Sent Events (SSE)",
    )
    history: list[ChatMessageSchema] = Field(
        default_factory=list,
        max_length=20,
        description="Optional prior chat messages for follow-up questions",
    )


class CitationSchema(BaseModel):
    """Details for a single code snippet citation."""

    file_path: str = Field(description="Relative path of the source file in the repository")
    start_line: int = Field(description="1-indexed starting line number of the snippet")
    end_line: int = Field(description="1-indexed ending line number of the snippet")
    label: str = Field(description="Standard citation format: 'file_path#Lstart-Lend'")
    snippet: str = Field(description="Exact source code lines included in the citation")
    commit_sha: str | None = Field(
        default=None,
        description="Indexed commit SHA linking this citation directly on GitHub",
    )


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


class RepoListItemSchema(BaseModel):
    """Summary metadata for a single indexed repository."""

    repo_id: str
    commit_sha: str | None = None
    files_indexed: int = 0
    chunks_indexed: int = 0
    truncated: bool = False
    duration_seconds: float = 0.0
    indexed_at: str | None = None
    has_explanation: bool = False


class RepoListResponse(BaseModel):
    """List of indexed repositories stored on the server."""

    repos: list[RepoListItemSchema]


class LanguageStatSchema(BaseModel):
    """File count grouped by detected language."""

    language: str
    files: int


class FileTreeNodeSchema(BaseModel):
    """Recursive directory or file node in a repository folder tree."""

    name: str
    path: str
    type: Literal["dir", "file"]
    language: str | None = None
    lines: int | None = None
    size_bytes: int | None = None
    children: list["FileTreeNodeSchema"] = Field(default_factory=list)


FileTreeNodeSchema.model_rebuild()


class RepoTreeResponse(BaseModel):
    """Folder structure and language statistics for an indexed repository."""

    repo_id: str
    total_files: int
    languages: list[LanguageStatSchema]
    tree: FileTreeNodeSchema


class RepoDiagramsSchema(BaseModel):
    """Auto-generated Mermaid diagrams derived from repository code structure."""

    architecture_mermaid: str = ""
    dependency_mermaid: str = ""


class StartReadingStepSchema(BaseModel):
    """Ordered onboarding step recommending which file to inspect first."""

    step: int
    file_path: str
    start_line: int = 1
    end_line: int = 40
    category: str = "Module"
    reason: str = ""


class RepoMapResponse(BaseModel):
    """Repository-level structural map capturing manifests, entry points, and CI files."""

    repo_id: str
    branch: str = "HEAD"
    commit_sha: str | None = None
    total_files: int
    total_lines: int = 0
    languages: list[LanguageStatSchema] = Field(default_factory=list)
    manifests: list[dict[str, Any]] = Field(default_factory=list)
    entry_points: list[str] = Field(default_factory=list)
    docker_and_ci: list[str] = Field(default_factory=list)
    file_tree: list[str] = Field(default_factory=list)
    diagrams: RepoDiagramsSchema | None = None
    start_reading: list[StartReadingStepSchema] = Field(default_factory=list)


class ExplainItemRequest(BaseModel):
    """Request payload for on-demand single file or folder explanation."""

    path: str = Field(min_length=1, description="Relative path of the file or directory")
    target_type: Literal["file", "dir"] = Field(
        default="file",
        description="Whether `path` refers to a single file or a directory",
    )


class ExplainItemResponse(BaseModel):
    """Grounded technical summary for a single clicked file or folder."""

    repo_id: str
    path: str
    target_type: Literal["file", "dir"]
    summary: str
    key_symbols: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    citations: list[CitationSchema] = Field(default_factory=list)
    source: Literal["claude", "structural"] = "structural"
    model: str = ""


class ExplainRequest(BaseModel):
    """Payload for triggering or refreshing a repository explanation."""

    force: bool = Field(
        default=False,
        description="When True, bypass cached explanation and regenerate via Claude",
    )


class TechStackItemSchema(BaseModel):
    """A technology, framework, or library identified in the repository."""

    name: str
    category: str = "General"
    details: str = ""
    citation: str = ""


class ArchitectureComponentSchema(BaseModel):
    """A major architectural module or subsystem."""

    name: str
    responsibility: str = ""
    files: list[str] = Field(default_factory=list)


class ArchitectureSchema(BaseModel):
    """High-level architectural description and component breakdown."""

    overview: str = ""
    components: list[ArchitectureComponentSchema] = Field(default_factory=list)
    data_flow: str = ""


class RunStepSchema(BaseModel):
    """An individual step for running or testing the repository locally."""

    title: str
    command: str = ""
    notes: str = ""
    citation: str = ""


class NotableDependencySchema(BaseModel):
    """An important library or package declared in repository manifests."""

    name: str
    version: str = ""
    purpose: str = ""
    citation: str = ""


class HowToRunSchema(BaseModel):
    """Setup instructions and execution steps grounded in repository files."""

    prerequisites: list[str] = Field(default_factory=list)
    env_vars: list[str] = Field(default_factory=list)
    steps: list[RunStepSchema] = Field(default_factory=list)


class KeyModuleSchema(BaseModel):
    """Highlighted source file/module with line range for quick inspection."""

    file_path: str
    start_line: int = 1
    end_line: int = 1
    title: str
    description: str = ""


class RepoExplanationResponse(BaseModel):
    """Comprehensive RAG-grounded explanation of an indexed repository."""

    repo_id: str
    summary: str
    tech_stack: list[TechStackItemSchema] = Field(default_factory=list)
    architecture: ArchitectureSchema
    folder_structure_summary: str = ""
    how_to_run: HowToRunSchema
    key_modules: list[KeyModuleSchema] = Field(default_factory=list)
    notable_dependencies: list[NotableDependencySchema] = Field(default_factory=list)
    start_reading: list[StartReadingStepSchema] = Field(default_factory=list)
    diagrams: RepoDiagramsSchema = Field(default_factory=RepoDiagramsSchema)
    suggested_questions: list[str] = Field(default_factory=list)
    citations: list[CitationSchema] = Field(default_factory=list)
    model: str
    cached: bool = False
