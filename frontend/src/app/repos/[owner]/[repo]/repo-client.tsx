"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowLeft, Loader2, RefreshCw } from "lucide-react";
import { getRepoStatus, submitRepo } from "@/lib/api";
import { type AppErrorInfo, categorizeError } from "@/lib/error-utils";
import type { StatusResponse } from "@/lib/types";
import { RepoStatusPanel } from "@/components/repo-status-panel";
import { QASection } from "@/components/qa-section";
import { ErrorBoundary } from "@/components/error-boundary";

interface RepoClientProps {
  owner: string;
  repo: string;
}

export function RepoClient({ owner, repo }: RepoClientProps) {
  const [statusData, setStatusData] = useState<StatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [isPolling, setIsPolling] = useState(false);
  const [errorInfo, setErrorInfo] = useState<AppErrorInfo | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSlowNetwork, setIsSlowNetwork] = useState(false);

  const repoId = `${owner}/${repo}`;

  const fetchStatus = useCallback(async () => {
    try {
      const data = await getRepoStatus(repoId);
      setStatusData(data);
      setErrorInfo(null);
      return data;
    } catch (err) {
      const info = categorizeError(
        err,
        "Make sure the repository exists on GitHub and that the backend server is online."
      );
      setErrorInfo(info);
      return null;
    } finally {
      setLoading(false);
    }
  }, [repoId]);

  // Detect slow network loading (if initial fetch exceeds 3.5s)
  useEffect(() => {
    if (!loading) {
      setIsSlowNetwork(false);
      return;
    }
    const timer = setTimeout(() => {
      setIsSlowNetwork(true);
    }, 3500);
    return () => clearTimeout(timer);
  }, [loading]);

  async function handleStartIndexing() {
    setIsSubmitting(true);
    setErrorInfo(null);
    try {
      await submitRepo({ url: `https://github.com/${repoId}` });
      await fetchStatus();
    } catch (err) {
      const info = categorizeError(
        err,
        "Check that the repository name is spelled correctly and is publicly accessible."
      );
      setErrorInfo(info);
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
      <div className="flex flex-1 flex-col items-center justify-center p-12 text-center" aria-live="polite">
        <div className="flex items-center gap-3 text-sm text-text-secondary">
          <Loader2 size={18} className="animate-spin text-accent" aria-hidden="true" />
          <span className="font-medium">Loading repository details for {repoId}...</span>
        </div>
        {isSlowNetwork && (
          <p className="mt-2 text-xs text-text-tertiary">
            Taking longer than usual. The connection appears slow; please wait or check your network.
          </p>
        )}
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

      {/* Error state with What Happened & What To Do Next */}
      {errorInfo && !statusData && (
        <div
          role="alert"
          aria-live="assertive"
          className="rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-6 text-sm text-text-primary shadow-xs"
        >
          <div className="flex items-start gap-3">
            <AlertCircle size={20} className="shrink-0 text-danger mt-0.5" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <h2 className="text-base font-semibold text-text-primary">{errorInfo.title}</h2>
              <div className="mt-2 rounded-[var(--radius-sm)] border border-border bg-bg-primary p-3 text-xs leading-relaxed">
                <p className="text-text-secondary">
                  <strong className="font-medium text-text-primary">What happened:</strong>{" "}
                  {errorInfo.whatHappened}
                </p>
                <p className="mt-2 text-text-secondary">
                  <strong className="font-medium text-text-primary">What to do next:</strong>{" "}
                  {errorInfo.whatToDoNext}
                </p>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={handleStartIndexing}
                  disabled={isSubmitting}
                  className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-accent px-4 py-2 text-xs font-medium text-accent-text transition-colors duration-150 hover:bg-accent-hover disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {isSubmitting ? (
                    <>
                      <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                      <span>Initiating Indexing...</span>
                    </>
                  ) : (
                    <span>Index This Repository Now</span>
                  )}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setLoading(true);
                    fetchStatus();
                  }}
                  className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-2 text-xs font-medium text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <RefreshCw size={13} aria-hidden="true" />
                  <span>Retry Check</span>
                </button>

                <Link
                  href="/"
                  className="inline-flex items-center rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-2 text-xs font-medium text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  Back to Home
                </Link>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Main repository panels with localized Error Boundaries */}
      {statusData && (
        <>
          <ErrorBoundary componentName="Repository Status Panel">
            <RepoStatusPanel
              statusData={statusData}
              owner={owner}
              repo={repo}
              isPolling={isPolling}
              onRefresh={fetchStatus}
            />
          </ErrorBoundary>

          {statusData.status === "completed" && (
            <ErrorBoundary componentName="Repository Q&A Section">
              <QASection owner={owner} repo={repo} />
            </ErrorBoundary>
          )}

          {(statusData.status === "pending" || statusData.status === "indexing") && (
            <div
              className="mt-8 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6 text-center"
              aria-live="polite"
            >
              <div className="flex items-center justify-center gap-2">
                <Loader2 size={18} className="animate-spin text-accent" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-text-primary">
                  Repository indexing in progress
                </h2>
              </div>
              <p className="mt-2 text-xs text-text-secondary max-w-md mx-auto">
                <strong className="font-medium text-text-primary">What happened:</strong> Files are
                currently being retrieved from GitHub and embedded into the vector store.
              </p>
              <p className="mt-1 text-xs text-text-secondary max-w-md mx-auto">
                <strong className="font-medium text-text-primary">What to do next:</strong> Stay on
                this page. This view polls automatically every 2 seconds and will display the question
                interface as soon as indexing is complete.
              </p>
            </div>
          )}
        </>
      )}
    </div>
  );
}
