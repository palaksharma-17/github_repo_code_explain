"use client";

import { useEffect, useRef, useState } from "react";
import { AlertCircle, Check, Copy, ExternalLink, FileCode, Loader2, RefreshCw, X } from "lucide-react";
import { getRepoFile } from "@/lib/api";
import { categorizeError } from "@/lib/error-utils";

import type { Citation } from "@/lib/types";


interface CitationPanelProps {
  citation: Citation | null;
  owner: string;
  repo: string;
  isOpen: boolean;
  onClose: () => void;
  triggerRef?: React.RefObject<HTMLElement | null>;
}

export function CitationPanel({
  citation,
  owner,
  repo,
  isOpen,
  onClose,
  triggerRef,
}: CitationPanelProps) {
  const [content, setContent] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const panelRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const highlightedLineRef = useRef<HTMLDivElement | null>(null);

  const repoId = `${owner}/${repo}`;

  // Handle ESC key to close and return focus
  useEffect(() => {
    if (!isOpen) return;

    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  // Prevent background body scroll when open and restore focus on close
  useEffect(() => {
    if (isOpen) {
      const originalOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";

      // Focus close button on open
      requestAnimationFrame(() => {
        closeButtonRef.current?.focus();
      });

      return () => {
        document.body.style.overflow = originalOverflow;
        // Return focus to the citation trigger element that initiated open
        if (triggerRef?.current) {
          triggerRef.current.focus();
        }
      };
    }
  }, [isOpen, triggerRef]);

  // Fetch full file content when citation changes
  useEffect(() => {
    if (!isOpen || !citation) {
      setContent(null);
      setError(null);
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setError(null);

    getRepoFile(repoId, citation.file_path)
      .then((data) => {
        if (!active) return;
        setContent(data.content);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        const msg = err instanceof Error ? err.message : "Failed to load file content.";
        setError(msg);
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [isOpen, citation, repoId]);

  // Scroll cited lines into view once content is rendered
  useEffect(() => {
    if (!loading && content && citation && highlightedLineRef.current) {
      // Use small timeout to allow layout settlement and avoid layout shift
      const timeoutId = setTimeout(() => {
        highlightedLineRef.current?.scrollIntoView({
          block: "center",
          behavior: "smooth",
        });
      }, 60);
      return () => clearTimeout(timeoutId);
    }
  }, [loading, content, citation]);

  if (!isOpen || !citation) return null;

  const githubUrl = `https://github.com/${encodeURIComponent(owner)}/${encodeURIComponent(
    repo
  )}/blob/HEAD/${citation.file_path}#L${citation.start_line}-L${citation.end_line}`;

  const lines = content !== null ? content.split("\n") : [];
  const isSingleLine = citation.start_line === citation.end_line;
  const lineLabel = isSingleLine
    ? `Line ${citation.start_line}`
    : `Lines ${citation.start_line}–${citation.end_line}`;

  async function handleCopyCode() {
    const textToCopy = content || citation?.snippet || "";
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
      {/* Backdrop overlay */}
      <div
        className="fixed inset-0 bg-black/60 backdrop-blur-xs transition-opacity duration-200"
        aria-hidden="true"
        onClick={onClose}
      />

      {/* Screen reader announcement */}
      <div aria-live="polite" className="sr-only">
        {loading
          ? `Loading file ${citation.file_path}`
          : `Showing file ${citation.file_path}, ${lineLabel} highlighted.`}
      </div>

      {/* Panel container: Bottom sheet on mobile, right side drawer on desktop */}
      <aside
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="citation-viewer-title"
        aria-describedby="citation-viewer-desc"
        className="fixed inset-x-0 bottom-0 z-50 flex max-h-[90vh] flex-col rounded-t-2xl border-t border-border bg-bg-primary shadow-2xl transition-transform duration-300 sm:inset-y-0 sm:right-0 sm:left-auto sm:max-h-full sm:w-[50rem] sm:max-w-[90vw] sm:rounded-none sm:border-t-0 sm:border-l"
      >
        {/* Header */}
        <header className="flex shrink-0 items-center justify-between border-b border-border px-5 py-4">
          <div className="min-w-0 flex-1 pr-3">
            <div className="flex items-center gap-2 font-mono text-sm font-semibold text-text-primary">
              <FileCode size={16} className="shrink-0 text-text-tertiary" aria-hidden="true" />
              <h2 id="citation-viewer-title" className="truncate" title={citation.file_path}>
                {citation.file_path}
              </h2>
            </div>
            <p id="citation-viewer-desc" className="mt-0.5 text-xs text-text-secondary">
              Cited {lineLabel.toLowerCase()}
              {content !== null && ` • ${lines.length} total lines`}
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={handleCopyCode}
              aria-label={copied ? "Copied to clipboard" : "Copy source code"}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2.5 py-1.5 text-xs font-medium text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {copied ? (
                <>
                  <Check size={13} className="text-success" aria-hidden="true" />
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

        {/* Content Area */}
        <div className="flex-1 overflow-y-auto overscroll-contain bg-bg-code font-mono text-xs text-text-primary">
          {loading && (
            <div className="flex h-64 flex-col items-center justify-center gap-3 text-text-secondary">
              <Loader2 size={24} className="animate-spin text-accent" aria-hidden="true" />
              <span className="text-xs">Loading {citation.file_path}...</span>
            </div>
          )}

          {!loading && error && (() => {
            const errInfo = categorizeError(
              error,
              "Check that the backend server is running and that the file was indexed."
            );
            return (
              <div className="p-6">
                <div className="rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-4 text-xs text-text-primary">
                  <div className="flex items-start gap-2.5">
                    <AlertCircle size={16} className="shrink-0 text-danger mt-0.5" aria-hidden="true" />
                    <div className="min-w-0 flex-1">
                      <h4 className="font-semibold text-danger">{errInfo.title}</h4>
                      <p className="mt-1 text-text-secondary">
                        <strong className="font-medium text-text-primary">What happened:</strong>{" "}
                        {errInfo.whatHappened}
                      </p>
                      <p className="mt-1 text-text-secondary">
                        <strong className="font-medium text-text-primary">What to do next:</strong>{" "}
                        {errInfo.whatToDoNext}
                      </p>

                      <div className="mt-3">
                        <button
                          type="button"
                          onClick={() => {
                            if (!citation) return;
                            setLoading(true);
                            setError(null);
                            getRepoFile(repoId, citation.file_path)
                              .then((data) => {
                                setContent(data.content);
                                setLoading(false);
                              })
                              .catch((err) => {
                                const msg = err instanceof Error ? err.message : "Failed to load file content.";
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

                {/* Graceful fallback to citation snippet */}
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
              </div>
            );
          })()}


          {!loading && !error && content !== null && (
            <div className="min-w-full overflow-x-auto py-2">
              <div className="inline-block min-w-full">
                {lines.map((lineText, idx) => {
                  const lineNumber = idx + 1;
                  const isHighlighted =
                    lineNumber >= citation.start_line && lineNumber <= citation.end_line;
                  const isFirstHighlighted = lineNumber === citation.start_line;

                  return (
                    <div
                      key={lineNumber}
                      id={`line-${lineNumber}`}
                      ref={isFirstHighlighted ? highlightedLineRef : null}
                      data-highlighted={isHighlighted ? "true" : undefined}
                      aria-current={isHighlighted ? "true" : undefined}
                      className={`flex w-full min-w-max items-stretch transition-colors duration-100 ${
                        isHighlighted
                          ? "bg-accent/15 border-l-4 border-accent font-medium dark:bg-accent/25"
                          : "border-l-4 border-transparent hover:bg-bg-tertiary/50"
                      }`}
                    >
                      {/* Line Number Column */}
                      <span
                        aria-hidden="true"
                        className={`w-14 shrink-0 select-none pr-4 text-right tabular-nums ${
                          isHighlighted
                            ? "font-semibold text-accent dark:text-accent-hover"
                            : "text-text-tertiary"
                        }`}
                      >
                        {lineNumber}
                      </span>

                      {/* Code Line Content */}
                      <span className="flex-1 pr-6 whitespace-pre">{lineText || " "}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Footer info bar */}
        <footer className="flex shrink-0 items-center justify-between border-t border-border bg-bg-primary px-5 py-2.5 text-[11px] text-text-tertiary">
          <span>Press <kbd className="rounded border border-border bg-bg-secondary px-1.5 py-0.5 font-mono text-[10px] text-text-primary">Esc</kbd> to close</span>
          <span className="truncate max-w-[20rem]">
            {citation.file_path}:{citation.start_line}–{citation.end_line}
          </span>
        </footer>
      </aside>
    </div>
  );
}
