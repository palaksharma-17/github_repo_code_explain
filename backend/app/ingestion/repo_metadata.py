"""Persistent repository metadata, file manifests, folder trees, and cached explanations."""

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.chunking.code_chunker import detect_language
from app.core.domain import RepoFile
from app.ingestion.github_client import parse_repo_url


def build_folder_tree(files: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a nested directory/file tree structure from a flat file manifest."""
    root: dict[str, Any] = {
        "name": "/",
        "path": "",
        "type": "dir",
        "children": [],
    }
    dir_map: dict[str, dict[str, Any]] = {"": root}

    for entry in sorted(files, key=lambda item: str(item.get("path", ""))):
        raw_path = str(entry.get("path", "")).strip("/")
        if not raw_path:
            continue
        parts = raw_path.split("/")
        parent_path = ""
        for idx, part in enumerate(parts):
            is_last = idx == len(parts) - 1
            current_path = f"{parent_path}/{part}" if parent_path else part
            parent_node = dir_map[parent_path]

            if is_last:
                parent_node["children"].append(
                    {
                        "name": part,
                        "path": current_path,
                        "type": "file",
                        "language": entry.get("language", detect_language(current_path)),
                        "lines": int(entry.get("lines", 0)),
                        "size_bytes": int(entry.get("size_bytes", 0)),
                    }
                )
            else:
                if current_path not in dir_map:
                    dir_node: dict[str, Any] = {
                        "name": part,
                        "path": current_path,
                        "type": "dir",
                        "children": [],
                    }
                    dir_map[current_path] = dir_node
                    parent_node["children"].append(dir_node)
                parent_path = current_path

    def _sort_node(node: dict[str, Any]) -> None:
        if node.get("type") != "dir":
            return
        children = node.get("children", [])
        children.sort(
            key=lambda c: (0 if c.get("type") == "dir" else 1, str(c.get("name", "")).lower())
        )
        for child in children:
            _sort_node(child)

    _sort_node(root)
    return root


def compute_language_stats(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate file counts by detected language."""
    counter: Counter[str] = Counter()
    for entry in files:
        lang = str(entry.get("language") or detect_language(str(entry.get("path", ""))))
        counter[lang] += 1
    return [{"language": lang, "files": count} for lang, count in counter.most_common()]


class RepoMetadataStore:
    """Disk-backed JSON store for repository metadata, file manifests, and cached explanations."""

    def __init__(self, base_dir: str | Path = "./chroma_data") -> None:
        self.base_dir = Path(base_dir)
        self.meta_dir = self.base_dir / "meta"
        self.files_dir = self.base_dir / "files"

    def _meta_path(self, repo_id: str) -> Path:
        owner, repo = parse_repo_url(repo_id)
        safe_name = f"{owner}__{repo}.json"
        return self.meta_dir / safe_name

    def _read_json(self, path: Path) -> dict[str, Any] | None:
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (OSError, json.JSONDecodeError):
            return None

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def save_repo_metadata(
        self,
        repo_id: str,
        files: list[RepoFile],
        chunks_indexed: int,
        duration_seconds: float,
        default_branch: str = "HEAD",
        preserve_explanation: bool = False,
        commit_sha: str | None = None,
        total_bytes: int | None = None,
        truncated: bool = False,
        truncation_reason: str | None = None,
        repo_map: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Persist repository indexing stats, commit SHA, truncation flags, and file manifest."""
        existing = self.get_repo_metadata(repo_id) if preserve_explanation else None
        manifest = [
            {
                "path": f.path,
                "size_bytes": f.size_bytes,
                "language": detect_language(f.path),
                "lines": len(f.content.splitlines()) if f.content else 0,
            }
            for f in files
        ]
        computed_bytes = (
            total_bytes if total_bytes is not None else sum(int(f.size_bytes) for f in files)
        )
        record: dict[str, Any] = {
            "repo_id": repo_id,
            "default_branch": default_branch or "HEAD",
            "commit_sha": commit_sha,
            "files_indexed": len(files),
            "chunks_indexed": chunks_indexed,
            "total_bytes": computed_bytes,
            "truncated": truncated,
            "truncation_reason": truncation_reason,
            "duration_seconds": duration_seconds,
            "indexed_at": datetime.now(UTC).isoformat(),
            "files": manifest,
            "repo_map": (
                repo_map
                if repo_map is not None
                else (existing.get("repo_map") if existing else None)
            ),
            "explanation": existing.get("explanation") if existing else None,
        }
        self._write_json(self._meta_path(repo_id), record)
        return record

    def get_repo_metadata(self, repo_id: str) -> dict[str, Any] | None:
        """Load persisted metadata for a repository, scanning cached files if needed."""
        record = self._read_json(self._meta_path(repo_id))
        if record is not None:
            return record

        # Fallback for repositories seeded directly into files/ without meta JSON
        repo_files_root = self.files_dir / repo_id
        if not repo_files_root.is_dir():
            return None

        manifest: list[dict[str, Any]] = []
        for file_path in sorted(repo_files_root.rglob("*")):
            if not file_path.is_file():
                continue
            rel_path = file_path.relative_to(repo_files_root).as_posix()
            try:
                text = file_path.read_text(encoding="utf-8", errors="replace")
                size_bytes = file_path.stat().st_size
            except OSError:
                continue
            manifest.append(
                {
                    "path": rel_path,
                    "size_bytes": size_bytes,
                    "language": detect_language(rel_path),
                    "lines": len(text.splitlines()) if text else 0,
                }
            )

        if not manifest:
            return None

        return {
            "repo_id": repo_id,
            "default_branch": "HEAD",
            "commit_sha": None,
            "files_indexed": len(manifest),
            "chunks_indexed": 0,
            "total_bytes": sum(int(m["size_bytes"]) for m in manifest),
            "truncated": False,
            "truncation_reason": None,
            "duration_seconds": 0.0,
            "indexed_at": None,
            "files": manifest,
            "explanation": None,
        }

    def save_explanation(self, repo_id: str, explanation: dict[str, Any]) -> None:
        """Cache a generated repository explanation in the repo's metadata record."""
        record = self.get_repo_metadata(repo_id) or {
            "repo_id": repo_id,
            "default_branch": "HEAD",
            "files_indexed": 0,
            "chunks_indexed": 0,
            "duration_seconds": 0.0,
            "indexed_at": datetime.now(UTC).isoformat(),
            "files": [],
        }
        record["explanation"] = explanation
        self._write_json(self._meta_path(repo_id), record)

    def get_explanation(self, repo_id: str) -> dict[str, Any] | None:
        """Return cached repository explanation if present."""
        record = self.get_repo_metadata(repo_id)
        if not record:
            return None
        explanation = record.get("explanation")
        return explanation if isinstance(explanation, dict) else None

    def get_repo_map(self, repo_id: str) -> dict[str, Any] | None:
        """Return persisted repository structural map if present."""
        record = self.get_repo_metadata(repo_id)
        if not record:
            return None
        repo_map = record.get("repo_map")
        return repo_map if isinstance(repo_map, dict) else None

    def list_repos(self) -> list[dict[str, Any]]:
        """List all repositories known in metadata or cached file storage."""
        repos_by_id: dict[str, dict[str, Any]] = {}

        if self.meta_dir.is_dir():
            for meta_file in sorted(self.meta_dir.glob("*.json")):
                record = self._read_json(meta_file)
                if record and isinstance(record.get("repo_id"), str):
                    repo_id = record["repo_id"]
                    repos_by_id[repo_id] = {
                        "repo_id": repo_id,
                        "files_indexed": int(record.get("files_indexed", 0)),
                        "chunks_indexed": int(record.get("chunks_indexed", 0)),
                        "duration_seconds": float(record.get("duration_seconds", 0.0)),
                        "indexed_at": record.get("indexed_at"),
                        "has_explanation": isinstance(record.get("explanation"), dict),
                    }

        if self.files_dir.is_dir():
            for owner_dir in sorted(self.files_dir.iterdir()):
                if not owner_dir.is_dir():
                    continue
                for repo_dir in sorted(owner_dir.iterdir()):
                    if not repo_dir.is_dir():
                        continue
                    repo_id = f"{owner_dir.name}/{repo_dir.name}"
                    if repo_id not in repos_by_id:
                        meta = self.get_repo_metadata(repo_id)
                        if meta:
                            repos_by_id[repo_id] = {
                                "repo_id": repo_id,
                                "files_indexed": int(meta.get("files_indexed", 0)),
                                "chunks_indexed": int(meta.get("chunks_indexed", 0)),
                                "duration_seconds": float(meta.get("duration_seconds", 0.0)),
                                "indexed_at": meta.get("indexed_at"),
                                "has_explanation": False,
                            }

        return sorted(
            repos_by_id.values(),
            key=lambda item: (item.get("indexed_at") or "", item["repo_id"]),
            reverse=True,
        )

    def delete_repo(self, repo_id: str) -> None:
        """Delete persisted metadata for a repository."""
        try:
            meta_path = self._meta_path(repo_id)
            if meta_path.is_file():
                meta_path.unlink()
        except (ValueError, OSError):
            pass
