/**
 * TypeScript types mirroring the backend Pydantic schemas.
 *
 * Keep these in sync with backend/app/api/schemas.py and
 * backend/app/ingestion/state.py.
 */

export type IndexStatus =
  | "queued"
  | "fetching"
  | "chunking"
  | "embedding"
  | "ready"
  | "failed";

/* ------------------------------------------------------------------ */
/* POST /repos                                                        */
/* ------------------------------------------------------------------ */

export interface CreateRepoRequest {
  url: string;
  force?: boolean;
}

export interface CreateRepoResponse {
  repo_id: string;
  status: IndexStatus;
  progress: number;
  commit_sha: string | null;
  branch: string | null;
  message: string;
}

/* ------------------------------------------------------------------ */
/* GET /repos/{repo_id}/status                                        */
/* ------------------------------------------------------------------ */

export interface StatusResponse {
  repo_id: string;
  status: IndexStatus;
  progress: number;
  message: string | null;
  commit_sha: string | null;
  branch: string | null;
  files_indexed: number;
  chunks_indexed: number;
  total_bytes: number;
  truncated: boolean;
  truncation_reason: string | null;
  duration_seconds: number;
  error: string | null;
}

/* ------------------------------------------------------------------ */
/* POST /repos/{repo_id}/ask                                          */
/* ------------------------------------------------------------------ */

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface AskRequest {
  question: string;
  top_k?: number;
  stream?: boolean;
  history?: ChatMessage[];
}

export interface Citation {
  file_path: string;
  start_line: number;
  end_line: number;
  label: string;
  snippet: string;
  commit_sha?: string | null;
}

export interface AskResponse {
  repo_id: string;
  question: string;
  answer: string;
  citations: Citation[];
  model: string;
}

export interface FileContentResponse {
  repo_id: string;
  path: string;
  content: string;
  total_lines: number;
}

export interface RepoListItem {
  repo_id: string;
  commit_sha: string | null;
  files_indexed: number;
  chunks_indexed: number;
  truncated: boolean;
  duration_seconds: number;
  indexed_at: string | null;
  has_explanation: boolean;
}

export interface RepoListResponse {
  repos: RepoListItem[];
}

export interface LanguageStat {
  language: string;
  files: number;
}

export interface FileTreeNode {
  name: string;
  path: string;
  type: "dir" | "file";
  language?: string | null;
  lines?: number | null;
  size_bytes?: number | null;
  children: FileTreeNode[];
}

export interface RepoTreeResponse {
  repo_id: string;
  total_files: number;
  languages: LanguageStat[];
  tree: FileTreeNode;
}

export interface TechStackItem {
  name: string;
  category: string;
  details: string;
  citation: string;
}

export interface ArchitectureComponent {
  name: string;
  responsibility: string;
  files: string[];
}

export interface ArchitectureInfo {
  overview: string;
  components: ArchitectureComponent[];
  data_flow: string;
}

export interface RunStep {
  title: string;
  command: string;
  notes: string;
  citation?: string;
}

export interface HowToRunInfo {
  prerequisites: string[];
  env_vars: string[];
  steps: RunStep[];
}

export interface KeyModule {
  file_path: string;
  start_line: number;
  end_line: number;
  title: string;
  description: string;
}

export interface NotableDependency {
  name: string;
  version: string;
  purpose: string;
  citation: string;
}

export interface RepoDiagrams {
  architecture_mermaid: string;
  dependency_mermaid: string;
}

export interface StartReadingStep {
  step: number;
  file_path: string;
  start_line: number;
  end_line: number;
  category: string;
  reason: string;
}

export interface RepoExplanationResponse {
  repo_id: string;
  summary: string;
  tech_stack: TechStackItem[];
  architecture: ArchitectureInfo;
  folder_structure_summary: string;
  how_to_run: HowToRunInfo;
  key_modules: KeyModule[];
  notable_dependencies?: NotableDependency[];
  start_reading?: StartReadingStep[];
  diagrams?: RepoDiagrams;
  suggested_questions: string[];
  citations: Citation[];
  model: string;
  cached: boolean;
}

export interface ExplainItemRequest {
  path: string;
  target_type: "file" | "dir";
}

export interface ExplainItemResponse {
  repo_id: string;
  path: string;
  target_type: "file" | "dir";
  summary: string;
  key_symbols: string[];
  dependencies: string[];
  citations: Citation[];
  source: "claude" | "structural";
  model: string;
}


/* ------------------------------------------------------------------ */
/* DELETE /repos/{repo_id}                                            */
/* ------------------------------------------------------------------ */

export interface DeleteResponse {
  message: string;
}

/* ------------------------------------------------------------------ */
/* SSE streaming types                                                */
/* ------------------------------------------------------------------ */

export interface SSETokenEvent {
  text: string;
}

export interface StreamCallbacks {
  onCitations: (citations: Citation[]) => void;
  onToken: (text: string) => void;
  onDone: () => void;
  onError: (error: Error) => void;
}
