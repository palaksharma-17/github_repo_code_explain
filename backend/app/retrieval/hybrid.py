"""Hybrid BM25 keyword + dense vector search, RRF re-ranking, and context token budgeting."""

from __future__ import annotations

import math
import re
from collections import Counter

from app.core.domain import CodeChunk, RetrievalResult

_IDENT_RE = re.compile(r"[A-Za-z0-9_]+")
_CAMEL_SPLIT_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_STOPWORDS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "how",
        "what",
        "where",
        "when",
        "which",
        "does",
        "are",
        "is",
        "in",
        "to",
        "of",
        "on",
        "by",
        "an",
        "as",
        "it",
        "be",
        "or",
        "at",
    }
)


def tokenize_code(text: str, drop_stopwords: bool = False) -> list[str]:
    """Tokenize source code or natural-language queries with snake/camel splitting."""
    tokens: list[str] = []
    for raw in _IDENT_RE.findall(text):
        lowered = raw.lower()
        if len(lowered) >= 2 and not (drop_stopwords and lowered in _STOPWORDS):
            tokens.append(lowered)

        # Split snake_case and camelCase sub-identifiers for high code recall
        parts: list[str] = []
        for underscore_part in raw.split("_"):
            if underscore_part:
                parts.extend(_CAMEL_SPLIT_RE.split(underscore_part))

        if len(parts) > 1:
            for part in parts:
                p_low = part.lower()
                if len(p_low) >= 2 and p_low != lowered:
                    if not (drop_stopwords and p_low in _STOPWORDS):
                        tokens.append(p_low)
    return tokens


def _chunk_key(chunk: CodeChunk) -> tuple[str, str, int, int]:
    """Stable deduplication key for a chunk across dense and sparse retrievers."""
    return (chunk.repo_id, chunk.file_path, chunk.start_line, chunk.end_line)


def bm25_search_chunks(
    query: str,
    chunks: list[CodeChunk],
    limit: int = 15,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[RetrievalResult]:
    """Score repository chunks with Okapi BM25 over code/path tokens and exact symbol hints."""
    if not chunks or limit <= 0 or not query.strip():
        return []

    query_tokens = tokenize_code(query, drop_stopwords=True)
    if not query_tokens:
        query_tokens = tokenize_code(query, drop_stopwords=False)
    if not query_tokens:
        return []

    raw_identifiers = [tok.lower() for tok in _IDENT_RE.findall(query) if len(tok) >= 3]
    doc_token_lists: list[list[str]] = []
    doc_freqs: Counter[str] = Counter()

    for chunk in chunks:
        # Weight file_path twice so path-targeted queries rank matching modules higher
        doc_tokens = tokenize_code(f"{chunk.file_path} {chunk.file_path}\n{chunk.content}")
        doc_token_lists.append(doc_tokens)
        for unique_tok in set(doc_tokens):
            doc_freqs[unique_tok] += 1

    num_docs = len(chunks)
    avg_doc_len = sum(len(t) for t in doc_token_lists) / max(1, num_docs)
    unique_query_terms = list(dict.fromkeys(query_tokens))

    scored: list[tuple[float, CodeChunk]] = []
    for chunk, doc_tokens in zip(chunks, doc_token_lists, strict=True):
        doc_len = len(doc_tokens)
        if doc_len == 0:
            continue

        tf_map = Counter(doc_tokens)
        bm25_raw = 0.0
        for term in unique_query_terms:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            df = doc_freqs.get(term, 0)
            idf = math.log(1.0 + (num_docs - df + 0.5) / (df + 0.5))
            denom = tf + k1 * (1.0 - b + b * (doc_len / max(1.0, avg_doc_len)))
            bm25_raw += idf * ((tf * (k1 + 1.0)) / denom)

        if bm25_raw <= 0.0:
            continue

        # Bonus when exact multi-char identifier appears verbatim in content or path
        lowered_content = chunk.content.lower()
        lowered_path = chunk.file_path.lower()
        exact_hits = sum(
            1 for ident in raw_identifiers if ident in lowered_content or ident in lowered_path
        )
        total_raw = bm25_raw + (0.75 * exact_hits)
        scored.append((total_raw, chunk))

    if not scored:
        return []

    scored.sort(key=lambda item: item[0], reverse=True)
    max_score = scored[0][0] or 1.0
    results: list[RetrievalResult] = []
    for raw_score, chunk in scored[:limit]:
        # Normalize cleanly into [0.0, 1.0] compatible with RetrievalResult bounds
        norm_score = round(min(1.0, max(0.0, raw_score / max_score)), 4)
        results.append(RetrievalResult(chunk=chunk, score=norm_score))
    return results


def hybrid_merge_and_rerank(
    query: str,
    vector_results: list[RetrievalResult],
    keyword_results: list[RetrievalResult],
    limit: int = 6,
    rrf_k: int = 60,
) -> list[RetrievalResult]:
    """Fuse dense vector and BM25 keyword rankings via RRF + lexical symbol re-ranking."""
    if limit <= 0:
        return []

    query_terms = set(tokenize_code(query, drop_stopwords=True))
    candidates: dict[tuple[str, str, int, int], dict[str, object]] = {}

    def _entry(chunk: CodeChunk) -> dict[str, object]:
        key = _chunk_key(chunk)
        if key not in candidates:
            candidates[key] = {
                "chunk": chunk,
                "vec_rank": None,
                "vec_score": 0.0,
                "kw_rank": None,
                "kw_score": 0.0,
            }
        return candidates[key]

    for rank, res in enumerate(vector_results, start=1):
        rec = _entry(res.chunk)
        if rec["vec_rank"] is None:
            rec["vec_rank"] = rank
            rec["vec_score"] = float(res.score)

    for rank, res in enumerate(keyword_results, start=1):
        rec = _entry(res.chunk)
        if rec["kw_rank"] is None:
            rec["kw_rank"] = rank
            rec["kw_score"] = float(res.score)

    reranked: list[tuple[float, CodeChunk]] = []
    max_rrf = (1.0 / (rrf_k + 1)) * 2.0

    for rec in candidates.values():
        chunk = rec["chunk"]
        assert isinstance(chunk, CodeChunk)

        vec_rank = rec["vec_rank"]
        kw_rank = rec["kw_rank"]
        vec_score = float(rec["vec_score"])  # type: ignore[arg-type]
        kw_score = float(rec["kw_score"])  # type: ignore[arg-type]

        rrf_score = 0.0
        if isinstance(vec_rank, int):
            rrf_score += 1.0 / (rrf_k + vec_rank)
        if isinstance(kw_rank, int):
            rrf_score += 1.0 / (rrf_k + kw_rank)
        rrf_norm = rrf_score / max_rrf

        # Lexical coverage ratio against query tokens
        coverage = 0.0
        if query_terms:
            doc_terms = set(tokenize_code(f"{chunk.file_path}\n{chunk.content}"))
            coverage = len(query_terms & doc_terms) / len(query_terms)

        # Dual-retriever agreement bonus helps exact+semantic hits surface first
        dual_bonus = 0.12 if (vec_rank is not None and kw_rank is not None) else 0.0

        # Mild penalty on tiny 1-line stubs unless strongly keyword-matched
        line_count = max(1, chunk.end_line - chunk.start_line + 1)
        substance_bonus = 0.03 if line_count >= 3 else 0.0

        combined = (
            (0.45 * rrf_norm)
            + (0.25 * min(1.0, vec_score))
            + (0.25 * min(1.0, kw_score))
            + (0.15 * coverage)
            + dual_bonus
            + substance_bonus
        )
        bounded_score = round(min(2.0, max(0.0, combined)), 4)
        reranked.append((bounded_score, chunk))

    reranked.sort(key=lambda item: item[0], reverse=True)
    return [RetrievalResult(chunk=chunk, score=score) for score, chunk in reranked[:limit]]


def estimate_tokens(text: str) -> int:
    """Fast heuristic token count (~4 characters per token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def apply_token_budget(
    results: list[RetrievalResult],
    token_budget: int,
    wrapper_tokens_per_chunk: int = 24,
) -> list[RetrievalResult]:
    """Select highest-ranked chunks that fit within `token_budget`, trimming safely if needed."""
    if not results or token_budget <= 0:
        return []

    selected: list[RetrievalResult] = []
    used_tokens = 0

    for res in results:
        chunk = res.chunk
        chunk_tokens = estimate_tokens(chunk.content) + wrapper_tokens_per_chunk
        remaining = token_budget - used_tokens

        if chunk_tokens <= remaining:
            selected.append(res)
            used_tokens += chunk_tokens
            continue

        # If chunk doesn't fit completely, trim by whole lines when it's the first chunk
        # or there is still meaningful context space left (>= 120 tokens).
        if not selected or remaining >= 120:
            content_budget = max(40, remaining - wrapper_tokens_per_chunk)
            max_chars = content_budget * 4
            lines = chunk.content.splitlines()
            kept_lines: list[str] = []
            char_total = 0
            for line in lines:
                line_len = len(line) + 1
                if kept_lines and (char_total + line_len) > max_chars:
                    break
                kept_lines.append(line)
                char_total += line_len

            if kept_lines:
                clipped_text = "\n".join(kept_lines)
                if len(kept_lines) < len(lines):
                    clipped_text = f"{clipped_text}\n... [truncated to fit context token budget]"
                new_end_line = chunk.start_line + len(kept_lines) - 1
                trimmed_chunk = CodeChunk(
                    repo_id=chunk.repo_id,
                    file_path=chunk.file_path,
                    start_line=chunk.start_line,
                    end_line=max(chunk.start_line, new_end_line),
                    content=clipped_text,
                    language=chunk.language,
                    metadata=chunk.metadata,
                    commit_sha=chunk.commit_sha,
                    chunk_type=chunk.chunk_type,
                )
                selected.append(RetrievalResult(chunk=trimmed_chunk, score=res.score))
        break

    return selected
