"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Boxes,
  Check,
  Compass,
  Copy,
  Download,
  FileCode,
  FolderTree as FolderTreeIcon,
  GitBranch,
  Layers,
  Loader2,
  Package,
  RefreshCw,
  Terminal,
} from "lucide-react";
import { getRepoExplanation, getRepoTree } from "@/lib/api";
import { categorizeError } from "@/lib/error-utils";
import { explanationToMarkdown } from "@/lib/export-markdown";
import type {
  Citation,
  RepoExplanationResponse,
  RepoTreeResponse,
  StatusResponse,
} from "@/lib/types";
import { FolderTree } from "@/components/folder-tree";
import { MarkdownAnswer } from "@/components/markdown-answer";
import { MermaidDiagram } from "@/components/mermaid-diagram";

interface RepoExplanationProps {
  owner: string;
  repo: string;
  statusData?: StatusResponse | null;
  onOpenCitation: (citation: Citation, triggerEl: HTMLElement) => void;
  onExplainItem?: (
    path: string,
    targetType: "file" | "dir",
    triggerEl: HTMLElement,
  ) => void;
  onSuggestedQuestions?: (questions: string[]) => void;
}

function parseCitationString(raw: string): Citation | null {
  const cleaned = raw.trim().replace(/^`+|`+$/g, "");
  if (!cleaned) return null;
  const match = cleaned.match(/^(.+?)#L(\d+)(?:-L?(\d+))?$/);
  if (match) {
    const start = Math.max(1, Number.parseInt(match[2], 10));
    const end = match[3]
      ? Math.max(start, Number.parseInt(match[3], 10))
      : start;
    return {
      file_path: match[1],
      start_line: start,
      end_line: end,
      label:
        start === end
          ? `${match[1]}#L${start}`
          : `${match[1]}#L${start}-L${end}`,
      snippet: "",
    };
  }
  if (cleaned.includes(".") || cleaned.includes("/")) {
    return {
      file_path: cleaned,
      start_line: 1,
      end_line: 20,
      label: `${cleaned}#L1-L20`,
      snippet: "",
    };
  }
  return null;
}

export function RepoExplanation({
  owner,
  repo,
  statusData,
  onOpenCitation,
  onExplainItem,
  onSuggestedQuestions,
}: RepoExplanationProps) {
  const repoId = `${owner}/${repo}`;

  const [treeData, setTreeData] = useState<RepoTreeResponse | null>(null);
  const [treeLoading, setTreeLoading] = useState(true);
  const [treeError, setTreeError] = useState<string | null>(null);

  const [explanation, setExplanation] =
    useState<RepoExplanationResponse | null>(null);
  const [explainLoading, setExplainLoading] = useState(true);
  const [explainError, setExplainError] = useState<string | null>(null);
  const [regenerating, setRegenerating] = useState(false);
  const [copiedCommand, setCopiedCommand] = useState<string | null>(null);
  const [copiedMarkdown, setCopiedMarkdown] = useState(false);

  const loadExplanation = useCallback(
    async (force = false) => {
      if (force) {
        setRegenerating(true);
      } else {
        setExplainLoading(true);
      }
      setExplainError(null);

      try {
        const data = await getRepoExplanation(repoId, force);
        setExplanation(data);
        if (onSuggestedQuestions && data.suggested_questions.length > 0) {
          onSuggestedQuestions(data.suggested_questions);
        }
      } catch (err) {
        const msg =
          err instanceof Error
            ? err.message
            : "Failed to generate repository explanation.";
        setExplainError(msg);
      } finally {
        setExplainLoading(false);
        setRegenerating(false);
      }
    },
    [repoId, onSuggestedQuestions],
  );

  useEffect(() => {
    let active = true;

    getRepoTree(repoId)
      .then((data) => {
        if (!active) return;
        setTreeData(data);
        setTreeError(null);
      })
      .catch((err) => {
        if (!active) return;
        setTreeError(
          err instanceof Error ? err.message : "Failed to load folder tree.",
        );
      })
      .finally(() => {
        if (active) setTreeLoading(false);
      });

    getRepoExplanation(repoId, false)
      .then((data) => {
        if (!active) return;
        setExplanation(data);
        setExplainError(null);
        if (onSuggestedQuestions && data.suggested_questions.length > 0) {
          onSuggestedQuestions(data.suggested_questions);
        }
      })
      .catch((err) => {
        if (!active) return;
        setExplainError(
          err instanceof Error
            ? err.message
            : "Failed to generate repository explanation.",
        );
      })
      .finally(() => {
        if (active) setExplainLoading(false);
      });

    return () => {
      active = false;
    };
  }, [repoId, onSuggestedQuestions]);

  async function handleCopyCommand(cmd: string) {
    try {
      await navigator.clipboard.writeText(cmd);
      setCopiedCommand(cmd);
      setTimeout(() => setCopiedCommand(null), 2000);
    } catch {
      // Clipboard unavailable
    }
  }

  async function handleCopyMarkdown() {
    if (!explanation) return;
    const md = explanationToMarkdown(
      owner,
      repo,
      explanation,
      treeData,
      statusData,
    );
    try {
      await navigator.clipboard.writeText(md);
      setCopiedMarkdown(true);
      setTimeout(() => setCopiedMarkdown(false), 2000);
    } catch {
      // Clipboard unavailable
    }
  }

  function handleExportMarkdown() {
    if (!explanation) return;
    const md = explanationToMarkdown(
      owner,
      repo,
      explanation,
      treeData,
      statusData,
    );
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${owner}-${repo}-overview.md`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="mt-8 space-y-6">
      {/* Overview & Quick Jump Bar */}
      <section className="rounded-[var(--radius-md)] border border-border bg-bg-primary p-6">
        <div className="flex flex-col gap-3 border-b border-border pb-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-text-primary">
                Repository Explanation
              </h2>
              <p className="mt-0.5 text-xs text-text-secondary">
                RAG-grounded summary, tech stack, architecture, setup guide, and
                key modules.
              </p>
              <div className="mt-1.5 min-h-[22px]">
                {explanation ? (
                  <span className="inline-block rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2 py-0.5 font-mono text-[11px] text-text-secondary">
                    {explanation.cached ? "Cached" : "Generated"} • {explanation.model}
                  </span>
                ) : (
                  <span className="inline-block rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2 py-0.5 font-mono text-[11px] text-text-secondary">
                    Preparing structured overview...
                  </span>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={handleCopyMarkdown}
                disabled={!explanation || explainLoading}
                className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3 py-1.5 text-xs font-medium text-text-primary transition-colors hover:bg-bg-tertiary disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {copiedMarkdown ? (
                  <>
                    <Check
                      size={13}
                      className="text-success"
                      aria-hidden="true"
                    />
                    <span>Copied Markdown</span>
                  </>
                ) : (
                  <>
                    <Copy size={13} aria-hidden="true" />
                    <span>Copy Markdown</span>
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={handleExportMarkdown}
                disabled={!explanation || explainLoading}
                className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3 py-1.5 text-xs font-medium text-text-primary transition-colors hover:bg-bg-tertiary disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <Download size={13} aria-hidden="true" />
                <span>Export .md</span>
              </button>
              <button
                type="button"
                onClick={() => loadExplanation(true)}
                disabled={explainLoading || regenerating}
                className="inline-flex items-center gap-1.5 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3 py-1.5 text-xs font-medium text-text-primary transition-colors hover:bg-bg-tertiary disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <RefreshCw
                  size={13}
                  className={regenerating ? "animate-spin" : ""}
                  aria-hidden="true"
                />
                <span>{regenerating ? "Regenerating..." : "Regenerate"}</span>
              </button>
            </div>
          </div>
        </div>

        {/* Section Jump Links */}
        <nav
          aria-label="Explanation sections"
          className="mt-4 flex flex-wrap gap-2 text-xs"
        >
          {[
            { href: "#section-summary", label: "Summary" },
            { href: "#section-tech-stack", label: "Tech Stack" },
            { href: "#section-architecture", label: "Architecture" },
            { href: "#section-folder-structure", label: "Folder Structure" },
            { href: "#section-how-to-run", label: "How to Run It" },
            { href: "#section-key-modules", label: "Key Modules" },
            { href: "#section-dependencies", label: "Dependencies" },
            { href: "#section-diagrams", label: "Diagrams" },
            { href: "#section-start-reading", label: "Start Reading" },
          ].map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="rounded-full border border-border bg-bg-secondary px-3 py-1 font-medium text-text-secondary transition-colors hover:border-accent hover:text-accent"
            >
              {item.label}
            </a>
          ))}
        </nav>

        {/* Loading State for Explanation with reserved skeleton heights to minimize CLS */}
        {explainLoading && (
          <div
            className="mt-6 min-h-[480px] space-y-5 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6"
            aria-live="polite"
          >
            <div className="flex items-center gap-2.5 text-sm font-medium text-text-primary">
              <Loader2
                size={18}
                className="animate-spin text-accent"
                aria-hidden="true"
              />
              <span>Analyzing codebase and synthesizing explanation...</span>
            </div>
            <p className="text-xs text-text-secondary">
              Retrieving README, dependencies, entry points, and architectural
              modules from ChromaDB.
            </p>
            <div className="space-y-3 pt-2 animate-pulse" aria-hidden="true">
              <div className="h-4 w-3/4 rounded bg-bg-tertiary" />
              <div className="h-4 w-5/6 rounded bg-bg-tertiary" />
              <div className="grid gap-3 pt-3 sm:grid-cols-2">
                <div className="h-24 rounded-[var(--radius-md)] bg-bg-tertiary" />
                <div className="h-24 rounded-[var(--radius-md)] bg-bg-tertiary" />
              </div>
              <div className="h-32 rounded-[var(--radius-md)] bg-bg-tertiary" />
            </div>
          </div>
        )}

        {/* Error State for Explanation (Folder Tree below still remains accessible) */}
        {!explainLoading && explainError && !explanation && (() => {
          const info = categorizeError(
            explainError,
            "Ensure ANTHROPIC_API_KEY is configured in backend/.env and retry generating the explanation.",
          );
          const isKeyMissing = explainError.toLowerCase().includes("api key");
          return (
            <div
              role="alert"
              className="mt-6 rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-5 text-xs text-text-primary"
            >
              <div className="flex items-start gap-3">
                <AlertCircle
                  size={18}
                  className="mt-0.5 shrink-0 text-danger"
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1">
                  <h3 className="text-sm font-semibold text-text-primary">
                    {isKeyMissing ? "Claude API Key Required for AI Overview" : info.title}
                  </h3>
                  <p className="mt-1 text-text-secondary">
                    <strong className="font-medium text-text-primary">
                      What happened:
                    </strong>{" "}
                    {isKeyMissing ? explainError : info.whatHappened}
                  </p>
                  <p className="mt-1 text-text-secondary">
                    <strong className="font-medium text-text-primary">
                      What to do next:
                    </strong>{" "}
                    {isKeyMissing
                      ? "Set a valid ANTHROPIC_API_KEY in backend/.env, restart the backend, and click 'Retry Explanation'. You can still browse the indexed Folder Structure below."
                      : info.whatToDoNext}
                  </p>
                  <div className="mt-3">
                    <button
                      type="button"
                      onClick={() => loadExplanation(false)}
                      className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] bg-accent px-3 py-1.5 text-xs font-medium text-accent-text transition-colors hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    >
                      <RefreshCw size={12} aria-hidden="true" />
                      <span>Retry Explanation</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          );
        })()}

        {/* Rendered Structured Explanation */}
        {!explainLoading && explanation && (
          <div className="mt-6 space-y-8">
            {/* 1. Summary */}
            <div id="section-summary" className="scroll-mt-6">
              <h3 className="text-sm font-semibold text-text-primary">
                Summary
              </h3>
              <div className="mt-2 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4">
                <MarkdownAnswer
                  content={explanation.summary || "No summary generated."}
                  citations={explanation.citations}
                  onOpenCitation={onOpenCitation}
                />
              </div>
            </div>

            {/* 2. Tech Stack */}
            <div id="section-tech-stack" className="scroll-mt-6">
              <div className="flex items-center gap-2">
                <Layers
                  size={15}
                  className="text-accent"
                  aria-hidden="true"
                />
                <h3 className="text-sm font-semibold text-text-primary">
                  Tech Stack
                </h3>
              </div>
              {explanation.tech_stack.length > 0 ? (
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {explanation.tech_stack.map((tech, idx) => {
                    const cited = parseCitationString(tech.citation);
                    return (
                      <div
                        key={`${tech.name}-${idx}`}
                        className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-3.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-text-primary">
                            {tech.name}
                          </span>
                          <span className="rounded-full border border-border bg-bg-primary px-2 py-0.5 text-[10px] font-medium text-text-secondary">
                            {tech.category}
                          </span>
                        </div>
                        {tech.details && (
                          <p className="mt-1.5 text-text-secondary leading-relaxed">
                            {tech.details}
                          </p>
                        )}
                        {cited && (
                          <button
                            type="button"
                            onClick={(e) =>
                              onOpenCitation(cited, e.currentTarget)
                            }
                            className="mt-2 inline-flex items-center gap-1 font-mono text-[11px] font-medium text-accent-fg hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-sm"
                          >
                            <FileCode size={11} aria-hidden="true" />
                            <span>{cited.label}</span>
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="mt-2 text-xs text-text-secondary">
                  No technologies were explicitly identified in the indexed
                  chunks.
                </p>
              )}
            </div>

            {/* 3. Architecture */}
            <div id="section-architecture" className="scroll-mt-6">
              <div className="flex items-center gap-2">
                <Boxes size={15} className="text-accent" aria-hidden="true" />
                <h3 className="text-sm font-semibold text-text-primary">
                  Architecture
                </h3>
              </div>

              <div className="mt-3 space-y-4 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4 text-xs">
                {explanation.architecture.overview && (
                  <MarkdownAnswer
                    content={explanation.architecture.overview}
                    citations={explanation.citations}
                    onOpenCitation={onOpenCitation}
                  />
                )}

                {explanation.architecture.data_flow && (
                  <div className="rounded-[var(--radius-sm)] border border-border bg-bg-primary p-3">
                    <h4 className="font-semibold text-text-primary">
                      Data Flow
                    </h4>
                    <div className="mt-1 text-text-secondary">
                      <MarkdownAnswer
                        content={explanation.architecture.data_flow}
                        citations={explanation.citations}
                        onOpenCitation={onOpenCitation}
                      />
                    </div>
                  </div>
                )}

                {explanation.architecture.components.length > 0 && (
                  <div>
                    <h4 className="font-semibold text-text-primary">
                      Components
                    </h4>
                    <div className="mt-2 grid gap-2.5 sm:grid-cols-2">
                      {explanation.architecture.components.map((comp, idx) => (
                        <div
                          key={`${comp.name}-${idx}`}
                          className="rounded-[var(--radius-sm)] border border-border bg-bg-primary p-3"
                        >
                          <div className="font-semibold text-text-primary">
                            {comp.name}
                          </div>
                          {comp.responsibility && (
                            <p className="mt-1 text-text-secondary leading-relaxed">
                              {comp.responsibility}
                            </p>
                          )}
                          {comp.files.length > 0 && (
                            <div className="mt-2 flex flex-wrap gap-1.5">
                              {comp.files.map((file) => {
                                const cited = parseCitationString(file);
                                if (!cited) return null;
                                return (
                                  <button
                                    key={file}
                                    type="button"
                                    onClick={(e) =>
                                      onOpenCitation(cited, e.currentTarget)
                                    }
                                    className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-1.5 py-0.5 font-mono text-[10px] text-accent-fg hover:border-accent-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                                  >
                                    <FileCode size={10} aria-hidden="true" />
                                    <span>{file}</span>
                                  </button>
                                );
                              })}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* 5. How to Run It */}
            <div id="section-how-to-run" className="scroll-mt-6">
              <div className="flex items-center gap-2">
                <Terminal
                  size={15}
                  className="text-accent"
                  aria-hidden="true"
                />
                <h3 className="text-sm font-semibold text-text-primary">
                  How to Run It
                </h3>
              </div>

              <div className="mt-3 space-y-4 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4 text-xs">
                {(explanation.how_to_run.prerequisites.length > 0 ||
                  explanation.how_to_run.env_vars.length > 0) && (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {explanation.how_to_run.prerequisites.length > 0 && (
                      <div>
                        <h4 className="font-semibold text-text-primary">
                          Prerequisites
                        </h4>
                        <ul className="mt-1.5 flex flex-wrap gap-1.5 list-none">
                          {explanation.how_to_run.prerequisites.map((pre) => (
                            <li
                              key={pre}
                              className="rounded-full border border-border bg-bg-primary px-2.5 py-0.5 text-[11px] text-text-secondary"
                            >
                              {pre}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {explanation.how_to_run.env_vars.length > 0 && (
                      <div>
                        <h4 className="font-semibold text-text-primary">
                          Environment Variables
                        </h4>
                        <ul className="mt-1.5 flex flex-wrap gap-1.5 list-none">
                          {explanation.how_to_run.env_vars.map((envVar) => (
                            <li
                              key={envVar}
                              className="rounded-full border border-border bg-bg-primary px-2.5 py-0.5 font-mono text-[11px] text-text-primary"
                            >
                              {envVar}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}

                {explanation.how_to_run.steps.length > 0 ? (
                  <ol className="space-y-3 list-none">
                    {explanation.how_to_run.steps.map((step, idx) => {
                      const stepCitation = step.citation
                        ? parseCitationString(step.citation)
                        : null;
                      return (
                        <li
                          key={`${step.title}-${idx}`}
                          className="rounded-[var(--radius-sm)] border border-border bg-bg-primary p-3"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-text-primary">
                              {idx + 1}. {step.title}
                            </span>
                            {step.command && (
                              <button
                                type="button"
                                onClick={() => handleCopyCommand(step.command)}
                                className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2 py-1 text-[11px] text-text-secondary hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                              >
                                {copiedCommand === step.command ? (
                                  <>
                                    <Check
                                      size={11}
                                      className="text-success"
                                      aria-hidden="true"
                                    />
                                    <span>Copied</span>
                                  </>
                                ) : (
                                  <>
                                    <Copy size={11} aria-hidden="true" />
                                    <span>Copy</span>
                                  </>
                                )}
                              </button>
                            )}
                          </div>
                          {step.command && (
                            <pre className="mt-2 overflow-x-auto rounded-[var(--radius-sm)] border border-border bg-bg-code p-2.5 font-mono text-[11px] text-text-primary">
                              <code>{step.command}</code>
                            </pre>
                          )}
                          {step.notes && (
                            <p className="mt-1.5 text-text-secondary">
                              {step.notes}
                            </p>
                          )}
                          {stepCitation && (
                            <button
                              type="button"
                              onClick={(e) =>
                                onOpenCitation(stepCitation, e.currentTarget)
                              }
                              className="mt-2 inline-flex items-center gap-1 font-mono text-[11px] font-medium text-accent-fg hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-sm"
                            >
                              <FileCode size={11} aria-hidden="true" />
                              <span>{stepCitation.label}</span>
                            </button>
                          )}
                        </li>
                      );
                    })}
                  </ol>
                ) : (
                  <p className="text-text-secondary">
                    No explicit run commands were found in the indexed repository
                    files.
                  </p>
                )}
              </div>
            </div>

            {/* 6. Key Modules */}
            <div id="section-key-modules" className="scroll-mt-6">
              <div className="flex items-center gap-2">
                <FileCode
                  size={15}
                  className="text-accent"
                  aria-hidden="true"
                />
                <h3 className="text-sm font-semibold text-text-primary">
                  Key Modules
                </h3>
              </div>

              {explanation.key_modules.length > 0 ? (
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {explanation.key_modules.map((mod, idx) => {
                    const label =
                      mod.start_line === mod.end_line
                        ? `${mod.file_path}#L${mod.start_line}`
                        : `${mod.file_path}#L${mod.start_line}-L${mod.end_line}`;
                    return (
                      <div
                        key={`${mod.file_path}-${idx}`}
                        className="flex flex-col justify-between rounded-[var(--radius-md)] border border-border bg-bg-secondary p-3.5 text-xs"
                      >
                        <div>
                          <div className="font-semibold text-text-primary">
                            {mod.title}
                          </div>
                          <div className="mt-0.5 font-mono text-[11px] text-text-secondary truncate">
                            {label}
                          </div>
                          {mod.description && (
                            <p className="mt-2 text-text-secondary leading-relaxed">
                              {mod.description}
                            </p>
                          )}
                        </div>
                        <div className="mt-3">
                          <button
                            type="button"
                            onClick={(e) =>
                              onOpenCitation(
                                {
                                  file_path: mod.file_path,
                                  start_line: mod.start_line,
                                  end_line: mod.end_line,
                                  label,
                                  snippet: "",
                                },
                                e.currentTarget,
                              )
                            }
                            className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border-strong bg-bg-primary px-2.5 py-1 text-[11px] font-medium text-text-primary transition-colors hover:border-accent hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                          >
                            <FileCode size={12} aria-hidden="true" />
                            <span>Inspect Source</span>
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="mt-2 text-xs text-text-secondary">
                  Select any file in the Folder Structure below to inspect
                  source modules directly.
                </p>
              )}
            </div>

            {/* 7. Notable Dependencies */}
            <div id="section-dependencies" className="scroll-mt-6">
              <div className="flex items-center gap-2">
                <Package
                  size={15}
                  className="text-accent"
                  aria-hidden="true"
                />
                <h3 className="text-sm font-semibold text-text-primary">
                  Notable Dependencies
                </h3>
              </div>

              {explanation.notable_dependencies &&
              explanation.notable_dependencies.length > 0 ? (
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {explanation.notable_dependencies.map((dep, idx) => {
                    const cited = dep.citation
                      ? parseCitationString(dep.citation)
                      : null;
                    return (
                      <div
                        key={`${dep.name}-${idx}`}
                        className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-3.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-semibold text-text-primary">
                            {dep.name}
                          </span>
                          {dep.version && (
                            <span className="rounded-full border border-border bg-bg-primary px-2 py-0.5 font-mono text-[10px] font-medium text-text-secondary">
                              {dep.version}
                            </span>
                          )}
                        </div>
                        {dep.purpose && (
                          <p className="mt-1.5 text-text-secondary leading-relaxed">
                            {dep.purpose}
                          </p>
                        )}
                        {cited && (
                          <button
                            type="button"
                            onClick={(e) =>
                              onOpenCitation(cited, e.currentTarget)
                            }
                            className="mt-2 inline-flex items-center gap-1 font-mono text-[11px] font-medium text-accent-fg hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-sm"
                          >
                            <FileCode size={11} aria-hidden="true" />
                            <span>{cited.label}</span>
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="mt-2 text-xs text-text-secondary">
                  No package manifests or notable dependencies were detected in
                  the indexed repository files.
                </p>
              )}
            </div>

            {/* 8. Architecture & Dependency Diagrams (Mermaid) */}
            {(explanation.diagrams?.architecture_mermaid ||
              explanation.diagrams?.dependency_mermaid) && (
              <div id="section-diagrams" className="scroll-mt-6">
                <div className="flex items-center gap-2">
                  <GitBranch
                    size={15}
                    className="text-accent-fg"
                    aria-hidden="true"
                  />
                  <h3 className="text-sm font-semibold text-text-primary">
                    Architecture &amp; Dependency Diagrams
                  </h3>
                </div>
                <div className="mt-3 space-y-4">
                  {explanation.diagrams.architecture_mermaid && (
                    <MermaidDiagram
                      title="Module Architecture Diagram"
                      code={explanation.diagrams.architecture_mermaid}
                    />
                  )}
                  {explanation.diagrams.dependency_mermaid && (
                    <MermaidDiagram
                      title="Package &amp; Module Dependency Diagram"
                      code={explanation.diagrams.dependency_mermaid}
                    />
                  )}
                </div>
              </div>
            )}

            {/* 9. Where to Start Reading Onboarding Guide */}
            {explanation.start_reading &&
              explanation.start_reading.length > 0 && (
                <div id="section-start-reading" className="scroll-mt-6">
                  <div className="flex items-center gap-2">
                    <Compass
                      size={15}
                      className="text-accent-fg"
                      aria-hidden="true"
                    />
                    <h3 className="text-sm font-semibold text-text-primary">
                      Where to Start Reading
                    </h3>
                  </div>
                  <ol className="mt-3 space-y-2.5 list-none">
                    {explanation.start_reading.map((item) => {
                      const label = `${item.file_path}#L${item.start_line}-L${item.end_line}`;
                      return (
                        <li
                          key={`${item.step}-${item.file_path}`}
                          className="flex flex-col gap-2 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-3.5 text-xs sm:flex-row sm:items-center sm:justify-between"
                        >
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-accent text-[11px] font-semibold text-accent-text">
                                {item.step}
                              </span>
                              <span className="rounded-full border border-border bg-bg-primary px-2 py-0.5 text-[10px] font-medium text-text-secondary">
                                {item.category}
                              </span>
                              <span className="font-mono font-semibold text-text-primary truncate">
                                {item.file_path}
                              </span>
                            </div>
                            <p className="mt-1.5 text-text-secondary leading-relaxed">
                              {item.reason}
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={(e) =>
                              onOpenCitation(
                                {
                                  file_path: item.file_path,
                                  start_line: item.start_line,
                                  end_line: item.end_line,
                                  label,
                                  snippet: "",
                                  commit_sha: statusData?.commit_sha ?? null,
                                },
                                e.currentTarget,
                              )
                            }
                            className="shrink-0 inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border-strong bg-bg-primary px-2.5 py-1 font-mono text-[11px] font-medium text-accent-fg hover:border-accent-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                          >
                            <FileCode size={11} aria-hidden="true" />
                            <span>Open {label}</span>
                          </button>
                        </li>
                      );
                    })}
                  </ol>
                </div>
              )}
          </div>
        )}
      </section>

      {/* 4. Folder Structure (always available from /tree) */}
      <section
        id="section-folder-structure"
        className="scroll-mt-6 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-6"
      >
        <div className="flex items-center gap-2">
          <FolderTreeIcon
            size={16}
            className="text-accent"
            aria-hidden="true"
          />
          <h2 className="text-base font-semibold text-text-primary">
            Folder Structure
          </h2>
        </div>

        {explanation?.folder_structure_summary && (
          <p className="mt-2 text-xs leading-relaxed text-text-secondary">
            {explanation.folder_structure_summary}
          </p>
        )}

        <div className="mt-4 min-h-[220px]">
          {treeLoading && (
            <div className="space-y-2.5 py-2" aria-live="polite">
              <div className="flex items-center gap-2 text-xs text-text-secondary">
                <Loader2
                  size={14}
                  className="animate-spin text-accent"
                  aria-hidden="true"
                />
                <span>Loading repository folder structure...</span>
              </div>
              <div className="space-y-2 pt-2 animate-pulse" aria-hidden="true">
                <div className="h-7 w-full rounded bg-bg-tertiary" />
                <div className="h-5 w-2/3 rounded bg-bg-tertiary" />
                <div className="h-5 w-1/2 rounded bg-bg-tertiary" />
                <div className="h-5 w-3/5 rounded bg-bg-tertiary" />
              </div>
            </div>
          )}

          {!treeLoading && treeError && (
            <p className="text-xs text-danger">{treeError}</p>
          )}

          {!treeLoading && treeData && (
            <FolderTree
              tree={treeData.tree}
              totalFiles={treeData.total_files}
              languages={treeData.languages}
              onOpenFile={onOpenCitation}
              onExplainItem={onExplainItem}
            />
          )}
        </div>
      </section>
    </div>
  );
}
