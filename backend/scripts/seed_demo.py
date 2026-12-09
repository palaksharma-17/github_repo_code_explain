"""Seed the local ChromaDB vector store and metadata cache with a sample demo repo."""

import shutil
import sys
from pathlib import Path

# Ensure backend directory is importable when invoked as a script
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.chunking.code_chunker import CodeChunker  # noqa: E402
from app.chunking.diagrams import build_code_diagrams, build_reading_guide  # noqa: E402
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

    demo_explanation = {
        "repo_id": EVAL_REPO_ID,
        "summary": (
            "Lightweight Python user authentication service providing user registration, "
            "bcrypt password hashing, JWT access tokens, and an in-memory user repository "
            "[src/server.py#L5-L18] [src/auth.py#L6-L16]."
        ),
        "tech_stack": [
            {
                "name": "PyJWT",
                "category": "Authentication",
                "details": "Encodes and verifies HS256 JWT access tokens with 15-minute expiry.",
                "citation": "src/auth.py#L1-L16",
            },
            {
                "name": "bcrypt",
                "category": "Security",
                "details": "Salted password hashing and constant-time verification.",
                "citation": "src/password.py#L1-L12",
            },
            {
                "name": "Python dataclasses",
                "category": "Domain Models",
                "details": "Defines User, UserCreate, and UserResponse entities.",
                "citation": "src/models.py#L4-L21",
            },
        ],
        "architecture": {
            "overview": (
                "Layered service architecture where UserApp coordinates credential validation, "
                "password hashing, JWT issuance, and persistence via UserRepository "
                "[src/server.py#L5-L18]."
            ),
            "components": [
                {
                    "name": "Application Entrypoint (UserApp)",
                    "responsibility": (
                        "Orchestrates register() and login() workflows [src/server.py#L5-L18]."
                    ),
                    "files": ["src/server.py"],
                },
                {
                    "name": "JWT Token Utility",
                    "responsibility": (
                        "Creates and decodes HS256 bearer tokens [src/auth.py#L6-L16]."
                    ),
                    "files": ["src/auth.py"],
                },
                {
                    "name": "Password Security Module",
                    "responsibility": (
                        "Generates salted bcrypt hashes and checks credentials "
                        "[src/password.py#L3-L12]."
                    ),
                    "files": ["src/password.py"],
                },
                {
                    "name": "User Repository",
                    "responsibility": (
                        "In-memory dictionary CRUD store for User records [src/database.py#L4-L16]."
                    ),
                    "files": ["src/database.py", "src/models.py"],
                },
            ],
            "data_flow": (
                "UserApp.register() checks UserRepository.find_by_email() and hashes passwords "
                "with hash_password(); UserApp.login() verifies credentials with verify_password() "
                "and issues a JWT via create_access_token() [src/server.py#L9-L18]."
            ),
        },
        "folder_structure_summary": (
            "All modules live under src/, cleanly separated into models, database storage, "
            "password hashing, JWT auth, and the UserApp entrypoint [src/server.py#L1-L4]."
        ),
        "how_to_run": {
            "prerequisites": ["Python 3.11+"],
            "env_vars": [],
            "steps": [
                {
                    "title": "Instantiate UserApp from indexed modules",
                    "command": "",
                    "notes": (
                        "No CLI script or dependency manifest is present in the indexed files; "
                        "import UserApp from src/server.py after installing jwt and bcrypt "
                        "[src/server.py#L5-L18]."
                    ),
                    "citation": "src/server.py#L5-L18",
                }
            ],
        },
        "key_modules": [
            {
                "file_path": "src/server.py",
                "start_line": 5,
                "end_line": 18,
                "title": "UserApp Service Entrypoint",
                "description": "Implements register() and login() workflows.",
            },
            {
                "file_path": "src/auth.py",
                "start_line": 6,
                "end_line": 16,
                "title": "JWT Token Creation & Verification",
                "description": "Signs and decodes HS256 JWT tokens.",
            },
            {
                "file_path": "src/password.py",
                "start_line": 3,
                "end_line": 12,
                "title": "bcrypt Password Hashing",
                "description": "Salted hashing and verification helpers.",
            },
            {
                "file_path": "src/database.py",
                "start_line": 4,
                "end_line": 16,
                "title": "In-Memory UserRepository",
                "description": "Stores, queries, and deletes User entities.",
            },
        ],
        "notable_dependencies": [
            {
                "name": "PyJWT (jwt)",
                "version": "declared via import",
                "purpose": "Encodes and decodes HS256 JWT access tokens.",
                "citation": "src/auth.py#L1-L16",
            },
            {
                "name": "bcrypt",
                "version": "declared via import",
                "purpose": "Hashes and verifies user passwords safely.",
                "citation": "src/password.py#L1-L12",
            },
        ],
        "start_reading": map_dict.get("start_reading")
        or build_reading_guide(EVAL_REPO_FILES, repo_map=map_dict),
        "diagrams": map_dict.get("diagrams")
        or build_code_diagrams(EVAL_REPO_ID, EVAL_REPO_FILES, repo_map=map_dict),
        "suggested_questions": [
            "How does create_access_token compute expiration in src/auth.py?",
            "How does UserApp.login validate credentials in src/server.py?",
            "What methods does UserRepository expose in src/database.py?",
        ],
        "citations": [
            {
                "file_path": f.path,
                "start_line": 1,
                "end_line": len(f.content.splitlines()),
                "label": f"{f.path}#L1-L{len(f.content.splitlines())}",
                "snippet": f.content,
                "commit_sha": commit_sha,
            }
            for f in EVAL_REPO_FILES
        ],
        "model": settings.CLAUDE_MODEL,
        "cached": True,
    }
    metadata_store.save_explanation(EVAL_REPO_ID, demo_explanation)

    print(
        f"Seeded {len(all_chunks)} chunks and {len(EVAL_REPO_FILES)} files "
        f"for {EVAL_REPO_ID} using {embedder.model_name} (dim={embedder.dimension})."
    )


if __name__ == "__main__":
    seed()
