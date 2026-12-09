"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  GitCommitHorizontal,
  Loader2,
  RotateCcw,
  Trash2,
} from "lucide-react";
import { deleteRepo, submitRepo } from "@/lib/api";
import { categorizeError } from "@/lib/error-utils";
import type { IndexStatus, StatusResponse } from "@/lib/types";

interface RepoStatusPanelProps {
  statusData: StatusResponse | null;
  owner: string;
  repo: string;
  isPolling: boolean;
  onRefresh: () => void;
}

const STAGE_LABELS: Record<IndexStatus, string> = {
  queued: "Queued for ingestion",
  fetching: "Fetching tree & source files",
  chunking: "Scanning secrets & chunking code",
  embedding: "Embedding chunks into ChromaDB",
  ready: "Ready for Explanation & Q&A",
  failed: "Ingestion failed",
};

const ACTIVE_STAGES = new Set<IndexStatus>([
  "queued",
  "fetching",
  "chunking",
  "embedding",
]);

export function RepoStatusPanel({
  statusData,
  owner,
  repo,
  isPolling,
  onRefresh,
}: RepoStatusPanelProps) {
  const router = useRouter();
  const [isDeleting, setIsDeleting] = useState(false);
  const [showConfirmDelete, setShowConfirmDelete] = useState(false);
  const [isReindexing, setIsReindexing] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const repoId = `${owner}/${repo}`;

  async function handleDelete() {
    setIsDeleting(true);
    setActionError(null);
    try {
      await deleteRepo(repoId);
      router.push("/");
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to delete repository.",
      );
      setIsDeleting(false);
      setShowConfirmDelete(false);
    }
  }

  async function handleReindex() {
    setIsReindexing(true);
    setActionError(null);
    try {
      const targetUrl =
        statusData?.branch && statusData.branch !== "HEAD"
          ? `https://github.com/${repoId}/tree/${statusData.branch}`
          : `https://github.com/${repoId}`;
      await submitRepo({ url: targetUrl, force: true });
      onRefresh();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to restart indexing.",
      );
    } finally {
      setIsReindexing(false);
    }
  }

  const currentStatus: IndexStatus = statusData?.status ?? "queued";
  const progress = Math.max(0, Math.min(100, statusData?.progress ?? 0));
  const isActive = ACTIVE_STAGES.has(currentStatus);

  return (
    <section className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-text-primary sm:text-3xl">
              {repoId}
            </h1>
            <span
              className={`inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-0.5 text-xs font-medium ${
                currentStatus === "ready"
                  ? "text-success"
                  : currentStatus === "failed"
                    ? "text-danger"
                    : "text-warning"
              }`}
            >
              {(isPolling || isActive) && (
                <Loader2
                  size={12}
                  className="animate-spin"
                  aria-hidden="true"
                />
              )}
              {currentStatus.toUpperCase()}
            </span>

            {statusData?.commit_sha && (
              <span
                title={`Indexed commit SHA: ${statusData.commit_sha}`}
                className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-0.5 font-mono text-[11px] text-text-secondary"
              >
                <GitCommitHorizontal size={12} aria-hidden="true" />
                <span>{statusData.commit_sha.slice(0, 7)}</span>
                {statusData.branch && statusData.branch !== "HEAD" && (
                  <span className="text-text-tertiary">
                    ({statusData.branch})
                  </span>
                )}
              </span>
            )}
          </div>
          <p className="mt-1.5 max-w-2xl text-sm text-text-secondary">
            RAG overview, indexed folder tree, key modules, and citation-backed
            chat for https://github.com/{repoId}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {(currentStatus === "failed" || currentStatus === "ready") && (
            <button
              type="button"
              onClick={handleReindex}
              disabled={isReindexing}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-1.5 text-xs font-medium text-text-primary transition-colors duration-150 hover:bg-bg-tertiary disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RotateCcw
                size={13}
                className={isReindexing ? "animate-spin" : ""}
                aria-hidden="true"
              />
              <span>
                {isReindexing
                  ? "Checking..."
                  : currentStatus === "failed"
                    ? "Retry Indexing"
                    : "Check Updates"}
              </span>
            </button>
          )}

          {!showConfirmDelete ? (
            <button
              type="button"
              onClick={() => setShowConfirmDelete(true)}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-1.5 text-xs font-medium text-danger transition-colors duration-150 hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <Trash2 size={13} aria-hidden="true" />
              <span>Delete Index</span>
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <span className="text-xs text-text-secondary">
                Confirm delete?
              </span>
              <button
                type="button"
                onClick={handleDelete}
                disabled={isDeleting}
                className="rounded-[var(--radius-md)] bg-danger px-2.5 py-1 text-xs font-medium text-accent-text transition-colors duration-150 hover:bg-danger-hover disabled:opacity-60"
              >
                {isDeleting ? "Deleting..." : "Yes, Delete"}
              </button>
              <button
                type="button"
                onClick={() => setShowConfirmDelete(false)}
                disabled={isDeleting}
                className="rounded-[var(--radius-md)] border border-border bg-bg-primary px-2.5 py-1 text-xs font-medium text-text-primary transition-colors duration-150 hover:bg-bg-tertiary"
              >
                Cancel
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Live Ingestion Progress Bar */}
      {isActive && (
        <div className="mt-4 rounded-[var(--radius-sm)] border border-border bg-bg-primary p-3">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="font-medium text-text-primary">
              {statusData?.message || STAGE_LABELS[currentStatus]}
            </span>
            <span className="font-mono font-semibold text-accent-fg tabular-nums">
              {progress}%
            </span>
          </div>
          <div
            role="progressbar"
            aria-valuenow={progress}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label="Repository ingestion progress"
            className="mt-2 h-2 w-full overflow-hidden rounded-full bg-bg-tertiary"
          >
            <div
              className="h-full bg-accent transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {/* Truncation Warning Banner */}
      {statusData?.truncated && (
        <div
          role="status"
          className="mt-4 flex items-start gap-2.5 rounded-[var(--radius-md)] border border-warning/40 bg-bg-primary p-3.5 text-xs text-text-primary"
        >
          <AlertTriangle
            size={15}
            className="mt-0.5 shrink-0 text-warning"
            aria-hidden="true"
          />
          <div className="min-w-0 flex-1">
            <span className="font-semibold text-text-primary">
              Repository Partially Indexed (Truncated)
            </span>
            <p className="mt-0.5 text-text-secondary">
              {statusData.truncation_reason ||
                "This repository exceeded configured ingestion size or file caps; priority README, manifests, and core source files were kept."}
            </p>
          </div>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="mt-4 flex items-center gap-2 rounded-[var(--radius-md)] border border-danger/30 bg-bg-primary p-3 text-xs text-danger"
        >
          <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
          <span>{actionError}</span>
        </div>
      )}

      {currentStatus === "failed" &&
        statusData?.error &&
        (() => {
          const failureInfo = categorizeError(
            statusData.error,
            "Click 'Retry Indexing' above or verify repository permissions on GitHub.",
          );
          return (
            <div
              role="alert"
              className="mt-4 rounded-[var(--radius-md)] border border-danger/30 bg-bg-primary p-4 text-xs text-text-primary"
            >
              <div className="flex items-start gap-2.5">
                <AlertCircle
                  size={16}
                  className="mt-0.5 shrink-0 text-danger"
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1">
                  <h4 className="font-semibold text-danger">
                    {failureInfo.title}
                  </h4>
                  <p className="mt-1 text-text-secondary">
                    <strong className="font-medium text-text-primary">
                      What happened:
                    </strong>{" "}
                    {failureInfo.whatHappened}
                  </p>
                  <p className="mt-1 text-text-secondary">
                    <strong className="font-medium text-text-primary">
                      What to do next:
                    </strong>{" "}
                    {failureInfo.whatToDoNext}
                  </p>
                  <p className="mt-1.5 font-mono text-[10px] text-text-tertiary">
                    Raw server diagnostic: {statusData.error}
                  </p>
                </div>
              </div>
            </div>
          );
        })()}

      <div className="mt-4 grid grid-cols-2 gap-3 border-t border-border pt-4 sm:grid-cols-4">
        <div>
          <span className="block text-[11px] text-text-secondary">
            Files Indexed
          </span>
          <span className="mt-0.5 block text-base font-semibold text-text-primary">
            {statusData?.files_indexed ?? 0}
          </span>
        </div>
        <div>
          <span className="block text-[11px] text-text-secondary">
            Chunks Stored
          </span>
          <span className="mt-0.5 block text-base font-semibold text-text-primary">
            {statusData?.chunks_indexed ?? 0}
          </span>
        </div>
        <div>
          <span className="block text-[11px] text-text-secondary">
            Processing Time
          </span>
          <span className="mt-0.5 block text-base font-semibold text-text-primary">
            {statusData?.duration_seconds
              ? `${statusData.duration_seconds.toFixed(1)}s`
              : "0.0s"}
          </span>
        </div>
        <div>
          <span className="block text-[11px] text-text-secondary">
            Live Status
          </span>
          <span className="mt-0.5 block text-sm font-semibold text-text-primary">
            {STAGE_LABELS[currentStatus]}
          </span>
        </div>
      </div>
    </section>
  );
}
