"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { AlertCircle, ArrowLeft, Loader2, RefreshCw } from "lucide-react";
import { getRepoStatus, submitRepo } from "@/lib/api";
import { type AppErrorInfo, categorizeError } from "@/lib/error-utils";
import type { Citation, StatusResponse } from "@/lib/types";
import { ErrorBoundary } from "@/components/error-boundary";
import { RepoStatusPanel } from "@/components/repo-status-panel";

const RepoExplanation = dynamic(
  () =>
    import("@/components/repo-explanation").then((mod) => mod.RepoExplanation),
  {
    loading: () => (
      <div className="mt-8 space-y-6">
        <div className="rounded-[var(--radius-md)] border border-border bg-bg-primary p-6">
          <div className="h-6 w-48 animate-pulse rounded bg-bg-tertiary" />
          <div className="mt-6 min-h-[480px] rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6 animate-pulse" />
        </div>
        <div className="min-h-[260px] rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6 animate-pulse" />
      </div>
    ),
  },
);

const QASection = dynamic(
  () => import("@/components/qa-section").then((mod) => mod.QASection),
  {
    loading: () => (
      <div className="mt-8 min-h-[260px] rounded-[var(--radius-md)] border border-border bg-bg-primary p-6 animate-pulse" />
    ),
  },
);

const CitationPanel = dynamic(
  () => import("@/components/citation-panel").then((mod) => mod.CitationPanel),
  { ssr: false },
);

const ItemExplainDrawer = dynamic(
  () =>
    import("@/components/item-explain-drawer").then(
      (mod) => mod.ItemExplainDrawer,
    ),
  { ssr: false },
);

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
  const [suggestedQuestions, setSuggestedQuestions] = useState<string[]>([]);

  // Shared citation inspection panel across explanation, folder tree, and chat
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
  const [isPanelOpen, setIsPanelOpen] = useState(false);
  const citationTriggerRef = useRef<HTMLElement | null>(null);

  // On-click single file / folder explainer drawer
  const [explainTarget, setExplainTarget] = useState<{
    path: string;
    type: "file" | "dir";
  } | null>(null);
  const [isExplainOpen, setIsExplainOpen] = useState(false);
  const explainTriggerRef = useRef<HTMLElement | null>(null);

  const repoId = `${owner}/${repo}`;

  const handleExplainItem = useCallback(
    (path: string, type: "file" | "dir", triggerEl: HTMLElement) => {
      explainTriggerRef.current = triggerEl;
      setExplainTarget({ path, type });
      setIsExplainOpen(true);
    },
    [],
  );

  const handleCloseExplain = useCallback(() => {
    setIsExplainOpen(false);
  }, []);

  const handleOpenCitation = useCallback(
    (citation: Citation, triggerEl: HTMLElement) => {
      citationTriggerRef.current = triggerEl;
      const enriched: Citation = citation.commit_sha
        ? citation
        : { ...citation, commit_sha: statusData?.commit_sha ?? null };
      setActiveCitation(enriched);
      setIsPanelOpen(true);
    },
    [statusData?.commit_sha],
  );

  const handleCloseCitation = useCallback(() => {
    setIsPanelOpen(false);
  }, []);

  const fetchStatus = useCallback(async () => {
    try {
      const data = await getRepoStatus(repoId);
      setStatusData(data);
      setErrorInfo(null);
      return data;
    } catch (err) {
      const info = categorizeError(
        err,
        "Make sure the repository exists on GitHub and that the backend server is online.",
      );
      setErrorInfo(info);
      return null;
    } finally {
      setIsSlowNetwork(false);
      setLoading(false);
    }
  }, [repoId]);

  // Detect slow network loading (if initial fetch exceeds 3.5s)
  useEffect(() => {
    if (!loading) return;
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
        "Check that the repository name is spelled correctly and is publicly accessible.",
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

      if (
        data &&
        (data.status === "queued" ||
          data.status === "fetching" ||
          data.status === "chunking" ||
          data.status === "embedding")
      ) {
        setIsPolling(true);
        timer = setTimeout(poll, 1200);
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

      {loading && (
        <div className="min-h-[980px] space-y-6" aria-live="polite">
          {/* Immediate SSR semantic repo header so LCP paints cleanly without waiting for /status */}
          <section className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-5">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="text-2xl font-bold tracking-tight text-text-primary sm:text-3xl">
                    {repoId}
                  </h1>
                  <span className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-0.5 text-xs font-medium text-text-secondary">
                    <Loader2
                      size={12}
                      className="animate-spin text-accent"
                      aria-hidden="true"
                    />
                    <span>CONNECTING</span>
                  </span>
                </div>
                <p className="mt-1.5 max-w-2xl text-sm text-text-secondary">
                  RAG overview, indexed folder tree, key modules, and citation-backed
                  chat for https://github.com/{repoId}
                </p>
                {isSlowNetwork && (
                  <p className="mt-1.5 text-xs text-text-secondary">
                    Taking longer than usual. The connection appears slow;
                    please wait or check your network.
                  </p>
                )}
              </div>
              <div className="h-8 w-44 animate-pulse rounded-[var(--radius-md)] bg-bg-tertiary" />
            </div>
          </section>

          {/* Reserved explanation + folder tree + Q&A skeletons to keep CLS = 0 */}
          <div className="rounded-[var(--radius-md)] border border-border bg-bg-primary p-6">
            <h2 className="text-lg font-semibold text-text-primary">
              Repository Explanation
            </h2>
            <p className="mt-0.5 text-xs text-text-secondary">
              RAG-grounded summary, tech stack, architecture, setup guide, and
              key modules.
            </p>
            <div
              className="mt-6 min-h-[480px] space-y-4 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6 animate-pulse"
              aria-hidden="true"
            >
              <div className="h-4 w-3/4 rounded bg-bg-tertiary" />
              <div className="h-4 w-2/3 rounded bg-bg-tertiary" />
              <div className="grid gap-3 pt-4 sm:grid-cols-2">
                <div className="h-24 rounded-[var(--radius-md)] bg-bg-tertiary" />
                <div className="h-24 rounded-[var(--radius-md)] bg-bg-tertiary" />
              </div>
              <div className="h-32 rounded-[var(--radius-md)] bg-bg-tertiary" />
            </div>
          </div>

          <div
            className="min-h-[260px] rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6 animate-pulse"
            aria-hidden="true"
          >
            <div className="h-4 w-40 rounded bg-bg-tertiary" />
            <div className="mt-4 h-40 w-full rounded bg-bg-tertiary" />
          </div>
        </div>
      )}

      {/* Error state with What Happened & What To Do Next */}
      {errorInfo && !statusData && (
        <div
          role="alert"
          aria-live="assertive"
          className="rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-6 text-sm text-text-primary shadow-xs"
        >
          <div className="flex items-start gap-3">
            <AlertCircle
              size={20}
              className="mt-0.5 shrink-0 text-danger"
              aria-hidden="true"
            />
            <div className="min-w-0 flex-1">
              <h2 className="text-base font-semibold text-text-primary">
                {errorInfo.title}
              </h2>
              <div className="mt-2 rounded-[var(--radius-sm)] border border-border bg-bg-primary p-3 text-xs leading-relaxed">
                <p className="text-text-secondary">
                  <strong className="font-medium text-text-primary">
                    What happened:
                  </strong>{" "}
                  {errorInfo.whatHappened}
                </p>
                <p className="mt-2 text-text-secondary">
                  <strong className="font-medium text-text-primary">
                    What to do next:
                  </strong>{" "}
                  {errorInfo.whatToDoNext}
                </p>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={handleStartIndexing}
                  disabled={isSubmitting}
                  className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-accent px-4 py-2 text-xs font-medium text-accent-text transition-colors duration-150 hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-bg-tertiary disabled:text-text-tertiary disabled:border disabled:border-border focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {isSubmitting ? (
                    <>
                      <Loader2
                        size={13}
                        className="animate-spin"
                        aria-hidden="true"
                      />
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
                  className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-2 text-xs font-medium text-text-primary transition-colors duration-150 hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <RefreshCw size={13} aria-hidden="true" />
                  <span>Retry Check</span>
                </button>

                <Link
                  href="/"
                  className="inline-flex items-center rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-2 text-xs font-medium text-text-primary transition-colors duration-150 hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  Back to Home
                </Link>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Main repository panels with reserved height + localized Error Boundaries */}
      {statusData && (
        <div className="min-h-[980px]">
          <ErrorBoundary componentName="Repository Status Panel">
            <RepoStatusPanel
              statusData={statusData}
              owner={owner}
              repo={repo}
              isPolling={isPolling}
              onRefresh={fetchStatus}
            />
          </ErrorBoundary>

          {statusData.status === "ready" && (
            <>
              <ErrorBoundary componentName="Repository Explanation">
                <RepoExplanation
                  key={repoId}
                  owner={owner}
                  repo={repo}
                  statusData={statusData}
                  onOpenCitation={handleOpenCitation}
                  onExplainItem={handleExplainItem}
                  onSuggestedQuestions={setSuggestedQuestions}
                />
              </ErrorBoundary>

              <ErrorBoundary componentName="Repository Q&A Chat">
                <QASection
                  key={repoId}
                  owner={owner}
                  repo={repo}
                  commitSha={statusData.commit_sha}
                  branch={statusData.branch}
                  suggestedQuestions={suggestedQuestions}
                  onOpenCitation={handleOpenCitation}
                />
              </ErrorBoundary>
            </>
          )}

          {(statusData.status === "queued" ||
            statusData.status === "fetching" ||
            statusData.status === "chunking" ||
            statusData.status === "embedding") && (
            <div
              className="mt-8 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6 text-center"
              aria-live="polite"
            >
              <div className="flex items-center justify-center gap-2">
                <Loader2
                  size={18}
                  className="animate-spin text-accent"
                  aria-hidden="true"
                />
                <h2 className="text-sm font-semibold text-text-primary">
                  Repository ingestion in progress ({statusData.progress}%)
                </h2>
              </div>
              <p className="mt-2 mx-auto max-w-md text-xs text-text-secondary">
                <strong className="font-medium text-text-primary">
                  Current stage:
                </strong>{" "}
                {statusData.message ||
                  "Files are being retrieved from GitHub, scanned, chunked, and embedded into ChromaDB."}
              </p>
              <p className="mt-1 mx-auto max-w-md text-xs text-text-secondary">
                <strong className="font-medium text-text-primary">
                  What to do next:
                </strong>{" "}
                Stay on this page. It refreshes automatically and will display
                the repository explanation and chat once ready.
              </p>
            </div>
          )}
        </div>
      )}

      {/* Shared Side Panel / Bottom Sheet Citation & Source File Viewer */}
      <CitationPanel
        citation={activeCitation}
        owner={owner}
        repo={repo}
        commitSha={statusData?.commit_sha}
        branch={statusData?.branch}
        isOpen={isPanelOpen}
        onClose={handleCloseCitation}
        onExplainFile={(filePath, triggerEl) =>
          handleExplainItem(filePath, "file", triggerEl)
        }
        triggerRef={citationTriggerRef}
      />

      {/* Single File / Folder On-Click Explainer Drawer */}
      <ItemExplainDrawer
        repoId={repoId}
        target={explainTarget}
        commitSha={statusData?.commit_sha}
        isOpen={isExplainOpen}
        onClose={handleCloseExplain}
        onOpenCitation={handleOpenCitation}
        triggerRef={explainTriggerRef}
      />
    </div>
  );
}
