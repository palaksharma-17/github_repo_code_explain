"use client";

import { useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  Copy,
  Download,
  Loader2,
  MessageSquare,
  RotateCcw,
  Send,
  Square,
  Trash2,
} from "lucide-react";
import { streamAsk } from "@/lib/sse";
import { categorizeError } from "@/lib/error-utils";
import { chatToMarkdown } from "@/lib/export-markdown";
import type { ChatMessage, Citation } from "@/lib/types";
import { CitationCard } from "@/components/citation-card";
import { MarkdownAnswer } from "@/components/markdown-answer";

interface QASectionProps {
  owner: string;
  repo: string;
  commitSha?: string | null;
  branch?: string | null;
  suggestedQuestions?: string[];
  onOpenCitation: (citation: Citation, triggerEl: HTMLElement) => void;
}

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  isStreaming: boolean;
  error: string | null;
}

const DEFAULT_SUGGESTIONS: string[] = [
  "What is the entry point and how does a request flow through the codebase?",
  "How is error handling and validation implemented?",
  "How are configuration, secrets, and dependencies managed?",
];

export function QASection({
  owner,
  repo,
  commitSha,
  branch,
  suggestedQuestions,
  onOpenCitation,
}: QASectionProps) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatTurn[]>([]);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [copiedThread, setCopiedThread] = useState(false);

  const abortControllerRef = useRef<AbortController | null>(null);
  const turnCounterRef = useRef(0);
  const repoId = `${owner}/${repo}`;

  const activeTurn = messages.find((m) => m.isStreaming);
  const isStreaming = Boolean(activeTurn);

  const starterQuestions =
    suggestedQuestions && suggestedQuestions.length > 0
      ? suggestedQuestions
      : DEFAULT_SUGGESTIONS;

  function buildHistoryPayload(turns: ChatTurn[]): ChatMessage[] {
    const completed: ChatMessage[] = [];
    for (const turn of turns) {
      if (turn.isStreaming || turn.error) continue;
      const trimmed = turn.content.trim();
      if (!trimmed) continue;
      completed.push({ role: turn.role, content: trimmed });
    }
    return completed.slice(-12);
  }

  function handleCancel() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
      setMessages((prev) =>
        prev.map((m) =>
          m.isStreaming
            ? {
                ...m,
                isStreaming: false,
                content: m.content || "Request cancelled.",
              }
            : m,
        ),
      );
    }
  }

  function submitQuestionText(rawQuestion: string) {
    const trimmed = rawQuestion.trim();
    if (!trimmed || isStreaming) return;

    const history = buildHistoryPayload(messages);
    turnCounterRef.current += 1;
    const turnSeq = turnCounterRef.current;
    const userTurnId = `user-${turnSeq}`;
    const assistantTurnId = `assistant-${turnSeq}`;

    setQuestion("");
    setMessages((prev) => [
      ...prev,
      {
        id: userTurnId,
        role: "user",
        content: trimmed,
        citations: [],
        isStreaming: false,
        error: null,
      },
      {
        id: assistantTurnId,
        role: "assistant",
        content: "",
        citations: [],
        isStreaming: true,
        error: null,
      },
    ]);

    const controller = streamAsk(
      repoId,
      trimmed,
      {
        onCitations: (receivedCitations) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantTurnId
                ? { ...m, citations: receivedCitations }
                : m,
            ),
          );
        },
        onToken: (tokenText) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantTurnId
                ? { ...m, content: m.content + tokenText }
                : m,
            ),
          );
        },
        onDone: () => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantTurnId ? { ...m, isStreaming: false } : m,
            ),
          );
          abortControllerRef.current = null;
        },
        onError: (err) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantTurnId
                ? {
                    ...m,
                    isStreaming: false,
                    error:
                      err.message ||
                      "An error occurred while querying the repository.",
                  }
                : m,
            ),
          );
          abortControllerRef.current = null;
        },
      },
      undefined,
      history,
    );

    abortControllerRef.current = controller;
  }

  function handleSubmit(e?: React.FormEvent) {
    if (e) e.preventDefault();
    submitQuestionText(question);
  }

  function handleRetryTurn(turnIndex: number) {
    if (isStreaming) return;
    // Find the user question immediately preceding this failed assistant turn
    const precedingUser = messages
      .slice(0, turnIndex)
      .reverse()
      .find((m) => m.role === "user");
    if (!precedingUser) return;

    // Remove the failed turn and re-submit
    setMessages((prev) => prev.slice(0, Math.max(0, turnIndex - 1)));
    setTimeout(() => {
      submitQuestionText(precedingUser.content);
    }, 0);
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      handleSubmit();
    }
  }

  async function handleCopyAnswer(turnId: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(turnId);
      setTimeout(() => setCopiedId(null), 2000);
    } catch {
      // Clipboard denied
    }
  }

  function handleClearChat() {
    if (isStreaming) {
      handleCancel();
    }
    setMessages([]);
  }

  const exportableTurns = messages.filter(
    (m) => !m.isStreaming && !m.error && m.content.trim().length > 0,
  );

  async function handleCopyThreadMarkdown() {
    if (exportableTurns.length === 0) return;
    const md = chatToMarkdown(owner, repo, exportableTurns, commitSha, branch);
    try {
      await navigator.clipboard.writeText(md);
      setCopiedThread(true);
      setTimeout(() => setCopiedThread(false), 2000);
    } catch {
      // Clipboard unavailable
    }
  }

  function handleExportThreadMarkdown() {
    if (exportableTurns.length === 0) return;
    const md = chatToMarkdown(owner, repo, exportableTurns, commitSha, branch);
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${owner}-${repo}-chat.md`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  return (
    <section
      id="section-chat"
      className="mt-8 rounded-[var(--radius-md)] border border-border bg-bg-primary p-6"
    >
      <div className="flex flex-col gap-2 border-b border-border pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <MessageSquare
              size={17}
              className="text-accent"
              aria-hidden="true"
            />
            <h2 className="text-lg font-semibold text-text-primary">
              Ask Follow-up Questions
            </h2>
          </div>
          <p className="mt-0.5 text-xs text-text-secondary">
            Multi-turn chat grounded in retrieved repository code chunks with
            clickable line-level citations.
          </p>
        </div>

        {messages.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 self-start">
            {exportableTurns.length > 0 && (
              <>
                <button
                  type="button"
                  onClick={handleCopyThreadMarkdown}
                  className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {copiedThread ? (
                    <>
                      <Check size={12} className="text-success" aria-hidden="true" />
                      <span>Copied Markdown</span>
                    </>
                  ) : (
                    <>
                      <Copy size={12} aria-hidden="true" />
                      <span>Copy Markdown</span>
                    </>
                  )}
                </button>
                <button
                  type="button"
                  onClick={handleExportThreadMarkdown}
                  className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <Download size={12} aria-hidden="true" />
                  <span>Export .md</span>
                </button>
              </>
            )}
            <button
              type="button"
              onClick={handleClearChat}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <Trash2 size={12} aria-hidden="true" />
              <span>Clear Chat</span>
            </button>
          </div>
        )}
      </div>

      {/* Starter questions when chat is empty */}
      {messages.length === 0 && (
        <div className="mt-4">
          <p className="text-xs font-medium text-text-secondary">
            Suggested questions:
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {starterQuestions.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => submitQuestionText(q)}
                className="rounded-full border border-border bg-bg-secondary px-3 py-1.5 text-left text-xs text-text-primary transition-colors hover:border-accent hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Conversation History Thread */}
      {messages.length > 0 && (
        <div className="mt-5 space-y-5" aria-live="polite">
          {messages.map((turn, idx) => {
            if (turn.role === "user") {
              return (
                <div key={turn.id} className="flex justify-end">
                  <div className="max-w-[85%] rounded-[var(--radius-md)] border border-accent/30 bg-bg-secondary px-4 py-2.5 text-sm text-text-primary">
                    <span className="sr-only">You asked: </span>
                    {turn.content}
                  </div>
                </div>
              );
            }

            const errorInfo = turn.error
              ? categorizeError(
                  turn.error,
                  "Check ANTHROPIC_API_KEY in backend/.env or re-phrase your question.",
                )
              : null;

            return (
              <article
                key={turn.id}
                className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4"
              >
                <div className="flex items-center justify-between gap-2 pb-2 border-b border-border">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">
                    Answer
                  </h3>
                  {turn.content && !turn.isStreaming && (
                    <button
                      type="button"
                      onClick={() => handleCopyAnswer(turn.id, turn.content)}
                      className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-1 text-xs text-text-secondary transition-colors hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      {copiedId === turn.id ? (
                        <>
                          <Check
                            size={12}
                            className="text-success"
                            aria-hidden="true"
                          />
                          <span>Copied</span>
                        </>
                      ) : (
                        <>
                          <Copy size={12} aria-hidden="true" />
                          <span>Copy</span>
                        </>
                      )}
                    </button>
                  )}
                </div>

                <div className="mt-3">
                  {turn.isStreaming && !turn.content && (
                    <div className="flex items-center gap-2 text-xs text-text-secondary">
                      <Loader2
                        size={14}
                        className="animate-spin text-accent"
                        aria-hidden="true"
                      />
                      <span>
                        Retrieving relevant code chunks and generating answer...
                      </span>
                    </div>
                  )}

                  {turn.content && (
                    <div>
                      <MarkdownAnswer
                        content={turn.content}
                        citations={turn.citations}
                        onOpenCitation={(cit, el) =>
                          onOpenCitation(
                            cit.commit_sha
                              ? cit
                              : { ...cit, commit_sha: commitSha ?? null },
                            el,
                          )
                        }
                      />
                      {turn.isStreaming && (
                        <span className="mt-1 inline-block h-3 w-1.5 bg-accent animate-pulse align-middle" />
                      )}
                    </div>
                  )}

                  {errorInfo && (
                    <div
                      role="alert"
                      className="mt-3 rounded-[var(--radius-md)] border border-danger/30 bg-bg-primary p-3.5 text-xs text-text-primary"
                    >
                      <div className="flex items-start gap-2">
                        <AlertCircle
                          size={15}
                          className="mt-0.5 shrink-0 text-danger"
                          aria-hidden="true"
                        />
                        <div className="min-w-0 flex-1">
                          <h4 className="font-semibold text-danger">
                            {errorInfo.title}
                          </h4>
                          <p className="mt-1 text-text-secondary">
                            <strong className="font-medium text-text-primary">
                              What happened:
                            </strong>{" "}
                            {turn.error}
                          </p>
                          <p className="mt-1 text-text-secondary">
                            <strong className="font-medium text-text-primary">
                              What to do next:
                            </strong>{" "}
                            {errorInfo.whatToDoNext}
                          </p>
                          <button
                            type="button"
                            onClick={() => handleRetryTurn(idx)}
                            className="mt-2.5 inline-flex items-center gap-1 rounded-[var(--radius-sm)] bg-accent px-2.5 py-1 text-xs font-medium text-accent-text hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                          >
                            <RotateCcw size={11} aria-hidden="true" />
                            <span>Retry</span>
                          </button>
                        </div>
                      </div>
                    </div>
                  )}
                </div>

                {turn.citations.length > 0 && (
                  <div className="mt-5 border-t border-border pt-4">
                    <h4 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">
                      Cited Source Code ({turn.citations.length})
                    </h4>
                    <div className="mt-2.5 flex flex-col gap-2.5">
                      {turn.citations.map((c, cIdx) => (
                        <CitationCard
                          key={`${turn.id}-${c.file_path}-${c.start_line}-${c.end_line}-${cIdx}`}
                          citation={c}
                          owner={owner}
                          repo={repo}
                          commitSha={commitSha}
                          branch={branch}
                          onOpenViewer={onOpenCitation}
                        />
                      ))}
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}

      {/* Composer Form */}
      <form onSubmit={handleSubmit} className="mt-5">
        <label htmlFor="repo-question" className="sr-only">
          Ask a question or follow-up about {repoId}
        </label>
        <textarea
          id="repo-question"
          rows={3}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={
            messages.length > 0
              ? "Ask a follow-up question..."
              : "For example: How does authentication work, or where are API routes defined?"
          }
          disabled={isStreaming}
          className="w-full rounded-[var(--radius-md)] border border-border bg-bg-primary p-3 text-sm text-text-primary placeholder:text-text-tertiary transition-colors duration-150 focus:border-accent disabled:opacity-60"
        />

        <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <span className="text-[11px] text-text-secondary">
            Press Ctrl+Enter or Cmd+Enter to send
          </span>

          <div className="flex items-center gap-2">
            {isStreaming ? (
              <button
                type="button"
                onClick={handleCancel}
                className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3 py-2 text-xs font-medium text-text-primary transition-colors duration-150 hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <Square size={12} aria-hidden="true" />
                <span>Cancel Request</span>
              </button>
            ) : (
              <button
                type="submit"
                disabled={!question.trim()}
                className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] bg-accent px-4 py-2 text-xs font-medium text-accent-text transition-colors duration-150 hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-bg-tertiary disabled:text-text-tertiary disabled:border disabled:border-border focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <span>
                  {messages.length > 0 ? "Ask Follow-Up" : "Ask Question"}
                </span>
                <Send size={12} aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      </form>
    </section>
  );
}
