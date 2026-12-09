"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { FileCode } from "lucide-react";
import type { Citation } from "@/lib/types";

interface MarkdownAnswerProps {
  content: string;
  citations?: Citation[];
  onOpenCitation?: (citation: Citation, triggerEl: HTMLElement) => void;
}

const CITATION_REGEX =
  /([A-Za-z0-9_.\-/]+\.[A-Za-z0-9_]+)#L(\d+)(?:-L?(\d+))?/;

function parseCitationRef(
  raw: string,
  knownCitations: Citation[] = [],
): Citation | null {
  const cleaned = raw.replace(/^#cite:/, "").trim();
  const match = cleaned.match(CITATION_REGEX);
  if (!match) return null;

  const filePath = match[1];
  const startLine = Math.max(1, Number.parseInt(match[2], 10));
  const endLine = match[3]
    ? Math.max(startLine, Number.parseInt(match[3], 10))
    : startLine;

  const existing = knownCitations.find(
    (c) =>
      c.file_path === filePath &&
      c.start_line === startLine &&
      c.end_line === endLine,
  );
  if (existing) return existing;

  const label =
    startLine === endLine
      ? `${filePath}#L${startLine}`
      : `${filePath}#L${startLine}-L${endLine}`;

  return {
    file_path: filePath,
    start_line: startLine,
    end_line: endLine,
    label,
    snippet: "",
  };
}

function linkifyCitations(markdown: string): string {
  const segments = markdown.split(/(```[\s\S]*?```)/g);
  return segments
    .map((segment) => {
      if (segment.startsWith("```")) return segment;
      return segment.replace(
        /\[([A-Za-z0-9_.\-/]+\.[A-Za-z0-9_]+#L\d+(?:-L?\d+)?)\](?!\()/g,
        "[$1](#cite:$1)",
      );
    })
    .join("");
}

export function MarkdownAnswer({
  content,
  citations = [],
  onOpenCitation,
}: MarkdownAnswerProps) {
  const prepared = linkifyCitations(content);

  return (
    <div className="space-y-3 text-sm leading-relaxed text-text-primary">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => (
            <h3 className="mt-4 text-base font-semibold text-text-primary">
              {children}
            </h3>
          ),
          h2: ({ children }) => (
            <h3 className="mt-4 text-base font-semibold text-text-primary">
              {children}
            </h3>
          ),
          h3: ({ children }) => (
            <h4 className="mt-3 text-sm font-semibold text-text-primary">
              {children}
            </h4>
          ),
          p: ({ children }) => <p className="leading-relaxed">{children}</p>,
          ul: ({ children }) => (
            <ul className="list-disc space-y-1.5 pl-5">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="list-decimal space-y-1.5 pl-5">{children}</ol>
          ),
          li: ({ children }) => <li className="leading-relaxed">{children}</li>,
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-border-strong pl-3 text-text-secondary">
              {children}
            </blockquote>
          ),
          table: ({ children }) => (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse border border-border text-xs">
                {children}
              </table>
            </div>
          ),
          th: ({ children }) => (
            <th className="border border-border bg-bg-tertiary px-2.5 py-1.5 text-left font-semibold">
              {children}
            </th>
          ),
          td: ({ children }) => (
            <td className="border border-border px-2.5 py-1.5">{children}</td>
          ),
          pre: ({ children }) => (
            <pre className="overflow-x-auto rounded-[var(--radius-sm)] border border-border bg-bg-code p-3 font-mono text-xs leading-relaxed">
              {children}
            </pre>
          ),
          code: ({ className, children }) => {
            const text = String(children).replace(/\n$/, "");
            const isBlock = Boolean(className?.includes("language-"));
            if (!isBlock && onOpenCitation) {
              const parsed = parseCitationRef(text, citations);
              if (parsed && text.trim().match(CITATION_REGEX)?.[0] === text.trim()) {
                return (
                  <button
                    type="button"
                    onClick={(e) => onOpenCitation(parsed, e.currentTarget)}
                    className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-1.5 py-0.5 font-mono text-[11px] font-medium text-accent-fg transition-colors hover:border-accent-fg hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    <FileCode size={11} aria-hidden="true" />
                    <span>{parsed.label}</span>
                  </button>
                );
              }
            }
            if (isBlock) {
              return <code className={className}>{children}</code>;
            }
            return (
              <code className="rounded-[var(--radius-sm)] border border-border bg-bg-code px-1 py-0.5 font-mono text-[12px]">
                {children}
              </code>
            );
          },
          a: ({ href, children }) => {
            const targetHref = href || "";
            if (onOpenCitation && targetHref.startsWith("#cite:")) {
              const parsed = parseCitationRef(targetHref, citations);
              if (parsed) {
                return (
                  <button
                    type="button"
                    onClick={(e) => onOpenCitation(parsed, e.currentTarget)}
                    className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-1.5 py-0.5 font-mono text-[11px] font-medium text-accent-fg transition-colors hover:border-accent-fg hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    <FileCode size={11} aria-hidden="true" />
                    <span>{children}</span>
                  </button>
                );
              }
            }
            return (
              <a
                href={targetHref}
                target="_blank"
                rel="noopener noreferrer"
                className="text-accent-fg underline underline-offset-2 hover:opacity-90"
              >
                {children}
              </a>
            );
          },
        }}
      >
        {prepared}
      </ReactMarkdown>
    </div>
  );
}
