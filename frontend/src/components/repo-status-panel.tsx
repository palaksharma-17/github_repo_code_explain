"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2, RotateCcw, Trash2 } from "lucide-react";
import { deleteRepo, submitRepo } from "@/lib/api";
import { categorizeError } from "@/lib/error-utils";
import type { StatusResponse } from "@/lib/types";


interface RepoStatusPanelProps {
  statusData: StatusResponse | null;
  owner: string;
  repo: string;
  isPolling: boolean;
  onRefresh: () => void;
}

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
      await submitRepo({ url: `https://github.com/${repoId}`, force: true });
      onRefresh();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Failed to restart indexing.",
      );
    } finally {
      setIsReindexing(false);
    }
  }

  const currentStatus = statusData?.status ?? "pending";

  return (
    <section className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-semibold text-text-primary">
              {repoId}
            </h1>
            <span
              className={`inline-flex items-center gap-1 rounded-[var(--radius-sm)] px-2 py-0.5 text-xs font-medium ${
                currentStatus === "completed"
                  ? "bg-bg-primary text-success border border-border"
                  : currentStatus === "failed"
                    ? "bg-bg-primary text-danger border border-border"
                    : "bg-bg-primary text-warning border border-border"
              }`}
            >
              {isPolling && (
                <Loader2 size={12} className="animate-spin" aria-hidden="true" />
              )}
              {currentStatus.toUpperCase()}
            </span>
          </div>
          <p className="mt-1 text-xs text-text-secondary">
            Repository URL: https://github.com/{repoId}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {currentStatus === "failed" && (
            <button
              type="button"
              onClick={handleReindex}
              disabled={isReindexing}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-1.5 text-xs font-medium text-text-primary transition-colors duration-150 hover:bg-bg-tertiary disabled:opacity-60"
            >
              <RotateCcw size={13} aria-hidden="true" />
              {isReindexing ? "Restarting..." : "Retry Indexing"}
            </button>
          )}

          {!showConfirmDelete ? (
            <button
              type="button"
              onClick={() => setShowConfirmDelete(true)}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-primary px-3 py-1.5 text-xs font-medium text-danger transition-colors duration-150 hover:bg-bg-tertiary"
            >
              <Trash2 size={13} aria-hidden="true" />
              Delete Index
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <span className="text-xs text-text-secondary">Confirm delete?</span>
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
                className="rounded-[var(--radius-md)] border border-border bg-bg-primary px-2.5 py-1 text-xs font-medium text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary"
              >
                Cancel
              </button>
            </div>
          )}
        </div>
      </div>

      {actionError && (
        <div
          role="alert"
          className="mt-4 flex items-center gap-2 rounded-[var(--radius-md)] border border-danger/30 bg-bg-primary p-3 text-xs text-danger"
        >
          <AlertCircle size={14} className="shrink-0" aria-hidden="true" />
          <span>{actionError}</span>
        </div>
      )}

      {currentStatus === "failed" && statusData?.error && (() => {
        const failureInfo = categorizeError(
          statusData.error,
          "Click 'Retry Indexing' above or verify repository permissions on GitHub."
        );
        return (
          <div
            role="alert"
            className="mt-4 rounded-[var(--radius-md)] border border-danger/30 bg-bg-primary p-4 text-xs text-text-primary"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle size={16} className="shrink-0 text-danger mt-0.5" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <h4 className="font-semibold text-danger">{failureInfo.title}</h4>
                <p className="mt-1 text-text-secondary">
                  <strong className="font-medium text-text-primary">What happened:</strong>{" "}
                  {failureInfo.whatHappened}
                </p>
                <p className="mt-1 text-text-secondary">
                  <strong className="font-medium text-text-primary">What to do next:</strong>{" "}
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


      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4 border-t border-border pt-4">
        <div>
          <span className="block text-[11px] text-text-tertiary">Files Indexed</span>
          <span className="mt-0.5 block text-base font-semibold text-text-primary">
            {statusData?.files_indexed ?? 0}
          </span>
        </div>
        <div>
          <span className="block text-[11px] text-text-tertiary">Chunks Stored</span>
          <span className="mt-0.5 block text-base font-semibold text-text-primary">
            {statusData?.chunks_indexed ?? 0}
          </span>
        </div>
        <div>
          <span className="block text-[11px] text-text-tertiary">Processing Time</span>
          <span className="mt-0.5 block text-base font-semibold text-text-primary">
            {statusData?.duration_seconds
              ? `${statusData.duration_seconds.toFixed(1)}s`
              : "0.0s"}
          </span>
        </div>
        <div>
          <span className="block text-[11px] text-text-tertiary">Live Status</span>
          <span className="mt-0.5 block text-base font-semibold text-text-primary">
            {currentStatus === "completed"
              ? "Ready for Q&A"
              : currentStatus === "indexing"
                ? "Indexing in progress"
                : currentStatus === "failed"
                  ? "Failed"
                  : "Pending"}
          </span>
        </div>
      </div>
    </section>
  );
}
