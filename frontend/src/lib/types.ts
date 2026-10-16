/**
 * TypeScript types mirroring the backend Pydantic schemas.
 *
 * Keep these in sync with backend/app/api/schemas.py and
 * backend/app/ingestion/state.py.
 */

export type IndexStatus = "pending" | "indexing" | "completed" | "failed";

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
  message: string;
}

/* ------------------------------------------------------------------ */
/* GET /repos/{repo_id}/status                                        */
/* ------------------------------------------------------------------ */

export interface StatusResponse {
  repo_id: string;
  status: IndexStatus;
  files_indexed: number;
  chunks_indexed: number;
  duration_seconds: number;
  error: string | null;
}

/* ------------------------------------------------------------------ */
/* POST /repos/{repo_id}/ask                                          */
/* ------------------------------------------------------------------ */

export interface AskRequest {
  question: string;
  top_k?: number;
  stream?: boolean;
}

export interface Citation {
  file_path: string;
  start_line: number;
  end_line: number;
  label: string;
  snippet: string;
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
