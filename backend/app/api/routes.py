"""API route endpoints for repository indexing, status, questioning (RAG), and deletion."""

import posixpath
import re

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.api.dependencies import (
    get_indexing_service,
    get_query_service,
    get_state_tracker,
    get_vector_store,
)
from app.api.schemas import (
    AskRequest,
    AskResponse,
    CitationSchema,
    CreateRepoRequest,
    CreateRepoResponse,
    FileContentResponse,
    StatusResponse,
)
from app.generation.claude_llm import LLMError
from app.ingestion.github_client import (
    parse_repo_url,
)
from app.ingestion.indexing_service import IndexingService
from app.ingestion.state import IndexStateTracker, IndexStatus
from app.retrieval.query_service import QueryService, RepositoryNotIndexedError
from app.vectorstore.base import BaseVectorStore

router = APIRouter(prefix="/repos", tags=["Repositories"])


def _parse_repo_id(raw_id: str) -> str:
    """Normalize input path parameter into 'owner/repo' format."""
    try:
        owner, repo = parse_repo_url(raw_id)
        return f"{owner}/{repo}"
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err


def _validate_and_sanitize_path(raw_path: str) -> str:
    """Validate and sanitize a requested file path against traversal and injection attacks."""
    if not raw_path or not raw_path.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File path parameter 'path' must not be empty.",
        )

    # Check for null bytes (raw and URL-encoded)
    if "\0" in raw_path or "%00" in raw_path.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Null bytes are prohibited in file paths.",
        )

    # Reject backslashes to prevent Windows path escaping tricks
    if "\\" in raw_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path traversal or backslashes are not permitted in file paths.",
        )

    stripped = raw_path.strip()

    # Reject absolute paths and Windows drive letters
    if stripped.startswith("/") or re.match(r"^[a-zA-Z]:", stripped):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Absolute file paths are not permitted.",
        )

    # Normalize path using POSIX rules
    normalized = posixpath.normpath(stripped)

    # Check for traversal escape
    if normalized == ".." or normalized.startswith("../") or "/../" in f"/{normalized}/":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Path traversal sequence detected.",
        )

    # Verify no segment attempts directory escapes or sensitive system config access
    parts = normalized.split("/")
    for part in parts:
        if part in ("..", ".", ""):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid path segment detected.",
            )
        if part in (".git", ".env") or part.startswith(".env."):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Access to sensitive repository configuration files is restricted.",
            )

    return normalized


async def _execute_indexing_job(
    repo_url: str,
    repo_id: str,
    force: bool,
    indexing_service: IndexingService,
    state_tracker: IndexStateTracker,
) -> None:
    """Background task function to execute repository indexing asynchronously."""
    try:
        result = await indexing_service.index_repository(repo_url=repo_url, force=force)
        state_tracker.mark_completed(
            repo_id=repo_id,
            files_indexed=result.files_indexed,
            chunks_indexed=result.chunks_indexed,
        )
    except Exception as err:
        state_tracker.mark_failed(repo_id=repo_id, error_message=str(err))


@router.post(
    "",
    response_model=CreateRepoResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit a repository for indexing",
)
async def create_repository_index(
    request: CreateRepoRequest,
    background_tasks: BackgroundTasks,
    indexing_service: IndexingService = Depends(get_indexing_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> CreateRepoResponse:
    """Validate repository URL, initiate background indexing, and return tracking status."""
    try:
        owner, repo = parse_repo_url(request.url)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    repo_id = f"{owner}/{repo}"

    # If already indexed and force not requested, return completed immediately
    if not request.force and vector_store.repo_exists(repo_id):
        chunk_count = vector_store.count_chunks(repo_id)
        state_tracker.mark_completed(repo_id, files_indexed=0, chunks_indexed=chunk_count)
        return CreateRepoResponse(
            repo_id=repo_id,
            status=IndexStatus.COMPLETED,
            message=f"Repository '{repo_id}' is already indexed ({chunk_count} chunks).",
        )

    # Initialize indexing state
    state_tracker.start_indexing(repo_id)

    # Dispatch indexing job to background tasks
    background_tasks.add_task(
        _execute_indexing_job,
        repo_url=request.url,
        repo_id=repo_id,
        force=request.force,
        indexing_service=indexing_service,
        state_tracker=state_tracker,
    )

    return CreateRepoResponse(
        repo_id=repo_id,
        status=IndexStatus.INDEXING,
        message=f"Indexing started for repository '{repo_id}'.",
    )


@router.get(
    "/{repo_id:path}/status",
    response_model=StatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get repository indexing status",
)
def get_index_status(
    repo_id: str,
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> StatusResponse:
    """Return the IndexStatus and chunk statistics for a repository."""
    canonical_id = _parse_repo_id(repo_id)

    record = state_tracker.get(canonical_id)
    if record:
        return StatusResponse(
            repo_id=canonical_id,
            status=record.status,
            files_indexed=record.files_indexed,
            chunks_indexed=record.chunks_indexed,
            duration_seconds=record.duration_seconds,
            error=record.error_message,
        )

    # Check if previously persisted in vector store
    if vector_store.repo_exists(canonical_id):
        count = vector_store.count_chunks(canonical_id)
        return StatusResponse(
            repo_id=canonical_id,
            status=IndexStatus.COMPLETED,
            chunks_indexed=count,
        )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Repository '{canonical_id}' has not been submitted or indexed.",
    )


@router.get(
    "/{repo_id:path}/files",
    response_model=FileContentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get repository file content",
)
async def get_repository_file(
    repo_id: str,
    path: str,
    indexing_service: IndexingService = Depends(get_indexing_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> FileContentResponse:
    """Retrieve the text content of a file within an indexed repository.

    Includes path traversal validation and protection.
    """
    canonical_id = _parse_repo_id(repo_id)
    sanitized_path = _validate_and_sanitize_path(path)

    # Check state tracker for active indexing or failures
    record = state_tracker.get(canonical_id)
    if record:
        if record.status in (IndexStatus.PENDING, IndexStatus.INDEXING):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Repository '{canonical_id}' is currently indexing. "
                    "Please wait until indexing finishes before requesting file content."
                ),
            )
        if record.status == IndexStatus.FAILED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Repository indexing failed: {record.error_message}",
            )

    # Verify repository exists in vector store
    if not vector_store.repo_exists(canonical_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repository '{canonical_id}' has not been indexed yet. Please index it first.",
        )

    content = await indexing_service.get_file_content(canonical_id, sanitized_path)
    if content is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"File '{sanitized_path}' not found in repository '{canonical_id}'.",
        )

    lines_count = len(content.splitlines()) if content else 0

    return FileContentResponse(
        repo_id=canonical_id,
        path=sanitized_path,
        content=content,
        total_lines=lines_count,
    )


@router.post(
    "/{repo_id:path}/ask",
    response_model=AskResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask a technical question about the repository",
)
async def ask_question(
    repo_id: str,
    request: AskRequest,
    raw_request: Request,
    accept: str | None = Header(default=None),
    query_service: QueryService = Depends(get_query_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> AskResponse | StreamingResponse:
    """Answer technical questions using RAG with standard JSON or SSE streaming."""
    canonical_id = _parse_repo_id(repo_id)

    # Check state tracker for active indexing or failures
    record = state_tracker.get(canonical_id)
    if record:
        if record.status in (IndexStatus.PENDING, IndexStatus.INDEXING):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Repository '{canonical_id}' is currently indexing. "
                    "Please wait until indexing finishes before asking questions."
                ),
            )
        if record.status == IndexStatus.FAILED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Repository indexing failed: {record.error_message}",
            )

    # Verify repository exists in vector store
    if not vector_store.repo_exists(canonical_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repository '{canonical_id}' has not been indexed yet. Please index it first.",
        )

    # Check if client requested streaming
    wants_stream = request.stream or (accept and "text/event-stream" in accept.lower())

    if wants_stream:
        generator = query_service.stream_question(
            repo_url_or_id=canonical_id,
            question=request.question,
            top_k=request.top_k,
        )
        return StreamingResponse(generator, media_type="text/event-stream")

    try:
        response = await query_service.answer_question(
            repo_url_or_id=canonical_id,
            question=request.question,
            top_k=request.top_k,
        )

        citations_schema = [
            CitationSchema(
                file_path=c.file_path,
                start_line=c.start_line,
                end_line=c.end_line,
                label=c.label,
                snippet=c.snippet,
            )
            for c in response.citations
        ]

        return AskResponse(
            repo_id=response.repo_id,
            question=response.question,
            answer=response.answer,
            citations=citations_schema,
            model=response.model,
        )
    except RepositoryNotIndexedError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except LLMError as err:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(err),
        ) from err


@router.delete(
    "/{repo_id:path}",
    status_code=status.HTTP_200_OK,
    summary="Remove indexed repository",
)
def delete_repository(
    repo_id: str,
    indexing_service: IndexingService = Depends(get_indexing_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
) -> dict[str, str]:
    """Delete all indexed chunks and tracking state for a repository."""
    canonical_id = _parse_repo_id(repo_id)
    indexing_service.delete_repository(canonical_id)
    state_tracker.remove(canonical_id)
    return {"message": f"Repository '{canonical_id}' successfully removed from vector store."}
