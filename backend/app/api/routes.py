"""API route endpoints for repository indexing, status, questioning (RAG), and deletion."""

import posixpath
import re

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.api.dependencies import (
    get_explain_service,
    get_indexing_service,
    get_metadata_store,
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
    ExplainItemRequest,
    ExplainItemResponse,
    ExplainRequest,
    FileContentResponse,
    FileTreeNodeSchema,
    LanguageStatSchema,
    RepoExplanationResponse,
    RepoListItemSchema,
    RepoListResponse,
    RepoMapResponse,
    RepoTreeResponse,
    StatusResponse,
)
from app.generation.claude_llm import LLMError
from app.ingestion.github_client import (
    parse_repo_url,
    parse_repo_url_with_branch,
)
from app.ingestion.indexing_service import IndexingService
from app.ingestion.repo_metadata import (
    RepoMetadataStore,
    build_folder_tree,
    compute_language_stats,
)
from app.ingestion.state import ACTIVE_INDEX_STATUSES, IndexStateTracker, IndexStatus
from app.retrieval.explain_service import RepoExplainService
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


def _ensure_repo_ready(
    canonical_id: str,
    state_tracker: IndexStateTracker,
    vector_store: BaseVectorStore,
    pending_message: str,
) -> None:
    """Verify repository is not actively indexing/failed and exists in vector store."""
    record = state_tracker.get(canonical_id)
    if record:
        if record.status in ACTIVE_INDEX_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=pending_message,
            )
        if record.status == IndexStatus.FAILED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Repository indexing failed: {record.error_message}",
            )

    if not vector_store.repo_exists(canonical_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Repository '{canonical_id}' has not been indexed yet. Please index it first.",
        )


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

    def _on_progress(stage: IndexStatus, progress: int, message: str) -> None:
        state_tracker.update_progress(
            repo_id=repo_id,
            status=stage,
            progress=progress,
            message=message,
        )

    try:
        result = await indexing_service.index_repository(
            repo_url=repo_url,
            force=force,
            progress_callback=_on_progress,
        )
        completion_msg = (
            f"Skipped re-indexing: commit {result.commit_sha[:7]} is already indexed."
            if result.already_indexed and result.commit_sha
            else (
                f"Indexed {result.files_indexed} files into {result.chunks_indexed} chunks."
                if not result.truncated
                else (
                    f"Indexed {result.files_indexed} files into {result.chunks_indexed} chunks "
                    "(truncated by repository limits)."
                )
            )
        )
        state_tracker.mark_completed(
            repo_id=repo_id,
            files_indexed=result.files_indexed,
            chunks_indexed=result.chunks_indexed,
            commit_sha=result.commit_sha,
            branch=result.branch,
            total_bytes=result.total_bytes,
            truncated=result.truncated,
            truncation_reason=result.truncation_reason,
            message=completion_msg,
        )
    except Exception as err:
        state_tracker.mark_failed(repo_id=repo_id, error_message=str(err))


@router.get(
    "",
    response_model=RepoListResponse,
    status_code=status.HTTP_200_OK,
    summary="List indexed repositories",
)
def list_repositories(
    metadata_store: RepoMetadataStore = Depends(get_metadata_store),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> RepoListResponse:
    """Return all repositories stored in metadata and/or the vector store."""
    items_by_id: dict[str, RepoListItemSchema] = {}
    for entry in metadata_store.list_repos():
        repo_id = str(entry["repo_id"])
        if vector_store.repo_exists(repo_id):
            chunk_count = vector_store.count_chunks(repo_id)
            meta = metadata_store.get_repo_metadata(repo_id)
            items_by_id[repo_id] = RepoListItemSchema(
                repo_id=repo_id,
                commit_sha=meta.get("commit_sha") if meta else None,
                files_indexed=int(entry.get("files_indexed", 0)),
                chunks_indexed=chunk_count or int(entry.get("chunks_indexed", 0)),
                truncated=bool(meta.get("truncated", False)) if meta else False,
                duration_seconds=float(entry.get("duration_seconds", 0.0)),
                indexed_at=entry.get("indexed_at"),
                has_explanation=bool(entry.get("has_explanation", False)),
            )

    list_fn = getattr(vector_store, "list_repos", None)
    if callable(list_fn):
        for repo_id in list_fn():
            if repo_id not in items_by_id:
                items_by_id[repo_id] = RepoListItemSchema(
                    repo_id=repo_id,
                    chunks_indexed=vector_store.count_chunks(repo_id),
                )

    return RepoListResponse(repos=list(items_by_id.values()))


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
    metadata_store: RepoMetadataStore = Depends(get_metadata_store),
) -> CreateRepoResponse:
    """Validate repository URL, initiate background indexing, and return tracking status."""
    try:
        owner, repo, requested_branch = parse_repo_url_with_branch(request.url)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    repo_id = f"{owner}/{repo}"

    # If already indexed and force not requested (and same branch), return ready immediately
    if not request.force and vector_store.repo_exists(repo_id):
        chunk_count = vector_store.count_chunks(repo_id)
        meta = metadata_store.get_repo_metadata(repo_id)
        existing_branch = meta.get("default_branch") if meta else None
        if requested_branch is None or existing_branch == requested_branch:
            files_count = int(meta.get("files_indexed", 0)) if meta else 0
            commit_sha = meta.get("commit_sha") if meta else None
            total_bytes = int(meta.get("total_bytes", 0)) if meta else 0
            truncated = bool(meta.get("truncated", False)) if meta else False
            trunc_reason = meta.get("truncation_reason") if meta else None
            state_tracker.mark_completed(
                repo_id,
                files_indexed=files_count,
                chunks_indexed=chunk_count,
                commit_sha=commit_sha,
                branch=existing_branch,
                total_bytes=total_bytes,
                truncated=truncated,
                truncation_reason=trunc_reason,
                message=f"Repository '{repo_id}' is already indexed ({chunk_count} chunks).",
            )
            return CreateRepoResponse(
                repo_id=repo_id,
                status=IndexStatus.READY,
                progress=100,
                commit_sha=commit_sha,
                branch=existing_branch,
                message=f"Repository '{repo_id}' is already indexed ({chunk_count} chunks).",
            )

    # Queue background ingestion job
    state_tracker.start_indexing(
        repo_id,
        branch=requested_branch,
        message=f"Queued '{repo_id}' for ingestion.",
    )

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
        status=IndexStatus.QUEUED,
        progress=0,
        branch=requested_branch,
        message=f"Ingestion queued for repository '{repo_id}'.",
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
    metadata_store: RepoMetadataStore = Depends(get_metadata_store),
) -> StatusResponse:
    """Return the IndexStatus, progress percentage, commit SHA, and statistics."""
    canonical_id = _parse_repo_id(repo_id)

    record = state_tracker.get(canonical_id)
    if record:
        return StatusResponse(
            repo_id=canonical_id,
            status=record.status,
            progress=record.progress,
            message=record.message,
            commit_sha=record.commit_sha,
            branch=record.branch,
            files_indexed=record.files_indexed,
            chunks_indexed=record.chunks_indexed,
            total_bytes=record.total_bytes,
            truncated=record.truncated,
            truncation_reason=record.truncation_reason,
            duration_seconds=record.duration_seconds,
            error=record.error_message,
        )

    # Check if previously persisted in vector store and metadata store
    if vector_store.repo_exists(canonical_id):
        count = vector_store.count_chunks(canonical_id)
        meta = metadata_store.get_repo_metadata(canonical_id)
        files_indexed = int(meta.get("files_indexed", 0)) if meta else 0
        duration = float(meta.get("duration_seconds", 0.0)) if meta else 0.0
        return StatusResponse(
            repo_id=canonical_id,
            status=IndexStatus.READY,
            progress=100,
            message=f"Ready ({count} chunks indexed).",
            commit_sha=meta.get("commit_sha") if meta else None,
            branch=meta.get("default_branch") if meta else None,
            files_indexed=files_indexed,
            chunks_indexed=count,
            total_bytes=int(meta.get("total_bytes", 0)) if meta else 0,
            truncated=bool(meta.get("truncated", False)) if meta else False,
            truncation_reason=meta.get("truncation_reason") if meta else None,
            duration_seconds=duration,
        )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Repository '{canonical_id}' has not been submitted or indexed.",
    )


@router.get(
    "/{repo_id:path}/tree",
    response_model=RepoTreeResponse,
    status_code=status.HTTP_200_OK,
    summary="Get indexed repository folder structure and language stats",
)
def get_repository_tree(
    repo_id: str,
    indexing_service: IndexingService = Depends(get_indexing_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> RepoTreeResponse:
    """Return the nested folder tree and language breakdown of an indexed repository."""
    canonical_id = _parse_repo_id(repo_id)
    _ensure_repo_ready(
        canonical_id,
        state_tracker,
        vector_store,
        pending_message=(
            f"Repository '{canonical_id}' is currently indexing. "
            "Please wait until indexing finishes before inspecting its folder tree."
        ),
    )

    manifest = indexing_service.get_repo_files_manifest(canonical_id)
    tree_dict = build_folder_tree(manifest)
    languages = [
        LanguageStatSchema(language=item["language"], files=item["files"])
        for item in compute_language_stats(manifest)
    ]
    return RepoTreeResponse(
        repo_id=canonical_id,
        total_files=len(manifest),
        languages=languages,
        tree=FileTreeNodeSchema.model_validate(tree_dict),
    )


@router.get(
    "/{repo_id:path}/map",
    response_model=RepoMapResponse,
    status_code=status.HTTP_200_OK,
    summary="Get indexed repository structural map",
)
def get_repository_map(
    repo_id: str,
    indexing_service: IndexingService = Depends(get_indexing_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
    metadata_store: RepoMetadataStore = Depends(get_metadata_store),
) -> RepoMapResponse:
    """Return the repo-level map (languages, manifests, entry points, Docker/CI, file tree)."""
    canonical_id = _parse_repo_id(repo_id)
    _ensure_repo_ready(
        canonical_id,
        state_tracker,
        vector_store,
        pending_message=(
            f"Repository '{canonical_id}' is currently indexing. "
            "Please wait until indexing finishes before inspecting its repository map."
        ),
    )

    repo_map = metadata_store.get_repo_map(canonical_id)
    if repo_map is not None:
        return RepoMapResponse.model_validate(repo_map)

    manifest = indexing_service.get_repo_files_manifest(canonical_id)
    meta = metadata_store.get_repo_metadata(canonical_id)
    languages = [
        LanguageStatSchema(language=item["language"], files=item["files"])
        for item in compute_language_stats(manifest)
    ]
    return RepoMapResponse(
        repo_id=canonical_id,
        branch=str(meta.get("default_branch", "HEAD")) if meta else "HEAD",
        commit_sha=meta.get("commit_sha") if meta else None,
        total_files=len(manifest),
        total_lines=sum(int(item.get("lines", 0)) for item in manifest),
        languages=languages,
        file_tree=[str(item.get("path", "")) for item in manifest if item.get("path")][:200],
    )


@router.get(
    "/{repo_id:path}/explain",
    response_model=RepoExplanationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get RAG-generated repository explanation",
)
async def get_repository_explanation(
    repo_id: str,
    force: bool = False,
    explain_service: RepoExplainService = Depends(get_explain_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> RepoExplanationResponse:
    """Return a structured summary, tech stack, architecture, run guide, and key modules."""
    canonical_id = _parse_repo_id(repo_id)
    _ensure_repo_ready(
        canonical_id,
        state_tracker,
        vector_store,
        pending_message=(
            f"Repository '{canonical_id}' is currently indexing. "
            "Explanation will be generated once indexing completes."
        ),
    )

    try:
        result = await explain_service.explain_repository(canonical_id, force=force)
        return RepoExplanationResponse.model_validate(result)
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


@router.post(
    "/{repo_id:path}/explain",
    response_model=RepoExplanationResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate or regenerate RAG-grounded repository explanation",
)
async def generate_repository_explanation(
    repo_id: str,
    request: ExplainRequest | None = None,
    explain_service: RepoExplainService = Depends(get_explain_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> RepoExplanationResponse:
    """Trigger generation or refresh of the repository explanation."""
    canonical_id = _parse_repo_id(repo_id)
    _ensure_repo_ready(
        canonical_id,
        state_tracker,
        vector_store,
        pending_message=(
            f"Repository '{canonical_id}' is currently indexing. "
            "Explanation will be available once indexing completes."
        ),
    )

    force_refresh = request.force if request else False
    try:
        result = await explain_service.explain_repository(canonical_id, force=force_refresh)
        return RepoExplanationResponse.model_validate(result)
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


@router.post(
    "/{repo_id:path}/explain-item",
    response_model=ExplainItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Explain a single indexed file or folder on click",
)
async def explain_repository_item(
    repo_id: str,
    request: ExplainItemRequest,
    explain_service: RepoExplainService = Depends(get_explain_service),
    state_tracker: IndexStateTracker = Depends(get_state_tracker),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> ExplainItemResponse:
    """Explain an individual indexed file or folder using AST/RAG/Claude context."""
    canonical_id = _parse_repo_id(repo_id)
    sanitized_path = _validate_and_sanitize_path(request.path)
    _ensure_repo_ready(
        canonical_id,
        state_tracker,
        vector_store,
        pending_message=(
            f"Repository '{canonical_id}' is currently indexing. "
            "Please wait until indexing finishes before inspecting modules."
        ),
    )

    try:
        result = await explain_service.explain_item(
            canonical_id,
            path=sanitized_path,
            target_type=request.target_type,
        )
        return ExplainItemResponse.model_validate(result)
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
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
    _ensure_repo_ready(
        canonical_id,
        state_tracker,
        vector_store,
        pending_message=(
            f"Repository '{canonical_id}' is currently indexing. "
            "Please wait until indexing finishes before requesting file content."
        ),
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
    _ensure_repo_ready(
        canonical_id,
        state_tracker,
        vector_store,
        pending_message=(
            f"Repository '{canonical_id}' is currently indexing. "
            "Please wait until indexing finishes before asking questions."
        ),
    )

    history_payload = [{"role": msg.role, "content": msg.content} for msg in request.history]

    # Check if client requested streaming
    wants_stream = request.stream or (accept and "text/event-stream" in accept.lower())

    if wants_stream:
        generator = (
            query_service.stream_question(
                repo_url_or_id=canonical_id,
                question=request.question,
                top_k=request.top_k,
                history=history_payload,
            )
            if history_payload
            else query_service.stream_question(
                repo_url_or_id=canonical_id,
                question=request.question,
                top_k=request.top_k,
            )
        )
        return StreamingResponse(
            generator,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    try:
        response = (
            await query_service.answer_question(
                repo_url_or_id=canonical_id,
                question=request.question,
                top_k=request.top_k,
                history=history_payload,
            )
            if history_payload
            else await query_service.answer_question(
                repo_url_or_id=canonical_id,
                question=request.question,
                top_k=request.top_k,
            )
        )

        citations_schema = [
            CitationSchema(
                file_path=c.file_path,
                start_line=c.start_line,
                end_line=c.end_line,
                label=c.label,
                snippet=c.snippet,
                commit_sha=c.commit_sha,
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
