"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  FolderGit2,
  RefreshCw,
} from "lucide-react";
import { listRepos } from "@/lib/api";
import type { RepoListItem } from "@/lib/types";

interface IndexedReposListProps {
  /** When true, always renders loading, empty, and error states cleanly without shifting layout. */
  showEmptyAndErrorStates?: boolean;
}

export function IndexedReposList({
  showEmptyAndErrorStates = true,
}: IndexedReposListProps) {
  const [repos, setRepos] = useState<RepoListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  function handleRefresh() {
    setLoading(true);
    setError(null);
    setRefreshKey((prev) => prev + 1);
  }

  useEffect(() => {
    let active = true;
    listRepos()
      .then((res) => {
        if (!active) return;
        setRepos(res.repos);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : "Could not reach backend to list indexed repositories.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [refreshKey]);

  if (!showEmptyAndErrorStates && (loading || error || repos.length === 0)) {
    return null;
  }

  return (
    <section
      aria-label="Indexed repositories"
      className="mt-8 w-full min-h-[140px] text-left"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">
          Indexed Repositories {!loading && !error ? `(${repos.length})` : ""}
        </h2>
        {!loading && (
          <button
            type="button"
            onClick={handleRefresh}
            className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2 py-1 text-[11px] font-medium text-text-secondary transition-colors hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <RefreshCw size={11} aria-hidden="true" />
            <span>Refresh</span>
          </button>
        )}
      </div>

      {/* Loading skeleton */}
      {loading && (
        <div
          className="mt-3 grid gap-2 sm:grid-cols-2"
          aria-live="polite"
          aria-label="Loading indexed repositories"
        >
          {[0, 1].map((idx) => (
            <div
              key={idx}
              className="h-[62px] animate-pulse rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3.5 py-2.5"
            >
              <div className="h-3.5 w-36 rounded bg-bg-tertiary" />
              <div className="mt-2 h-2.5 w-24 rounded bg-bg-tertiary" />
            </div>
          ))}
        </div>
      )}

      {/* Error state */}
      {!loading && error && (
        <div
          role="alert"
          className="mt-3 flex items-center justify-between gap-3 rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-3.5 text-xs text-text-secondary"
        >
          <div className="flex items-center gap-2 min-w-0">
            <AlertCircle
              size={15}
              className="shrink-0 text-danger"
              aria-hidden="true"
            />
            <span className="truncate">{error}</span>
          </div>
          <button
            type="button"
            onClick={handleRefresh}
            className="shrink-0 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2.5 py-1 text-[11px] font-medium text-text-primary hover:bg-bg-tertiary"
          >
            Retry
          </button>
        </div>
      )}

      {/* Empty state */}
      {!loading && !error && repos.length === 0 && (
        <div className="mt-3 rounded-[var(--radius-md)] border border-dashed border-border bg-bg-secondary p-5 text-center text-xs text-text-secondary">
          No repositories are indexed yet. Submit a GitHub URL above to analyze
          its structure and chat with the codebase.
        </div>
      )}

      {/* Populated state */}
      {!loading && !error && repos.length > 0 && (
        <ul className="mt-2.5 grid gap-2 sm:grid-cols-2 list-none">
          {repos.map((item) => (
            <li key={item.repo_id}>
              <Link
                href={`/repos/${item.repo_id}`}
                className="flex items-center justify-between gap-3 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3.5 py-2.5 text-xs transition-colors hover:border-accent hover:bg-bg-tertiary"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 font-mono font-medium text-text-primary">
                    <FolderGit2
                      size={13}
                      className="shrink-0 text-accent"
                      aria-hidden="true"
                    />
                    <span className="truncate">{item.repo_id}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-text-secondary">
                    {item.files_indexed > 0 ? `${item.files_indexed} files • ` : ""}
                    {item.chunks_indexed} chunks
                    {item.commit_sha ? ` • ${item.commit_sha.slice(0, 7)}` : ""}
                    {item.truncated ? " • truncated" : ""}
                  </div>
                </div>
                <ArrowRight
                  size={14}
                  className="shrink-0 text-text-secondary"
                  aria-hidden="true"
                />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
