"use client";

import { useRef, useState } from "react";

import { AlertCircle, Check, Copy, Loader2, Send, Square } from "lucide-react";
import { streamAsk } from "@/lib/sse";
import { categorizeError } from "@/lib/error-utils";
import type { Citation } from "@/lib/types";
import { CitationCard } from "@/components/citation-card";
import { CitationPanel } from "@/components/citation-panel";


interface QASectionProps {
  owner: string;
  repo: string;
}

export function QASection({ owner, repo }: QASectionProps) {
  const [question, setQuestion] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [answer, setAnswer] = useState("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [copiedAnswer, setCopiedAnswer] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);

  // Citation inspection panel state
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
  const [isPanelOpen, setIsPanelOpen] = useState(false);
  const citationTriggerRef = useRef<HTMLElement | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const repoId = `${owner}/${repo}`;

  function handleOpenCitation(citation: Citation, triggerEl: HTMLElement) {
    citationTriggerRef.current = triggerEl;
    setActiveCitation(citation);
    setIsPanelOpen(true);
  }

  function handleCloseCitation() {
    setIsPanelOpen(false);
  }


  function handleCancel() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setIsStreaming(false);
    }
  }

  function handleSubmit(e?: React.FormEvent) {
    if (e) e.preventDefault();

    const trimmed = question.trim();
    if (!trimmed || isStreaming) return;

    setError(null);
    setAnswer("");
    setCitations([]);
    setIsStreaming(true);
    setHasSearched(true);

    const controller = streamAsk(
      repoId,
      trimmed,
      {
        onCitations: (receivedCitations) => {
          setCitations(receivedCitations);
        },
        onToken: (tokenText) => {
          setAnswer((prev) => prev + tokenText);
        },
        onDone: () => {
          setIsStreaming(false);
          abortControllerRef.current = null;
        },
        onError: (err) => {
          setError(err.message || "An error occurred while querying the repository.");
          setIsStreaming(false);
          abortControllerRef.current = null;
        },
      },
      5,
    );

    abortControllerRef.current = controller;
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      handleSubmit();
    }
  }

  async function handleCopyAnswer() {
    try {
      await navigator.clipboard.writeText(answer);
      setCopiedAnswer(true);
      setTimeout(() => setCopiedAnswer(false), 2000);
    } catch {
      // Clipboard denied
    }
  }

  return (
    <section className="mt-8 rounded-[var(--radius-md)] border border-border bg-bg-primary p-6">
      <h2 className="text-lg font-semibold text-text-primary">
        Ask a Question About This Repository
      </h2>
      <p className="mt-1 text-xs text-text-secondary">
        Questions are answered using retrieved code chunks with line-level citations.
      </p>

      <form onSubmit={handleSubmit} className="mt-4">
        <label htmlFor="repo-question" className="sr-only">
          Question about repository
        </label>
        <div className="relative">
          <textarea
            id="repo-question"
            rows={3}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="For example: How is error handling implemented in this codebase?"
            disabled={isStreaming}
            className="w-full rounded-[var(--radius-md)] border border-border bg-bg-primary p-3 text-sm text-text-primary placeholder:text-text-tertiary transition-colors duration-150 focus:border-accent disabled:opacity-60"
          />
        </div>

        <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <span className="text-[11px] text-text-tertiary">
            Press Ctrl+Enter or Cmd+Enter to submit
          </span>

          <div className="flex items-center gap-2">
            {isStreaming ? (
              <button
                type="button"
                onClick={handleCancel}
                className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3 py-1.5 text-xs font-medium text-text-primary transition-colors duration-150 hover:bg-bg-tertiary"
              >
                <Square size={12} aria-hidden="true" />
                Cancel Request
              </button>
            ) : (
              <button
                type="submit"
                disabled={!question.trim()}
                className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-accent px-4 py-2 text-xs font-medium text-accent-text transition-colors duration-150 hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-60"
              >
                <span>Ask Question</span>
                <Send size={12} aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      </form>

      {error && (() => {
        const errorInfo = categorizeError(
          error,
          "Re-phrase your technical question or verify that the repository is fully indexed."
        );
        return (
          <div
            role="alert"
            aria-live="assertive"
            className="mt-6 rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-4 text-xs text-text-primary shadow-xs"
          >
            <div className="flex items-start gap-2.5">
              <div className="rounded-full bg-danger/10 p-1 text-danger">
                <AlertCircle size={16} aria-hidden="true" />
              </div>
              <div className="min-w-0 flex-1">
                <h4 className="font-semibold text-danger">{errorInfo.title}</h4>
                <p className="mt-1 text-text-secondary">
                  <strong className="font-medium text-text-primary">What happened:</strong>{" "}
                  {errorInfo.whatHappened}
                </p>
                <p className="mt-1 text-text-secondary">
                  <strong className="font-medium text-text-primary">What to do next:</strong>{" "}
                  {errorInfo.whatToDoNext}
                </p>

                <div className="mt-3 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleSubmit()}
                    className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] bg-accent px-3 py-1.5 text-xs font-medium text-accent-text transition-colors hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    <span>Retry Question</span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        );
      })()}


      {hasSearched && (
        <div className="mt-8 border-t border-border pt-6">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-text-primary">
              Answer
            </h3>
            {answer && !isStreaming && (
              <button
                type="button"
                onClick={handleCopyAnswer}
                className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2 py-1 text-xs text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary"
              >
                {copiedAnswer ? (
                  <>
                    <Check size={12} className="text-success" aria-hidden="true" />
                    <span>Copied</span>
                  </>
                ) : (
                  <>
                    <Copy size={12} aria-hidden="true" />
                    <span>Copy Answer</span>
                  </>
                )}
              </button>
            )}
          </div>

          <div className="mt-3 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4 text-sm leading-relaxed text-text-primary">
            {isStreaming && !answer && (
              <div className="flex items-center gap-2 text-text-secondary text-xs">
                <Loader2 size={14} className="animate-spin" aria-hidden="true" />
                <span>Searching codebase and generating response...</span>
              </div>
            )}
            {answer && (
              <div className="whitespace-pre-wrap font-sans">
                {answer}
                {isStreaming && (
                  <span className="inline-block h-3 w-1.5 ml-1 bg-accent animate-pulse align-middle" />
                )}
              </div>
            )}
          </div>

          {citations.length > 0 && (
            <div className="mt-6">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-text-tertiary">
                Cited Source Code ({citations.length})
              </h4>
              <div className="mt-3 flex flex-col gap-3">
                {citations.map((c, index) => (
                  <CitationCard
                    key={`${c.file_path}-${c.start_line}-${c.end_line}-${index}`}
                    citation={c}
                    owner={owner}
                    repo={repo}
                    onOpenViewer={handleOpenCitation}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Explore citations showcase when no query has been run yet */}
      {!hasSearched && (
        <div className="mt-8 border-t border-border pt-6">
          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-text-tertiary">
              Explore Code Citations
            </h3>
            <span className="text-[11px] text-text-tertiary">
              Click any citation to inspect in side panel
            </span>
          </div>
          <p className="mt-1 text-xs text-text-secondary">
            Inspect source files with line-level highlighting: test single lines, ranges, first line, and last line.
          </p>
          <div className="mt-3 flex flex-col gap-3">
            {[
              {
                file_path: "src/auth.py",
                start_line: 1,
                end_line: 1,
                label: "src/auth.py#L1",
                snippet: "import jwt",
              },
              {
                file_path: "src/auth.py",
                start_line: 6,
                end_line: 10,
                label: "src/auth.py#L6-L10",
                snippet:
                  "def create_access_token(user_id: str, expires_delta: timedelta | None = None) -> str:\n    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=15))\n    payload = {'sub': user_id, 'exp': expire}\n    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)",
              },
              {
                file_path: "src/auth.py",
                start_line: 17,
                end_line: 17,
                label: "src/auth.py#L17",
                snippet: "        raise ValueError('Invalid token')",
              },
            ].map((c, index) => (
              <CitationCard
                key={`explore-${c.file_path}-${c.start_line}-${c.end_line}-${index}`}
                citation={c}
                owner={owner}
                repo={repo}
                onOpenViewer={handleOpenCitation}
              />
            ))}
          </div>
        </div>
      )}


      {/* Side Panel / Bottom Sheet Citation File Viewer */}
      <CitationPanel
        citation={activeCitation}
        owner={owner}
        repo={repo}
        isOpen={isPanelOpen}
        onClose={handleCloseCitation}
        triggerRef={citationTriggerRef}
      />
    </section>
  );
}

