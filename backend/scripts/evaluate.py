"""Evaluation script measuring retrieval hit rate and citation validity."""

import asyncio
import sys
import time
import uuid
from dataclasses import dataclass

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from app.chunking.code_chunker import CodeChunker
from app.core.domain import RepoFile
from app.embeddings.feature_embedder import LocalFeatureEmbedder
from app.generation.claude_llm import ClaudeLLMService
from app.retrieval.query_service import QueryService
from app.vectorstore.chroma import ChromaVectorStore

# ── Sample Small Public Repository Representation ──────────────────
# A complete microservices repository ("demo-corp/user-service") with 5 realistic files
EVAL_REPO_ID = "demo-corp/user-service"

EVAL_REPO_FILES: list[RepoFile] = [
    RepoFile(
        path="src/auth.py",
        content=(
            "import jwt\n"
            "from datetime import datetime, timezone, timedelta\n\n"
            "SECRET_KEY = 'insecure-development-secret'\n"
            "ALGORITHM = 'HS256'\n\n"
            "def create_access_token(user_id: str, "
            "expires_delta: timedelta | None = None) -> str:\n"
            "    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=15))\n"
            "    payload = {'sub': user_id, 'exp': expire}\n"
            "    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)\n\n"
            "def verify_access_token(token: str) -> dict[str, str]:\n"
            "    try:\n"
            "        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])\n"
            "        return payload\n"
            "    except jwt.PyJWTError:\n"
            "        raise ValueError('Invalid token')\n"
        ),
        size_bytes=600,
        sha="sha_auth",
    ),
    RepoFile(
        path="src/models.py",
        content=(
            "from dataclasses import dataclass\n"
            "from typing import Optional\n\n"
            "@dataclass\n"
            "class User:\n"
            "    id: str\n"
            "    email: str\n"
            "    hashed_password: str\n"
            "    is_active: bool = True\n"
            "    role: str = 'member'\n\n"
            "@dataclass\n"
            "class UserCreate:\n"
            "    email: str\n"
            "    password: str\n\n"
            "@dataclass\n"
            "class UserResponse:\n"
            "    id: str\n"
            "    email: str\n"
            "    role: str\n"
        ),
        size_bytes=450,
        sha="sha_models",
    ),
    RepoFile(
        path="src/database.py",
        content=(
            "from typing import Dict, Optional\n"
            "from src.models import User\n\n"
            "class UserRepository:\n"
            "    def __init__(self) -> None:\n"
            "        self._users: Dict[str, User] = {}\n\n"
            "    def save_user(self, user: User) -> None:\n"
            "        self._users[user.id] = user\n\n"
            "    def find_by_email(self, email: str) -> Optional[User]:\n"
            "        for user in self._users.values():\n"
            "            if user.email == email:\n"
            "                return user\n"
            "        return None\n\n"
            "    def delete_user(self, user_id: str) -> bool:\n"
            "        return self._users.pop(user_id, None) is not None\n"
        ),
        size_bytes=650,
        sha="sha_db",
    ),
    RepoFile(
        path="src/password.py",
        content=(
            "import bcrypt\n\n"
            "def hash_password(plain_password: str) -> str:\n"
            "    salt = bcrypt.gensalt()\n"
            "    hashed = bcrypt.hashpw(plain_password.encode('utf-8'), salt)\n"
            "    return hashed.decode('utf-8')\n\n"
            "def verify_password(plain_password: str, hashed_password: str) -> bool:\n"
            "    return bcrypt.checkpw(\n"
            "        plain_password.encode('utf-8'),\n"
            "        hashed_password.encode('utf-8'),\n"
            "    )\n"
        ),
        size_bytes=420,
        sha="sha_pwd",
    ),
    RepoFile(
        path="src/server.py",
        content=(
            "from src.auth import create_access_token, verify_access_token\n"
            "from src.database import UserRepository\n"
            "from src.password import hash_password, verify_password\n\n"
            "class UserApp:\n"
            "    def __init__(self) -> None:\n"
            "        self.repo = UserRepository()\n\n"
            "    def register(self, email: str, password: str) -> str:\n"
            "        if self.repo.find_by_email(email):\n"
            "            raise ValueError('Email already registered')\n"
            "        pwd_hash = hash_password(password)\n"
            "        # save user logic\n"
            "        return 'user_created'\n\n"
            "    def login(self, email: str, password: str) -> str:\n"
            "        user = self.repo.find_by_email(email)\n"
            "        if not user or not verify_password(password, user.hashed_password):\n"
            "            raise ValueError('Invalid credentials')\n"
            "        return create_access_token(user.id)\n"
        ),
        size_bytes=850,
        sha="sha_server",
    ),
]


# ── 15 Evaluation Questions with Expected File & Function Targets ──
@dataclass
class EvalCase:
    question: str
    expected_file: str
    expected_symbol: str


EVALUATION_SET: list[EvalCase] = [
    EvalCase(
        question="How are JWT tokens generated and what algorithm is used?",
        expected_file="src/auth.py",
        expected_symbol="create_access_token",
    ),
    EvalCase(
        question="How is JWT token validation performed when verifying incoming requests?",
        expected_file="src/auth.py",
        expected_symbol="verify_access_token",
    ),
    EvalCase(
        question="Where is the default expiration time for access tokens defined?",
        expected_file="src/auth.py",
        expected_symbol="timedelta",
    ),
    EvalCase(
        question="What fields belong to the core User entity model?",
        expected_file="src/models.py",
        expected_symbol="class User",
    ),
    EvalCase(
        question="What dataclass UserCreate is defined for new user registration data?",
        expected_file="src/models.py",
        expected_symbol="class UserCreate",
    ),
    EvalCase(
        question="What fields are included in UserResponse?",
        expected_file="src/models.py",
        expected_symbol="class UserResponse",
    ),
    EvalCase(
        question="How does the repository look up a user by their email address?",
        expected_file="src/database.py",
        expected_symbol="find_by_email",
    ),
    EvalCase(
        question="How does the repository persist a new user record in the store?",
        expected_file="src/database.py",
        expected_symbol="save_user",
    ),
    EvalCase(
        question="How are users removed or deleted from the user repository?",
        expected_file="src/database.py",
        expected_symbol="delete_user",
    ),
    EvalCase(
        question=(
            "How does hash_password in password.py use bcrypt to hash a plain password with salt?"
        ),
        expected_file="src/password.py",
        expected_symbol="hash_password",
    ),
    EvalCase(
        question=(
            "How does verify_password in password.py check plain text against hashed password "
            "using bcrypt?"
        ),
        expected_file="src/password.py",
        expected_symbol="verify_password",
    ),
    EvalCase(
        question="How is salt generated when hashing passwords?",
        expected_file="src/password.py",
        expected_symbol="gensalt",
    ),
    EvalCase(
        question="How does the application check if an email already exists during registration?",
        expected_file="src/server.py",
        expected_symbol="register",
    ),
    EvalCase(
        question="What method handles authenticating credentials and issuing a token on login?",
        expected_file="src/server.py",
        expected_symbol="login",
    ),
    EvalCase(
        question="How is the UserApp initialized with its repository dependency?",
        expected_file="src/server.py",
        expected_symbol="class UserApp",
    ),
]


def validate_citation(
    file_path: str, start_line: int, end_line: int, snippet: str, label: str
) -> bool:
    """Validate that a citation satisfies all integrity invariants."""
    if not file_path or not file_path.endswith((".py", ".ts", ".js", ".md", ".txt")):
        return False
    if start_line < 1 or end_line < start_line:
        return False
    if not snippet or not snippet.strip():
        return False
    expected_label = (
        f"{file_path}#L{start_line}"
        if start_line == end_line
        else f"{file_path}#L{start_line}-L{end_line}"
    )
    return label == expected_label


async def run_evaluation() -> None:
    print("=" * 80)
    print(" GitHub Code Repo Explainer - RAG Evaluation Benchmark")
    print(f" Target Repository: {EVAL_REPO_ID} ({len(EVAL_REPO_FILES)} source files)")
    print("=" * 80)

    # 1. Initialize local embedding model & ephemeral Chroma store
    print("\n[1/3] Initializing embedder and indexing evaluation repository...")
    start_setup = time.perf_counter()

    embedder = LocalFeatureEmbedder(dimension=256)
    vector_store = ChromaVectorStore(
        persist_dir=None,
        collection_name=f"eval_benchmark_{uuid.uuid4().hex[:8]}",
    )
    chunker = CodeChunker(chunk_size_lines=30, chunk_overlap_lines=5)

    chunks = chunker.chunk_repository(EVAL_REPO_ID, EVAL_REPO_FILES)
    contents = [c.content for c in chunks]
    embeddings = embedder.embed_texts(contents)
    vector_store.add_chunks(chunks, embeddings)

    # Mock Claude LLM for prompt generation during evaluation
    mock_llm = ClaudeLLMService(api_key="mock_key_for_eval", model="claude-3-7-sonnet")
    _query_service = QueryService(
        vector_store=vector_store,
        embedding_model=embedder,
        llm_service=mock_llm,
        default_top_k=3,
    )
    _ = _query_service
    print(
        f"[OK] Indexed {len(EVAL_REPO_FILES)} files into {len(chunks)} chunks "
        f"in {time.perf_counter() - start_setup:.2f}s"
    )

    # 2. Run retrieval & citation evaluation across 15 questions
    print("\n[2/3] Evaluating 15 technical questions against retrieved code...")
    hits = 0
    total_citations = 0
    valid_citations = 0

    print("-" * 80)
    print(f"{'#':<3} {'Target File':<16} {'Target Symbol':<20} {'Hit?':<6} {'Citations':<10}")
    print("-" * 80)

    for idx, case in enumerate(EVALUATION_SET, 1):
        # Embed question and retrieve top chunks
        query_vec = embedder.embed_query(case.question)
        retrieval_results = vector_store.search(
            query_embedding=query_vec,
            repo_id=EVAL_REPO_ID,
            limit=3,
        )

        # Check retrieval hit: expected file and expected symbol in retrieved chunks
        hit = False
        for res in retrieval_results:
            c = res.chunk
            if c.file_path == case.expected_file and case.expected_symbol in c.content:
                hit = True
                break

        if hit:
            hits += 1

        # Check citation validity for each retrieved chunk
        citations_valid = True
        for res in retrieval_results:
            c = res.chunk
            total_citations += 1
            is_valid = validate_citation(
                file_path=c.file_path,
                start_line=c.start_line,
                end_line=c.end_line,
                snippet=c.content,
                label=c.citation_label,
            )
            if is_valid:
                valid_citations += 1
            else:
                citations_valid = False

        status_hit = "[PASS]" if hit else "[FAIL]"
        status_cit = "[VALID]" if citations_valid else "[INVALID]"
        print(
            f"{idx:<3} {case.expected_file:<16} {case.expected_symbol:<20} "
            f"{status_hit:<8} {status_cit:<10}"
        )

    # 3. Report Metrics
    hit_rate = (hits / len(EVALUATION_SET)) * 100
    citation_rate = (valid_citations / total_citations) * 100 if total_citations > 0 else 0

    print("=" * 80)
    print(" BENCHMARK RESULTS SUMMARY")
    print("=" * 80)
    print(f"Total Questions Evaluated:  {len(EVALUATION_SET)}")
    print(f"Retrieval Hits:             {hits} / {len(EVALUATION_SET)}")
    print(f"Retrieval Hit Rate:         {hit_rate:.1f}%")
    print(f"Total Citations Checked:    {total_citations}")
    print(f"Valid Citations:            {valid_citations} / {total_citations}")
    print(f"Citation Validity Rate:     {citation_rate:.1f}%")
    print("=" * 80)

    # Enforce quality threshold: hit rate >= 80%, citation validity = 100%
    if hit_rate < 80.0 or citation_rate < 100.0:
        print("\n[FAILED] Evaluation thresholds not met!")
        sys.exit(1)
    else:
        print("\n[PASSED] All evaluation criteria successfully met!")


if __name__ == "__main__":
    asyncio.run(run_evaluation())
