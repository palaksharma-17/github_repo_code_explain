"""ChromaDB implementation of BaseVectorStore for local vector persistence."""

from collections.abc import Mapping, Sequence
from typing import Any

import chromadb
from chromadb.api import ClientAPI
from chromadb.api.models.Collection import Collection
from chromadb.api.types import IncludeEnum
from chromadb.config import Settings as ChromaSettings

from app.core.domain import CodeChunk, RetrievalResult
from app.vectorstore.base import BaseVectorStore


class ChromaVectorStore(BaseVectorStore):
    """Local vector store implementation backed by ChromaDB."""

    def __init__(
        self,
        persist_dir: str | None = None,
        collection_name: str = "github_code_chunks",
        client: ClientAPI | None = None,
    ) -> None:
        chroma_settings = ChromaSettings(anonymized_telemetry=False)
        if client is not None:
            self._client = client
        elif persist_dir is not None:
            self._client = chromadb.PersistentClient(path=persist_dir, settings=chroma_settings)
        else:
            self._client = chromadb.EphemeralClient(settings=chroma_settings)

        self._collection_name = collection_name
        self._collection: Collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    @property
    def collection(self) -> Collection:
        """Access the underlying Chroma collection."""
        return self._collection

    def add_chunks(
        self,
        chunks: list[CodeChunk],
        embeddings: list[list[float]],
    ) -> None:
        """Upsert code chunks and embeddings in batches."""
        if not chunks:
            return

        if len(chunks) != len(embeddings):
            raise ValueError(
                f"Chunks count ({len(chunks)}) does not match embeddings count ({len(embeddings)})"
            )

        batch_size = 500
        for i in range(0, len(chunks), batch_size):
            batch_chunks = chunks[i : i + batch_size]
            batch_embeddings = embeddings[i : i + batch_size]

            ids = [chunk.chunk_id for chunk in batch_chunks]
            documents = [chunk.content for chunk in batch_chunks]
            metadatas: list[Mapping[str, str | int | float | bool]] = [
                {
                    "repo_id": chunk.repo_id,
                    "file_path": chunk.file_path,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "language": chunk.language,
                    "commit_sha": chunk.commit_sha or "",
                    "chunk_type": chunk.chunk_type,
                }
                for chunk in batch_chunks
            ]
            embeddings_payload: list[Sequence[float] | Sequence[int]] = list(batch_embeddings)

            self._collection.upsert(
                ids=ids,
                documents=documents,
                embeddings=embeddings_payload,
                metadatas=metadatas,
            )

    @staticmethod
    def _chunk_from_record(
        repo_id: str,
        content: str,
        meta: Mapping[str, Any] | None,
    ) -> CodeChunk:
        """Reconstruct a CodeChunk domain instance from Chroma document + metadata."""
        meta_dict = meta if isinstance(meta, Mapping) else {}
        raw_sha = meta_dict.get("commit_sha", "")
        commit_sha = str(raw_sha) if raw_sha else None
        chunk_type = str(meta_dict.get("chunk_type", "code_window") or "code_window")
        return CodeChunk(
            repo_id=str(meta_dict.get("repo_id", repo_id)),
            file_path=str(meta_dict.get("file_path", "")),
            start_line=int(meta_dict.get("start_line", 1)),
            end_line=int(meta_dict.get("end_line", 1)),
            content=content,
            language=str(meta_dict.get("language", "text")),
            commit_sha=commit_sha,
            chunk_type=chunk_type,
        )

    def search(
        self,
        query_embedding: list[float],
        repo_id: str,
        limit: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievalResult]:
        """Query relevant code chunks scoped to a repository."""
        where_clause: dict[str, Any] = {"repo_id": repo_id}
        if filters:
            where_clause = {"$and": [{"repo_id": repo_id}, filters]}

        # If collection is empty, return empty list
        total_count = self._collection.count()
        if total_count == 0 or limit <= 0:
            return []

        query_payload: list[Sequence[float] | Sequence[int]] = [query_embedding]
        results = self._collection.query(
            query_embeddings=query_payload,
            n_results=min(limit, total_count),
            where=where_clause,
            include=[IncludeEnum.documents, IncludeEnum.metadatas, IncludeEnum.distances],
        )

        ids_list = results["ids"][0] if results.get("ids") else []
        docs_raw = results.get("documents")
        docs_list = docs_raw[0] if docs_raw else []
        metas_raw = results.get("metadatas")
        metas_list = metas_raw[0] if metas_raw else []
        distances_raw = results.get("distances")
        distances_list = distances_raw[0] if distances_raw else []

        retrieval_results: list[RetrievalResult] = []
        for i, _ in enumerate(ids_list):
            content = str(docs_list[i]) if i < len(docs_list) else ""
            meta = metas_list[i] if i < len(metas_list) else {}
            dist = float(distances_list[i]) if i < len(distances_list) else 0.0

            # Convert cosine distance (0 to 2) to similarity score in [0.0, 2.0]
            score = round(max(0.0, min(2.0, 1.0 - (dist / 2.0))), 4)
            chunk = self._chunk_from_record(repo_id, content, meta)
            retrieval_results.append(RetrievalResult(chunk=chunk, score=score))

        return retrieval_results

    def delete_repo(self, repo_id: str) -> None:
        """Delete all chunks for a given repository."""
        self._collection.delete(where={"repo_id": repo_id})

    def repo_exists(self, repo_id: str) -> bool:
        """Check if chunks for this repository exist in the store."""
        res = self._collection.get(where={"repo_id": repo_id}, limit=1)
        return len(res.get("ids", [])) > 0

    def count_chunks(self, repo_id: str | None = None) -> int:
        """Count chunks stored, optionally scoped to a repository."""
        if repo_id:
            res = self._collection.get(where={"repo_id": repo_id})
            return len(res.get("ids", []))
        return self._collection.count()

    def list_repos(self) -> list[str]:
        """Return sorted distinct repository identifiers stored in ChromaDB."""
        if self._collection.count() == 0:
            return []
        res = self._collection.get(include=[IncludeEnum.metadatas])
        metas = res.get("metadatas") or []
        repos = {
            str(meta["repo_id"]) for meta in metas if isinstance(meta, dict) and meta.get("repo_id")
        }
        return sorted(repos)

    def get_repo_chunks(self, repo_id: str) -> list[CodeChunk]:
        """Return all stored CodeChunk records for a repository (for BM25 hybrid search)."""
        if self._collection.count() == 0:
            return []
        res = self._collection.get(
            where={"repo_id": repo_id},
            include=[IncludeEnum.documents, IncludeEnum.metadatas],
        )
        ids_list = res.get("ids") or []
        docs_list = res.get("documents") or []
        metas_list = res.get("metadatas") or []

        chunks: list[CodeChunk] = []
        for i, _ in enumerate(ids_list):
            content = str(docs_list[i]) if i < len(docs_list) else ""
            meta = metas_list[i] if i < len(metas_list) else {}
            chunks.append(self._chunk_from_record(repo_id, content, meta))
        return chunks

    def get_repo_map(self, repo_id: str) -> CodeChunk | None:
        """Fetch the repository-level structural map chunk if indexed."""
        res = self._collection.get(
            where={"$and": [{"repo_id": repo_id}, {"chunk_type": "repo_map"}]},
            limit=1,
            include=[IncludeEnum.documents, IncludeEnum.metadatas],
        )
        ids = res.get("ids") or []
        if not ids:
            return None
        docs = res.get("documents") or []
        metas = res.get("metadatas") or []
        content = str(docs[0]) if docs else ""
        meta = metas[0] if metas and isinstance(metas[0], dict) else {}
        return self._chunk_from_record(repo_id, content, meta)
