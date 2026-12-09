"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  Copy,
  ExternalLink,
  FileCode,
  Loader2,
  RefreshCw,
  Sparkles,
  X,
} from "lucide-react";
import { getRepoFile } from "@/lib/api";
import { categorizeError } from "@/lib/error-utils";
import { buildGitHubBlobUrl } from "@/lib/github-url";
import type { Citation } from "@/lib/types";

interface CitationPanelProps {
  citation: Citation | null;
  owner: string;
  repo: string;
  commitSha?: string | null;
  branch?: string | null;
  isOpen: boolean;
  onClose: () => void;
  onExplainFile?: (filePath: string, triggerEl: HTMLElement) => void;
  triggerRef?: React.RefObject<HTMLElement | null>;
}

interface CitationPanelBodyProps {
  citation: Citation;
  owner: string;
  repo: string;
  commitSha?: string | null;
  branch?: string | null;
  onClose: () => void;
  onExplainFile?: (filePath: string, triggerEl: HTMLElement) => void;
  triggerRef?: React.RefObject<HTMLElement | null>;
}

function CitationPanelBody({
  citation,
  owner,
  repo,
  commitSha,
  branch,
  onClose,
  onExplainFile,
  triggerRef,
}: CitationPanelBodyProps) {
  const [content, setContent] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const panelRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const highlightedLineRef = useRef<HTMLDivElement | null>(null);

  const repoId = `${owner}/${repo}`;

  // Handle ESC key to close
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  // Prevent background body scroll when open and restore focus on close
  useEffect(() => {
    const originalOverflow = document.body.style.overflow;
    const triggerEl = triggerRef?.current ?? null;
    document.body.style.overflow = "hidden";

    requestAnimationFrame(() => {
      closeButtonRef.current?.focus();
    });

    return () => {
      document.body.style.overflow = originalOverflow;
      triggerEl?.focus();
    };
  }, [triggerRef]);

  // Fetch full file content on mount / citation key change
  useEffect(() => {
    let active = true;

    getRepoFile(repoId, citation.file_path)
      .then((data) => {
        if (!active) return;
        setContent(data.content);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        const msg =
          err instanceof Error ? err.message : "Failed to load file content.";
        setError(msg);
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [citation.file_path, repoId]);

  // Scroll cited lines into view once content is rendered
  useEffect(() => {
    if (!loading && content && highlightedLineRef.current) {
      const timeoutId = setTimeout(() => {
        highlightedLineRef.current?.scrollIntoView({
          block: "center",
          behavior: "smooth",
        });
      }, 60);
      return () => clearTimeout(timeoutId);
    }
  }, [loading, content]);

  const effectiveSha = citation.commit_sha?.trim() || commitSha?.trim() || null;
  const githubUrl = buildGitHubBlobUrl(
    owner,
    repo,
    citation,
    effectiveSha || branch,
  );

  const lines = content !== null ? content.split("\n") : [];
  const isSingleLine = citation.start_line === citation.end_line;
  const lineLabel = isSingleLine
    ? `Line ${citation.start_line}`
    : `Lines ${citation.start_line}–${citation.end_line}`;

  async function handleCopyCode() {
    const textToCopy = content || citation.snippet || "";
    try {
      await navigator.clipboard.writeText(textToCopy);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard denied
    }
  }

  return (
    <div className="fixed inset-0 z-50 overflow-hidden" role="presentation">
      <div
        className="fixed inset-0 bg-black/60 backdrop-blur-xs transition-opacity duration-200"
        aria-hidden="true"
        onClick={onClose}
      />

      <div aria-live="polite" className="sr-only">
        {loading
          ? `Loading file ${citation.file_path}`
          : `Showing file ${citation.file_path}, ${lineLabel} highlighted.`}
      </div>

      <aside
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="citation-viewer-title"
        aria-describedby="citation-viewer-desc"
        className="fixed inset-x-0 bottom-0 z-50 flex max-h-[90vh] flex-col rounded-t-2xl border-t border-border bg-bg-primary shadow-2xl transition-transform duration-300 sm:inset-y-0 sm:right-0 sm:left-auto sm:max-h-full sm:w-[50rem] sm:max-w-[90vw] sm:rounded-none sm:border-t-0 sm:border-l"
      >
        <header className="flex shrink-0 items-center justify-between border-b border-border px-5 py-4">
          <div className="min-w-0 flex-1 pr-3">
            <div className="flex items-center gap-2 font-mono text-sm font-semibold text-text-primary">
              <FileCode
                size={16}
                className="shrink-0 text-text-secondary"
                aria-hidden="true"
              />
              <h2
                id="citation-viewer-title"
                className="truncate"
                title={citation.file_path}
              >
                {citation.file_path}
              </h2>
            </div>
            <p
              id="citation-viewer-desc"
              className="mt-0.5 text-xs text-text-secondary"
            >
              Cited {lineLabel.toLowerCase()}
              {content !== null && ` • ${lines.length} total lines`}
              {effectiveSha && ` • Commit ${effectiveSha.slice(0, 7)}`}
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {onExplainFile && (
              <button
                type="button"
                onClick={(e) =>
                  onExplainFile(citation.file_path, e.currentTarget)
                }
                className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2.5 py-1.5 text-xs font-medium text-accent-fg transition-colors duration-150 hover:border-accent-fg hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <Sparkles size={13} aria-hidden="true" />
                <span>Explain</span>
              </button>
            )}
            <button
              type="button"
              onClick={handleCopyCode}
              aria-label={copied ? "Copied to clipboard" : "Copy source code"}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2.5 py-1.5 text-xs font-medium text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {copied ? (
                <>
                  <Check
                    size={13}
                    className="text-success"
                    aria-hidden="true"
                  />
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <Copy size={13} aria-hidden="true" />
                  <span>Copy</span>
                </>
              )}
            </button>

            <a
              href={githubUrl}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`Open ${citation.file_path} on GitHub`}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2.5 py-1.5 text-xs font-medium text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <ExternalLink size={13} aria-hidden="true" />
              <span className="hidden sm:inline">GitHub</span>
            </a>

            <button
              ref={closeButtonRef}
              type="button"
              onClick={onClose}
              aria-label="Close file viewer (Escape)"
              className="inline-flex h-8 w-8 items-center justify-center rounded-[var(--radius-sm)] border border-border bg-bg-secondary text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        </header>

        <div className="flex-1 overflow-y-auto overscroll-contain bg-bg-code font-mono text-xs text-text-primary">
          {loading && (
            <div className="flex h-64 flex-col items-center justify-center gap-3 text-text-secondary">
              <Loader2
                size={24}
                className="animate-spin text-accent"
                aria-hidden="true"
              />
              <span className="text-xs">Loading {citation.file_path}...</span>
            </div>
          )}

          {!loading &&
            error &&
            (() => {
              const errInfo = categorizeError(
                error,
                "Check that the backend server is running and that the file was indexed.",
              );
              return (
                <div className="p-6">
                  <div className="rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-4 text-xs text-text-primary">
                    <div className="flex items-start gap-2.5">
                      <AlertCircle
                        size={16}
                        className="mt-0.5 shrink-0 text-danger"
                        aria-hidden="true"
                      />
                      <div className="min-w-0 flex-1">
                        <h4 className="font-semibold text-danger">
                          {errInfo.title}
                        </h4>
                        <p className="mt-1 text-text-secondary">
                          <strong className="font-medium text-text-primary">
                            What happened:
                          </strong>{" "}
                          {errInfo.whatHappened}
                        </p>
                        <p className="mt-1 text-text-secondary">
                          <strong className="font-medium text-text-primary">
                            What to do next:
                          </strong>{" "}
                          {errInfo.whatToDoNext}
                        </p>

                        <div className="mt-3">
                          <button
                            type="button"
                            onClick={() => {
                              setLoading(true);
                              setError(null);
                              getRepoFile(repoId, citation.file_path)
                                .then((data) => {
                                  setContent(data.content);
                                  setLoading(false);
                                })
                                .catch((err) => {
                                  const msg =
                                    err instanceof Error
                                      ? err.message
                                      : "Failed to load file content.";
                                  setError(msg);
                                  setLoading(false);
                                });
                            }}
                            className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] bg-accent px-3 py-1.5 text-xs font-medium text-accent-text transition-colors hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                          >
                            <RefreshCw size={12} aria-hidden="true" />
                            <span>Retry Loading File</span>
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>

                  {citation.snippet && (
                    <div className="mt-4">
                      <p className="text-xs font-medium text-text-secondary">
                        Showing indexed snippet from citation:
                      </p>
                      <div className="mt-2 overflow-x-auto rounded-[var(--radius-sm)] border border-border bg-bg-primary p-3">
                        <pre className="text-xs leading-relaxed">
                          <code>{citation.snippet}</code>
                        </pre>
                      </div>
                    </div>
                  )}
                </div>
              );
            })()}

          {!loading && !error && content !== null && (
            <div className="min-w-full overflow-x-auto py-2">
              <div className="inline-block min-w-full">
                {lines.map((lineText, idx) => {
                  const lineNumber = idx + 1;
                  const isHighlighted =
                    lineNumber >= citation.start_line &&
                    lineNumber <= citation.end_line;
                  const isFirstHighlighted =
                    lineNumber === citation.start_line;

                  return (
                    <div
                      key={lineNumber}
                      id={`line-${lineNumber}`}
                      ref={isFirstHighlighted ? highlightedLineRef : null}
                      data-highlighted={isHighlighted ? "true" : undefined}
                      aria-current={isHighlighted ? "true" : undefined}
                      className={`flex w-full min-w-max items-stretch transition-colors duration-100 ${
                        isHighlighted
                          ? "border-l-4 border-accent bg-accent/15 font-medium dark:bg-accent/25"
                          : "border-l-4 border-transparent hover:bg-bg-tertiary/50"
                      }`}
                    >
                      <span
                        aria-hidden="true"
                        className={`w-14 shrink-0 select-none pr-4 text-right tabular-nums ${
                          isHighlighted
                            ? "font-semibold text-accent-fg"
                            : "text-text-tertiary"
                        }`}
                      >
                        {lineNumber}
                      </span>

                      <span className="flex-1 whitespace-pre pr-6">
                        {lineText || " "}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        <footer className="flex shrink-0 items-center justify-between border-t border-border bg-bg-primary px-5 py-2.5 text-[11px] text-text-secondary">
          <span>
            Press{" "}
            <kbd className="rounded border border-border bg-bg-secondary px-1.5 py-0.5 font-mono text-[10px] text-text-primary">
              Esc
            </kbd>{" "}
            to close
          </span>
          <span className="max-w-[20rem] truncate">
            {citation.file_path}:{citation.start_line}–{citation.end_line}
          </span>
        </footer>
      </aside>
    </div>
  );
}

export function CitationPanel({
  citation,
  owner,
  repo,
  commitSha,
  branch,
  isOpen,
  onClose,
  onExplainFile,
  triggerRef,
}: CitationPanelProps) {
  if (!isOpen || !citation) return null;

  return (
    <CitationPanelBody
      key={`${owner}/${repo}:${citation.file_path}:${citation.start_line}-${citation.end_line}`}
      citation={citation}
      owner={owner}
      repo={repo}
      commitSha={commitSha}
      branch={branch}
      onClose={onClose}
      onExplainFile={onExplainFile}
      triggerRef={triggerRef}
    />
  );
}
