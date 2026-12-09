"""Repo-level map document generator summarizing structure, manifests, entrypoints, and CI."""

import json
import posixpath
import re
import tomllib
from collections import Counter
from typing import Any

from app.chunking.code_chunker import detect_language
from app.core.domain import CodeChunk, RepoFile

REPO_MAP_FILE_PATH = "__repo_map__.md"

MANIFEST_BASENAMES: set[str] = {
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "setup.py",
    "setup.cfg",
    "go.mod",
    "cargo.toml",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "gemfile",
    "composer.json",
}

ENTRY_POINT_BASENAMES: set[str] = {
    "main.py",
    "app.py",
    "server.py",
    "manage.py",
    "wsgi.py",
    "asgi.py",
    "index.ts",
    "index.tsx",
    "index.js",
    "main.ts",
    "main.tsx",
    "main.js",
    "main.go",
    "main.rs",
    "lib.rs",
    "page.tsx",
    "layout.tsx",
}

DOCKER_CI_BASENAMES: set[str] = {
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
    "makefile",
    "jenkinsfile",
    ".gitlab-ci.yml",
}


def _extract_manifest_summary(file: RepoFile) -> dict[str, Any]:
    """Extract package name, scripts, and top dependencies from a manifest file."""
    basename = posixpath.basename(file.path.lower())
    summary: dict[str, Any] = {"path": file.path, "kind": basename, "dependencies": []}

    if basename == "package.json":
        try:
            data = json.loads(file.content)
            if isinstance(data, dict):
                if data.get("name"):
                    summary["name"] = str(data["name"])
                deps = list((data.get("dependencies") or {}).keys())
                dev_deps = list((data.get("devDependencies") or {}).keys())
                summary["dependencies"] = (deps + dev_deps)[:20]
                if isinstance(data.get("scripts"), dict):
                    summary["scripts"] = list(data["scripts"].keys())[:12]
                if data.get("main"):
                    summary["main"] = str(data["main"])
        except json.JSONDecodeError:
            pass
    elif basename == "pyproject.toml":
        try:
            data = tomllib.loads(file.content)
            project = data.get("project")
            if isinstance(project, dict):
                if project.get("name"):
                    summary["name"] = str(project["name"])
                deps = project.get("dependencies") or []
                summary["dependencies"] = [
                    re.split(r"[><=!~\[]", str(d), maxsplit=1)[0].strip() for d in deps[:20]
                ]
                scripts = project.get("scripts")
                if isinstance(scripts, dict):
                    summary["scripts"] = list(scripts.keys())[:12]
        except Exception:
            pass
    elif basename == "requirements.txt":
        deps = []
        for raw_line in file.content.splitlines():
            line = raw_line.strip()
            if not line or line.startswith(("#", "-")):
                continue
            pkg = re.split(r"[><=!~\[]", line, maxsplit=1)[0].strip()
            if pkg:
                deps.append(pkg)
        summary["dependencies"] = deps[:25]
    elif basename == "go.mod":
        mod_match = re.search(r"^module\s+(\S+)", file.content, re.MULTILINE)
        if mod_match:
            summary["name"] = mod_match.group(1)
        reqs = re.findall(
            r"^\s*([a-zA-Z0-9_.\-/]+\.[a-zA-Z0-9_.\-/]+)\s+v\S+",
            file.content,
            re.MULTILINE,
        )
        summary["dependencies"] = reqs[:20]
    elif basename == "cargo.toml":
        try:
            data = tomllib.loads(file.content)
            pkg = data.get("package")
            if isinstance(pkg, dict) and pkg.get("name"):
                summary["name"] = str(pkg["name"])
            cargo_deps = data.get("dependencies")
            if isinstance(cargo_deps, dict):
                summary["dependencies"] = list(cargo_deps.keys())[:20]
        except Exception:
            pass

    return summary


def _is_docker_or_ci(path: str) -> bool:
    """Return True if path is a container build file, Makefile, or CI workflow."""
    lower = path.lower()
    basename = posixpath.basename(lower)
    return (
        basename in DOCKER_CI_BASENAMES
        or basename.startswith("dockerfile.")
        or lower.startswith(".github/workflows/")
        or lower.startswith(".circleci/")
    )


def build_repo_map(
    repo_id: str,
    files: list[RepoFile],
    commit_sha: str | None = None,
    branch: str | None = None,
) -> tuple[CodeChunk, dict[str, Any]]:
    """Build a repo-level map CodeChunk and structured dict for retrieval & inspection."""
    lang_counts: Counter[str] = Counter()
    total_lines = 0
    manifests: list[dict[str, Any]] = []
    entry_points: list[str] = []
    docker_ci_files: list[str] = []
    file_tree_paths: list[str] = []

    for f in sorted(files, key=lambda item: item.path):
        file_tree_paths.append(f.path)
        line_count = len(f.content.splitlines()) if f.content else 0
        total_lines += line_count

        lang = detect_language(f.path)
        lower = f.path.lower()
        basename = posixpath.basename(lower)

        if basename == "dockerfile" or basename.startswith("dockerfile."):
            lang_counts["dockerfile"] += 1
        else:
            lang_counts[lang] += 1

        if basename in MANIFEST_BASENAMES:
            manifests.append(_extract_manifest_summary(f))
        if basename in ENTRY_POINT_BASENAMES or "/cmd/" in lower:
            entry_points.append(f.path)
        if _is_docker_or_ci(f.path):
            docker_ci_files.append(f.path)

    languages = [{"language": lang, "files": count} for lang, count in lang_counts.most_common()]

    map_dict: dict[str, Any] = {
        "repo_id": repo_id,
        "branch": branch or "HEAD",
        "commit_sha": commit_sha,
        "total_files": len(files),
        "total_lines": total_lines,
        "languages": languages,
        "manifests": manifests,
        "entry_points": entry_points[:25],
        "docker_and_ci": docker_ci_files[:25],
        "file_tree": file_tree_paths[:200],
    }

    from app.chunking.diagrams import build_code_diagrams, build_reading_guide

    map_dict["diagrams"] = build_code_diagrams(repo_id, files, repo_map=map_dict)
    map_dict["start_reading"] = build_reading_guide(files, repo_map=map_dict)

    # Format as concise Markdown map document for embedding & RAG context
    md_lines: list[str] = [
        f"# Repository Map: {repo_id}",
        f"- Branch: {branch or 'HEAD'}",
        f"- Commit SHA: {commit_sha or 'unknown'}",
        f"- Total Indexed Files: {len(files)} ({total_lines} lines)",
        "",
        "## Detected Languages",
    ]
    md_lines.extend(f"- {item['language']}: {item['files']} file(s)" for item in languages)

    if manifests:
        md_lines.extend(["", "## Package Manifests"])
        for m in manifests:
            deps_str = ", ".join(m.get("dependencies", [])[:12]) or "none parsed"
            name_str = f" ({m['name']})" if m.get("name") else ""
            md_lines.append(f"- `{m['path']}`{name_str}: deps=[{deps_str}]")
            if m.get("scripts"):
                md_lines.append(f"  - scripts: {', '.join(m['scripts'])}")

    if entry_points:
        md_lines.extend(["", "## Entry Points"])
        md_lines.extend(f"- `{ep}`" for ep in entry_points[:20])

    if docker_ci_files:
        md_lines.extend(["", "## Dockerfile & CI Configuration"])
        md_lines.extend(f"- `{df}`" for df in docker_ci_files[:20])

    md_lines.extend(["", "## File Tree"])
    md_lines.extend(f"- `{p}`" for p in file_tree_paths[:150])
    if len(file_tree_paths) > 150:
        md_lines.append(f"- ... and {len(file_tree_paths) - 150} additional files")

    map_text = "\n".join(md_lines)
    map_chunk = CodeChunk(
        repo_id=repo_id,
        file_path=REPO_MAP_FILE_PATH,
        start_line=1,
        end_line=len(md_lines),
        content=map_text,
        language="markdown",
        metadata={
            "chunk_type": "repo_map",
            "total_files": len(files),
        },
        commit_sha=commit_sha,
        chunk_type="repo_map",
    )

    return map_chunk, map_dict
