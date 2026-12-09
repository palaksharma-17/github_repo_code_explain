/**
 * Typed API client for the Code Explainer backend.
 *
 * All functions throw on non-OK responses with the detail message
 * from the backend when available.
 */

import { API_URL } from "@/lib/env";
import type {
  AskResponse,
  ChatMessage,
  CreateRepoRequest,
  CreateRepoResponse,
  DeleteResponse,
  ExplainItemResponse,
  FileContentResponse,
  RepoExplanationResponse,
  RepoListResponse,
  RepoTreeResponse,
  StatusResponse,
} from "@/lib/types";


class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const url = `${API_URL}${path}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = (await res.json()) as {
        detail?: string;
        error?: { message?: string };
      };
      if (body.error?.message) {
        detail = body.error.message;
      } else if (body.detail) {
        detail = body.detail;
      }
    } catch {
      // Could not parse error body, keep statusText.
    }
    throw new ApiError(res.status, detail);
  }

  return res.json() as Promise<T>;
}

/* ------------------------------------------------------------------ */
/* GET /repos                                                         */
/* ------------------------------------------------------------------ */

export async function listRepos(): Promise<RepoListResponse> {
  return request<RepoListResponse>("/repos");
}

/* ------------------------------------------------------------------ */
/* POST /repos                                                        */
/* ------------------------------------------------------------------ */

export async function submitRepo(
  body: CreateRepoRequest,
): Promise<CreateRepoResponse> {
  return request<CreateRepoResponse>("/repos", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

/* ------------------------------------------------------------------ */
/* GET /repos/{repo_id}/status                                        */
/* ------------------------------------------------------------------ */

export async function getRepoStatus(
  repoId: string,
): Promise<StatusResponse> {
  return request<StatusResponse>(`/repos/${encodeURIComponent(repoId)}/status`);
}

/* ------------------------------------------------------------------ */
/* GET /repos/{repo_id}/tree                                          */
/* ------------------------------------------------------------------ */

export async function getRepoTree(
  repoId: string,
): Promise<RepoTreeResponse> {
  return request<RepoTreeResponse>(`/repos/${encodeURIComponent(repoId)}/tree`);
}

/* ------------------------------------------------------------------ */
/* GET / POST /repos/{repo_id}/explain                                */
/* ------------------------------------------------------------------ */

export async function getRepoExplanation(
  repoId: string,
  force = false,
): Promise<RepoExplanationResponse> {
  if (force) {
    return request<RepoExplanationResponse>(
      `/repos/${encodeURIComponent(repoId)}/explain`,
      {
        method: "POST",
        body: JSON.stringify({ force: true }),
      },
    );
  }
  return request<RepoExplanationResponse>(
    `/repos/${encodeURIComponent(repoId)}/explain`,
  );
}

export async function explainRepoItem(
  repoId: string,
  path: string,
  targetType: "file" | "dir" = "file",
): Promise<ExplainItemResponse> {
  return request<ExplainItemResponse>(
    `/repos/${encodeURIComponent(repoId)}/explain-item`,
    {
      method: "POST",
      body: JSON.stringify({ path, target_type: targetType }),
    },
  );
}

/* ------------------------------------------------------------------ */
/* POST /repos/{repo_id}/ask (non-streaming)                          */
/* ------------------------------------------------------------------ */

export async function askQuestion(
  repoId: string,
  question: string,
  topK?: number,
  history?: ChatMessage[],
): Promise<AskResponse> {
  return request<AskResponse>(`/repos/${encodeURIComponent(repoId)}/ask`, {
    method: "POST",
    body: JSON.stringify({ question, top_k: topK, stream: false, history }),
  });
}

/* ------------------------------------------------------------------ */
/* DELETE /repos/{repo_id}                                            */
/* ------------------------------------------------------------------ */

export async function deleteRepo(
  repoId: string,
): Promise<DeleteResponse> {
  return request<DeleteResponse>(`/repos/${encodeURIComponent(repoId)}`, {
    method: "DELETE",
  });
}

/* ------------------------------------------------------------------ */
/* GET /repos/{repo_id}/files?path=...                                */
/* ------------------------------------------------------------------ */

export async function getRepoFile(
  repoId: string,
  filePath: string,
): Promise<FileContentResponse> {
  const encodedRepo = encodeURIComponent(repoId);
  const encodedPath = encodeURIComponent(filePath);
  return request<FileContentResponse>(`/repos/${encodedRepo}/files?path=${encodedPath}`);
}

export { ApiError };

