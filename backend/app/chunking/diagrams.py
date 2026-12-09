"""Static code-structure analyzers for Mermaid diagrams and 'Where to start reading' guides."""

from __future__ import annotations

import os
import posixpath
import re
from collections import Counter, defaultdict
from typing import Any

from app.chunking.repo_map import ENTRY_POINT_BASENAMES, MANIFEST_BASENAMES
from app.core.domain import RepoFile

_PY_IMPORT_RE = re.compile(r"^\s*(?:from\s+([A-Za-z0-9_.]+)\s+import|import\s+([A-Za-z0-9_.]+))")
_JS_IMPORT_RE = re.compile(r"""(?:import\s+[^;]*?\s+from\s+|require\s*\(\s*)["']([^"']+)["']""")
_README_RE = re.compile(r"^readme(?:\.[a-z0-9]+)?$", re.IGNORECASE)


def _node_id(name: str) -> str:
    """Produce a safe Mermaid identifier."""
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name).strip("_")
    if not cleaned:
        return "node"
    if cleaned[0].isdigit():
        return f"n_{cleaned}"
    return cleaned


def _mermaid_label(text: str) -> str:
    """Escape characters that break Mermaid node labels."""
    return text.replace('"', "'").replace("[", "(").replace("]", ")")


def _build_module_lookup(files: list[RepoFile]) -> dict[str, str]:
    """Map dotted/slash module names to repository file paths."""
    lookup: dict[str, str] = {}
    for f in files:
        path = f.path
        no_ext, _ = os.path.splitext(path)
        dotted = no_ext.replace("/", ".")
        lookup[path] = path
        lookup[no_ext] = path
        lookup[dotted] = path
        if no_ext.endswith("/__init__"):
            pkg = no_ext[: -len("/__init__")].replace("/", ".")
            lookup[pkg] = path
        if no_ext.endswith("/index"):
            lookup[no_ext[: -len("/index")]] = path
    return lookup


def extract_file_imports(
    file: RepoFile,
    module_lookup: dict[str, str],
) -> tuple[list[str], list[str]]:
    """Return `(internal_file_targets, external_packages)` referenced by `file`."""
    internal: list[str] = []
    external: list[str] = []
    seen_int: set[str] = set()
    seen_ext: set[str] = set()

    _, ext = os.path.splitext(file.path.lower())
    file_dir = posixpath.dirname(file.path)

    if ext == ".py":
        for line in file.content.splitlines():
            m = _PY_IMPORT_RE.match(line)
            if not m:
                continue
            mod = (m.group(1) or m.group(2) or "").strip()
            if not mod:
                continue
            target = module_lookup.get(mod)
            if not target and "." in mod:
                target = module_lookup.get(mod.rsplit(".", 1)[0])
            if target and target != file.path:
                if target not in seen_int:
                    seen_int.add(target)
                    internal.append(target)
            else:
                top_pkg = mod.split(".", 1)[0]
                if top_pkg and not mod.startswith(".") and top_pkg not in _STDLIB_HINTS:
                    if top_pkg not in seen_ext:
                        seen_ext.add(top_pkg)
                        external.append(top_pkg)
    elif ext in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"):
        for match in _JS_IMPORT_RE.finditer(file.content):
            spec = match.group(1).strip()
            if not spec:
                continue
            if spec.startswith(".") or spec.startswith("@/"):
                rel = (
                    spec[2:]
                    if spec.startswith("@/")
                    else posixpath.normpath(posixpath.join(file_dir, spec))
                )
                target = module_lookup.get(rel) or module_lookup.get(f"src/{rel}")
                if target and target != file.path and target not in seen_int:
                    seen_int.add(target)
                    internal.append(target)
            else:
                pkg = (
                    "/".join(spec.split("/")[:2]) if spec.startswith("@") else spec.split("/", 1)[0]
                )
                if pkg not in seen_ext:
                    seen_ext.add(pkg)
                    external.append(pkg)

    return internal, external


_STDLIB_HINTS: frozenset[str] = frozenset(
    {
        "abc",
        "asyncio",
        "collections",
        "contextlib",
        "dataclasses",
        "datetime",
        "enum",
        "functools",
        "hashlib",
        "html",
        "http",
        "io",
        "json",
        "logging",
        "math",
        "os",
        "pathlib",
        "posixpath",
        "re",
        "shutil",
        "sys",
        "tempfile",
        "time",
        "typing",
        "urllib",
        "uuid",
    }
)


def build_code_diagrams(
    repo_id: str,
    files: list[RepoFile],
    repo_map: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Generate Mermaid architecture & dependency diagrams directly from repo structure."""
    if not files:
        safe_repo = _mermaid_label(repo_id)
        return {
            "architecture_mermaid": f'flowchart TD\n  root["{safe_repo}"]',
            "dependency_mermaid": f'flowchart LR\n  root["{safe_repo}"]',
        }

    lookup = _build_module_lookup(files)
    internal_edges: list[tuple[str, str]] = []
    external_map: dict[str, list[str]] = defaultdict(list)

    for f in sorted(files, key=lambda x: x.path):
        intl, extl = extract_file_imports(f, lookup)
        for tgt in intl:
            internal_edges.append((f.path, tgt))
        for pkg in extl:
            if f.path not in external_map[pkg]:
                external_map[pkg].append(f.path)

    # 1. Architecture diagram: top-level directories/layers + internal module links
    arch_lines: list[str] = ["flowchart TD"]
    if internal_edges:
        seen_nodes: set[str] = set()
        for src, dst in internal_edges[:18]:
            for node_path in (src, dst):
                if node_path not in seen_nodes:
                    seen_nodes.add(node_path)
                    nid = _node_id(f"m_{node_path}")
                    arch_lines.append(f'  {nid}["{_mermaid_label(node_path)}"]')
        for src, dst in internal_edges[:18]:
            arch_lines.append(f"  {_node_id(f'm_{src}')} --> {_node_id(f'm_{dst}')}")
    else:
        # Directory-level structural view when files have no cross-imports (e.g. configs/docs)
        dir_counts: Counter[str] = Counter()
        for f in files:
            top = f.path.split("/", 1)[0] if "/" in f.path else "root"
            dir_counts[top] += 1
        root_id = "repo_root"
        arch_lines.append(f'  {root_id}["{_mermaid_label(repo_id)}"]')
        for idx, (folder, count) in enumerate(dir_counts.most_common(10), 1):
            did = f"dir_{idx}"
            arch_lines.append(f'  {did}["{_mermaid_label(f"{folder} ({count} files)")}"]')
            arch_lines.append(f"  {root_id} --> {did}")

    # 2. Dependency diagram: manifests + declared/imported packages & core modules
    dep_lines: list[str] = ["flowchart LR"]
    dep_root = "app_root"
    dep_lines.append(f'  {dep_root}["{_mermaid_label(repo_id)}"]')

    manifests = (repo_map or {}).get("manifests") or []
    manifest_edges_added = 0
    for idx, manifest in enumerate(manifests[:4], 1):
        m_path = str(manifest.get("path", f"manifest_{idx}"))
        mid = f"manifest_{idx}"
        dep_lines.append(f'  {mid}["{_mermaid_label(m_path)}"]')
        dep_lines.append(f"  {dep_root} --> {mid}")
        deps = [str(d) for d in (manifest.get("dependencies") or [])[:6]]
        for d_idx, dep_name in enumerate(deps, 1):
            did = f"pkg_{idx}_{d_idx}"
            dep_lines.append(f'  {did}["{_mermaid_label(dep_name)}"]')
            dep_lines.append(f"  {mid} --> {did}")
            manifest_edges_added += 1

    if manifest_edges_added == 0:
        for idx, (pkg, users) in enumerate(
            sorted(external_map.items(), key=lambda kv: -len(kv[1]))[:8], 1
        ):
            pid = f"ext_{idx}"
            dep_lines.append(f'  {pid}["{_mermaid_label(pkg)}"]')
            first_user = _node_id(f"u_{users[0]}")
            dep_lines.append(f'  {first_user}["{_mermaid_label(users[0])}"]')
            dep_lines.append(f"  {dep_root} --> {first_user}")
            dep_lines.append(f"  {first_user} --> {pid}")
            manifest_edges_added += 1

    if manifest_edges_added == 0:
        for idx, f in enumerate(files[:6], 1):
            fid = f"f_{idx}"
            dep_lines.append(f'  {fid}["{_mermaid_label(f.path)}"]')
            dep_lines.append(f"  {dep_root} --> {fid}")

    return {
        "architecture_mermaid": "\n".join(arch_lines),
        "dependency_mermaid": "\n".join(dep_lines),
    }


def build_reading_guide(
    files: list[RepoFile],
    repo_map: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Build an ordered 'Where to start reading' onboarding path grounded in real files."""
    if not files:
        return []

    by_path = {f.path: f for f in files}
    lookup = _build_module_lookup(files)
    inbound_refs: Counter[str] = Counter()
    for f in files:
        intl, _ = extract_file_imports(f, lookup)
        for target in intl:
            inbound_refs[target] += 1

    steps: list[dict[str, Any]] = []
    used: set[str] = set()

    def _add(path: str, category: str, reason: str) -> None:
        if path in used or path not in by_path:
            return
        used.add(path)
        line_count = max(1, len(by_path[path].content.splitlines()))
        steps.append(
            {
                "step": len(steps) + 1,
                "file_path": path,
                "start_line": 1,
                "end_line": min(40, line_count),
                "category": category,
                "reason": reason,
            }
        )

    # 1. README / Overview documentation
    for f in sorted(files, key=lambda item: (item.path.count("/"), item.path)):
        if _README_RE.match(posixpath.basename(f.path)):
            _add(
                f.path,
                "Overview",
                "Start here for project goals, setup commands, and high-level context.",
            )
            break

    # 2. Primary dependency / build manifest
    for f in sorted(files, key=lambda item: (item.path.count("/"), item.path)):
        if posixpath.basename(f.path.lower()) in MANIFEST_BASENAMES:
            _add(
                f.path,
                "Dependencies & Setup",
                "Shows core libraries, scripts, and runtime configuration.",
            )
            break

    # 3. Entry points from repo map or common filenames
    entry_points = list((repo_map or {}).get("entry_points") or [])
    for ep in entry_points:
        _add(
            str(ep),
            "Entry Point",
            "Main runtime entrypoint coordinating startup and request flow.",
        )
        if len([s for s in steps if s["category"] == "Entry Point"]) >= 2:
            break

    if not any(s["category"] == "Entry Point" for s in steps):
        for f in sorted(files, key=lambda item: item.path):
            if posixpath.basename(f.path.lower()) in ENTRY_POINT_BASENAMES:
                _add(
                    f.path,
                    "Entry Point",
                    "Primary application entrypoint detected from filename.",
                )
                break

    # 4. Core imported modules / domain logic
    for mod_path, ref_count in inbound_refs.most_common(6):
        if len(steps) >= 5:
            break
        _add(
            mod_path,
            "Core Module",
            f"Shared foundational module imported by {ref_count} other file(s).",
        )

    # Fallback: add top remaining source files if still short
    for f in sorted(files, key=lambda item: (-item.size_bytes, item.path)):
        if len(steps) >= 4:
            break
        _add(f.path, "Module", "Key source file in the repository.")

    return steps[:6]
