"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Loader2 } from "lucide-react";
import { getRepoStatus, submitRepo } from "@/lib/api";
import type { StatusResponse } from "@/lib/types";
import { RepoStatusPanel } from "@/components/repo-status-panel";
import { QASection } from "@/components/qa-section";

interface RepoClientProps {
  owner: string;
  repo: string;
}

export function RepoClient({ owner, repo }: RepoClientProps) {
  const [statusData, setStatusData] = useState<StatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [isPolling, setIsPolling] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const repoId = `${owner}/${repo}`;

  const fetchStatus = useCallback(async () => {
    try {
      const data = await getRepoStatus(repoId);
      setStatusData(data);
      setErrorMessage(null);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load repository status.";
      setErrorMessage(message);
      return null;
    } finally {
      setLoading(false);
    }
  }, [repoId]);

  async function handleStartIndexing() {
    setIsSubmitting(true);
    setErrorMessage(null);
    try {
      await submitRepo({ url: `https://github.com/${repoId}` });
      await fetchStatus();
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to start indexing."
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  useEffect(() => {
    let timer: NodeJS.Timeout | null = null;
    let active = true;

    async function poll() {
      const data = await fetchStatus();
      if (!active) return;

      if (data && (data.status === "pending" || data.status === "indexing")) {
        setIsPolling(true);
        timer = setTimeout(poll, 2000);
      } else {
        setIsPolling(false);
      }
    }

    poll();

    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [fetchStatus]);

  if (loading) {
    return (
      <div className="flex flex-1 items-center justify-center p-12">
        <div className="flex items-center gap-3 text-sm text-text-secondary">
          <Loader2 size={16} className="animate-spin" aria-hidden="true" />
          <span>Loading repository details...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-4xl px-6 py-8">
      <div className="mb-6">
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 text-xs text-text-secondary transition-colors duration-150 hover:text-text-primary"
        >
          <ArrowLeft size={14} aria-hidden="true" />
          <span>Back to Home</span>
        </Link>
      </div>

      {errorMessage && !statusData && (
        <div
          role="alert"
          className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6 text-sm text-danger"
        >
          <p className="font-semibold">Unable to find repository</p>
          <p className="mt-1 text-xs text-text-secondary">{errorMessage}</p>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={handleStartIndexing}
              disabled={isSubmitting}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-accent px-3.5 py-1.5 text-xs font-medium text-accent-text transition-colors duration-150 hover:bg-accent-hover disabled:opacity-60"
            >
              {isSubmitting ? (
                <>
                  <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                  <span>Starting indexing...</span>
                </>
              ) : (
                <span>Index this repository now</span>
              )}
            </button>
            <Link
              href="/"
              className="inline-flex items-center rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary"
            >
              Back to Home
            </Link>
          </div>
        </div>
      )}

      {statusData && (
        <>
          <RepoStatusPanel
            statusData={statusData}
            owner={owner}
            repo={repo}
            isPolling={isPolling}
            onRefresh={fetchStatus}
          />

          {statusData.status === "completed" && (
            <QASection owner={owner} repo={repo} />
          )}

          {(statusData.status === "pending" || statusData.status === "indexing") && (
            <div className="mt-8 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6 text-center">
              <Loader2 size={20} className="mx-auto animate-spin text-text-secondary" aria-hidden="true" />
              <h2 className="mt-3 text-sm font-semibold text-text-primary">
                Repository indexing in progress
              </h2>
              <p className="mt-1 text-xs text-text-secondary">
                Files are being retrieved and embedded. The question interface will automatically appear once indexing is complete.
              </p>
            </div>
          )}
        </>
      )}
    </div>
  );
}
