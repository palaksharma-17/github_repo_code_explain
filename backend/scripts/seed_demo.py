"""Seed the local ChromaDB vector store and metadata cache with a sample demo repo."""

import shutil
import sys
from pathlib import Path

# Ensure backend directory is importable when invoked as a script
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.chunking.code_chunker import CodeChunker  # noqa: E402
from app.chunking.repo_map import build_repo_map  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.embeddings.sentence_transformer import SentenceTransformerEmbedder  # noqa: E402
from app.ingestion.repo_metadata import RepoMetadataStore  # noqa: E402
from app.vectorstore.chroma import ChromaVectorStore  # noqa: E402
from scripts.evaluate import EVAL_REPO_FILES, EVAL_REPO_ID  # noqa: E402


def seed(reset_existing: bool = True) -> None:
    """Seed demo-corp/user-service into ChromaDB using the configured embedding model."""
    settings = get_settings()
    chroma_dir = Path(settings.CHROMA_PATH)
    if not chroma_dir.is_absolute():
        chroma_dir = BACKEND_DIR / chroma_dir

    if reset_existing and chroma_dir.exists():
        shutil.rmtree(chroma_dir, ignore_errors=True)

    chroma_store = ChromaVectorStore(persist_dir=str(chroma_dir))
    chunker = CodeChunker(chunk_size_lines=60, chunk_overlap_lines=10)
    embedder = SentenceTransformerEmbedder(model_name=settings.EMBEDDING_MODEL)
    metadata_store = RepoMetadataStore(base_dir=chroma_dir)

    commit_sha = "demo-seed-v1"
    chunks = chunker.chunk_repository(EVAL_REPO_ID, EVAL_REPO_FILES, commit_sha=commit_sha)
    map_chunk, map_dict = build_repo_map(
        EVAL_REPO_ID,
        EVAL_REPO_FILES,
        commit_sha=commit_sha,
        branch="main",
    )
    all_chunks = [*chunks, map_chunk]
    contents = [c.content for c in all_chunks]
    embeddings = embedder.embed_texts(contents)
    chroma_store.add_chunks(all_chunks, embeddings)

    storage_dir = chroma_dir / "files" / EVAL_REPO_ID
    storage_dir.mkdir(parents=True, exist_ok=True)
    for repo_file in EVAL_REPO_FILES:
        dest = storage_dir / repo_file.path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(repo_file.content, encoding="utf-8")
        print(f"Cached {dest}")

    metadata_store.save_repo_metadata(
        repo_id=EVAL_REPO_ID,
        files=EVAL_REPO_FILES,
        chunks_indexed=len(all_chunks),
        duration_seconds=0.1,
        default_branch="main",
        commit_sha=commit_sha,
        repo_map=map_dict,
    )

    print(
        f"Seeded {len(all_chunks)} chunks and {len(EVAL_REPO_FILES)} files "
        f"for {EVAL_REPO_ID} using {embedder.model_name} (dim={embedder.dimension})."
    )


if __name__ == "__main__":
    seed()
