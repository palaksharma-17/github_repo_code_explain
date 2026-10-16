import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.chunking.code_chunker import CodeChunker
from app.embeddings.feature_embedder import LocalFeatureEmbedder
from app.vectorstore.chroma import ChromaVectorStore
from scripts.evaluate import EVAL_REPO_FILES, EVAL_REPO_ID

def seed():
    chroma_store = ChromaVectorStore(persist_dir="./chroma_data")
    chunker = CodeChunker(chunk_size_lines=60, chunk_overlap_lines=10)
    embedder = LocalFeatureEmbedder()

    chunks = chunker.chunk_repository(EVAL_REPO_ID, EVAL_REPO_FILES)
    contents = [c.content for c in chunks]
    embeddings = embedder.embed_texts(contents)
    chroma_store.add_chunks(chunks, embeddings)

    # Save file contents into ./chroma_data/files/demo-corp/user-service/
    storage_dir = Path("./chroma_data/files") / EVAL_REPO_ID
    storage_dir.mkdir(parents=True, exist_ok=True)
    for f in EVAL_REPO_FILES:
        dest = storage_dir / f.path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(f.content, encoding="utf-8")
        print(f"Cached {dest}")

    print(f"Successfully seeded {len(chunks)} chunks and {len(EVAL_REPO_FILES)} files for {EVAL_REPO_ID}!")

if __name__ == "__main__":
    seed()
