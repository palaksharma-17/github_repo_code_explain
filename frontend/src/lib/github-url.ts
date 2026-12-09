import type { Citation } from "@/lib/types";

/**
 * Build a direct GitHub blob link anchored to the cited file and line range
 * at the indexed commit SHA (falling back cleanly to branch or HEAD).
 */
export function buildGitHubBlobUrl(
  owner: string,
  repo: string,
  citation: Pick<
    Citation,
    "file_path" | "start_line" | "end_line" | "commit_sha"
  >,
  fallbackRef?: string | null,
): string {
  const rawRef = citation.commit_sha?.trim() || fallbackRef?.trim() || "HEAD";
  const encodedRef = rawRef
    .split("/")
    .filter(Boolean)
    .map(encodeURIComponent)
    .join("/");
  const encodedPath = citation.file_path
    .replace(/^\/+/, "")
    .split("/")
    .filter(Boolean)
    .map(encodeURIComponent)
    .join("/");
  const start = Math.max(1, citation.start_line);
  const end = Math.max(start, citation.end_line);
  const anchor = start === end ? `#L${start}` : `#L${start}-L${end}`;

  return `https://github.com/${encodeURIComponent(owner)}/${encodeURIComponent(
    repo,
  )}/blob/${encodedRef}/${encodedPath}${anchor}`;
}
