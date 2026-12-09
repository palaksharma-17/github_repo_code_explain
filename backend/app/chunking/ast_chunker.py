"""AST-based logical code chunker (tree-sitter) and heading/section doc & config chunker."""

import os
import posixpath
import re
from dataclasses import dataclass
from functools import lru_cache

import tree_sitter
import tree_sitter_go
import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_rust
import tree_sitter_typescript


@dataclass(frozen=True)
class LogicalSpan:
    """A 1-indexed line span representing a logical code unit or doc/config section."""

    start_line: int
    end_line: int
    chunk_type: str
    label: str | None = None


_EXT_TO_GRAMMAR: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".go": "go",
    ".rs": "rust",
}

_DEFINITION_TYPES: dict[str, dict[str, str]] = {
    "python": {
        "function_definition": "function",
        "class_definition": "class",
    },
    "javascript": {
        "function_declaration": "function",
        "class_declaration": "class",
    },
    "typescript": {
        "function_declaration": "function",
        "class_declaration": "class",
        "interface_declaration": "interface",
        "type_alias_declaration": "type",
        "enum_declaration": "class",
    },
    "tsx": {
        "function_declaration": "function",
        "class_declaration": "class",
        "interface_declaration": "interface",
        "type_alias_declaration": "type",
        "enum_declaration": "class",
    },
    "go": {
        "function_declaration": "function",
        "method_declaration": "method",
        "type_declaration": "type",
    },
    "rust": {
        "function_item": "function",
        "struct_item": "class",
        "enum_item": "class",
        "trait_item": "interface",
        "impl_item": "class",
    },
}

_METHOD_TYPES: set[str] = {
    "function_definition",
    "method_definition",
    "function_item",
    "method_signature",
}


@lru_cache(maxsize=8)
def _get_parser(grammar: str) -> tree_sitter.Parser:
    """Build and cache a tree-sitter Parser for the requested grammar."""
    lang_ptr_map = {
        "python": tree_sitter_python.language(),
        "javascript": tree_sitter_javascript.language(),
        "typescript": tree_sitter_typescript.language_typescript(),
        "tsx": tree_sitter_typescript.language_tsx(),
        "go": tree_sitter_go.language(),
        "rust": tree_sitter_rust.language(),
    }
    lang = tree_sitter.Language(lang_ptr_map[grammar])
    return tree_sitter.Parser(lang)


def _node_contains_arrow_or_fn(node: tree_sitter.Node) -> bool:
    """Detect variable/lexical declarations defining functions or arrow functions."""
    for child in node.children:
        if child.type in ("arrow_function", "function_expression", "function"):
            return True
        if child.type == "variable_declarator" and _node_contains_arrow_or_fn(child):
            return True
    return False


def _extract_symbol_name(node: tree_sitter.Node) -> str | None:
    """Best-effort extraction of identifier/type name for metadata."""
    for field_name in ("name", "declarator", "type"):
        child = node.child_by_field_name(field_name)
        if child is not None and child.text:
            text = child.text.decode("utf-8", errors="replace").strip()
            if text:
                return text.splitlines()[0][:80]
    for child in node.children:
        if child.type in ("identifier", "type_identifier", "property_identifier") and child.text:
            return child.text.decode("utf-8", errors="replace")
    return None


def _unwrap_node(node: tree_sitter.Node, grammar: str) -> tuple[tree_sitter.Node, str] | None:
    """Map a top-level tree-sitter node to (target_node, chunk_type) if logical unit."""
    def_map = _DEFINITION_TYPES[grammar]

    if node.type == "decorated_definition":
        for child in node.children:
            if child.type in def_map:
                return node, def_map[child.type]
        return None

    if node.type == "export_statement":
        for child in node.children:
            if child.type in def_map:
                return node, def_map[child.type]
            if child.type in (
                "lexical_declaration",
                "variable_declaration",
            ) and _node_contains_arrow_or_fn(child):
                return node, "function"
        return None

    if node.type in def_map:
        return node, def_map[node.type]

    if (
        grammar in ("javascript", "typescript", "tsx")
        and node.type in ("lexical_declaration", "variable_declaration")
        and _node_contains_arrow_or_fn(node)
    ):
        return node, "function"

    return None


def _decompose_large_class(
    node: tree_sitter.Node,
    grammar: str,
    max_lines: int,
) -> list[LogicalSpan]:
    """Split an oversized class/impl block into method spans when possible."""
    outer_start = node.start_point.row + 1
    outer_end = node.end_point.row + 1

    # Find body/declaration_list block
    body_node: tree_sitter.Node | None = None
    stack = list(node.children)
    while stack:
        curr = stack.pop(0)
        if curr.type in ("block", "class_body", "declaration_list", "interface_body"):
            body_node = curr
            break
        stack.extend(curr.children)

    if body_node is None:
        return [LogicalSpan(outer_start, outer_end, "class", _extract_symbol_name(node))]

    method_spans: list[LogicalSpan] = []
    for child in body_node.children:
        target = child
        if child.type == "decorated_definition":
            if any(c.type in _METHOD_TYPES for c in child.children):
                target = child
            else:
                continue
        elif child.type not in _METHOD_TYPES:
            continue

        m_start = target.start_point.row + 1
        m_end = target.end_point.row + 1
        if m_end >= m_start:
            method_spans.append(LogicalSpan(m_start, m_end, "method", _extract_symbol_name(target)))

    if not method_spans:
        return [LogicalSpan(outer_start, outer_end, "class", _extract_symbol_name(node))]

    # Include class header/fields before first method as class chunk if non-trivial
    result: list[LogicalSpan] = []
    first_method_start = method_spans[0].start_line
    if first_method_start > outer_start:
        result.append(
            LogicalSpan(
                outer_start,
                first_method_start - 1,
                "class",
                _extract_symbol_name(node),
            )
        )
    result.extend(method_spans)
    last_method_end = method_spans[-1].end_line
    if last_method_end < outer_end:
        result.append(LogicalSpan(last_method_end + 1, outer_end, "class"))

    # Keep only valid spans <= max_lines or leave oversized methods for window splitting
    return result


def extract_code_logical_spans(
    file_path: str,
    content: str,
    max_lines: int,
) -> list[LogicalSpan] | None:
    """Parse code file via tree-sitter into logical spans (function/class/method/module).

    Returns None when grammar is unsupported, syntax errors prevent clean parsing,
    or no logical definitions exist (signaling fallback to line-window chunking).
    """
    _, ext = os.path.splitext(file_path.lower())
    grammar = _EXT_TO_GRAMMAR.get(ext)
    if not grammar:
        return None

    lines = content.splitlines()
    total_lines = len(lines)
    if total_lines == 0:
        return None

    parser = _get_parser(grammar)
    tree = parser.parse(content.encode("utf-8"))
    root = tree.root_node
    if root.has_error:
        return None

    def_spans: list[LogicalSpan] = []
    for child in root.children:
        unwrapped = _unwrap_node(child, grammar)
        if unwrapped is None:
            continue
        target_node, chunk_type = unwrapped
        start_line = target_node.start_point.row + 1
        end_line = target_node.end_point.row + 1
        span_len = end_line - start_line + 1

        if chunk_type == "class" and span_len > max_lines:
            def_spans.extend(_decompose_large_class(target_node, grammar, max_lines))
        else:
            def_spans.append(
                LogicalSpan(start_line, end_line, chunk_type, _extract_symbol_name(target_node))
            )

    if not def_spans:
        return None

    # Fill gaps (imports, constants, module-level glue) so no lines are dropped
    def_spans.sort(key=lambda s: (s.start_line, s.end_line))
    complete_spans: list[LogicalSpan] = []
    cursor = 1

    for span in def_spans:
        if span.start_line > cursor:
            gap_text = "\n".join(lines[cursor - 1 : span.start_line - 1])
            if gap_text.strip():
                complete_spans.append(LogicalSpan(cursor, span.start_line - 1, "module"))
        if span.start_line >= cursor:
            complete_spans.append(span)
            cursor = span.end_line + 1
        elif span.end_line >= cursor:
            complete_spans.append(LogicalSpan(cursor, span.end_line, span.chunk_type, span.label))
            cursor = span.end_line + 1

    if cursor <= total_lines:
        tail_text = "\n".join(lines[cursor - 1 : total_lines])
        if tail_text.strip():
            complete_spans.append(LogicalSpan(cursor, total_lines, "module"))

    return complete_spans


def extract_doc_or_config_spans(
    file_path: str,
    content: str,
) -> list[LogicalSpan] | None:
    """Split docs by headings and structured configs by sections."""
    lines = content.splitlines()
    total_lines = len(lines)
    if total_lines == 0:
        return None

    lower_path = file_path.lower()
    basename = posixpath.basename(lower_path)
    _, ext = os.path.splitext(lower_path)

    if ext in (".md", ".mdx"):
        return _split_markdown_headings(lines)
    if ext == ".rst":
        return _split_rst_headings(lines)
    if ext in (".toml", ".ini", ".cfg"):
        return _split_pattern_sections(
            lines, re.compile(r"^\s*\[\[?[^\]\r\n]+\]\]?\s*$"), "config_section"
        )
    if ext in (".yaml", ".yml"):
        return _split_pattern_sections(lines, re.compile(r"^[A-Za-z0-9_.-]+\s*:"), "config_section")
    if ext == ".json":
        return _split_pattern_sections(lines, re.compile(r'^\s{2}"[^"]+"\s*:'), "config_section")
    if basename == "dockerfile" or ext == ".dockerfile":
        return _split_pattern_sections(
            lines, re.compile(r"^\s*FROM\s+", re.IGNORECASE), "config_section"
        )
    if basename == "makefile":
        return _split_pattern_sections(
            lines, re.compile(r"^[A-Za-z0-9_.-]+(?:\s+[A-Za-z0-9_.-]+)*\s*:"), "config_section"
        )
    if basename.startswith(".env"):
        return [LogicalSpan(1, total_lines, "config_section", basename)]

    return None


def _split_markdown_headings(lines: list[str]) -> list[LogicalSpan]:
    """Split Markdown lines by `#` headings outside fenced code blocks."""
    heading_re = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
    boundaries: list[tuple[int, str]] = []
    in_fence = False

    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = heading_re.match(line)
        if m:
            boundaries.append((idx, m.group(2).strip("# ").strip()))

    if not boundaries:
        return [LogicalSpan(1, len(lines), "doc_section")]

    return _boundaries_to_spans(boundaries, len(lines), lines, "doc_section")


def _split_rst_headings(lines: list[str]) -> list[LogicalSpan]:
    """Split reStructuredText by underlined section headings."""
    underline_re = re.compile(r"^([=\-~^\"`#*+])\1{2,}\s*$")
    boundaries: list[tuple[int, str]] = []
    for idx in range(1, len(lines)):
        if underline_re.match(lines[idx]) and lines[idx - 1].strip():
            boundaries.append((idx, lines[idx - 1].strip()))

    if not boundaries:
        return [LogicalSpan(1, len(lines), "doc_section")]
    return _boundaries_to_spans(boundaries, len(lines), lines, "doc_section")


def _split_pattern_sections(
    lines: list[str],
    pattern: re.Pattern[str],
    chunk_type: str,
) -> list[LogicalSpan]:
    """Split config/manifest lines at matching section header regexes."""
    boundaries: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, 1):
        if pattern.match(line):
            boundaries.append((idx, line.strip()[:80]))

    if not boundaries:
        return [LogicalSpan(1, len(lines), chunk_type)]
    return _boundaries_to_spans(boundaries, len(lines), lines, chunk_type)


def _boundaries_to_spans(
    boundaries: list[tuple[int, str]],
    total_lines: int,
    lines: list[str],
    chunk_type: str,
) -> list[LogicalSpan]:
    """Convert ordered (start_line, label) section markers into contiguous LogicalSpans."""
    spans: list[LogicalSpan] = []
    first_start = boundaries[0][0]
    if first_start > 1:
        preamble = "\n".join(lines[: first_start - 1])
        if preamble.strip():
            spans.append(LogicalSpan(1, first_start - 1, chunk_type, "preamble"))

    for i, (start, label) in enumerate(boundaries):
        end = boundaries[i + 1][0] - 1 if i + 1 < len(boundaries) else total_lines
        if end >= start and "\n".join(lines[start - 1 : end]).strip():
            spans.append(LogicalSpan(start, end, chunk_type, label))

    return spans or [LogicalSpan(1, total_lines, chunk_type)]
