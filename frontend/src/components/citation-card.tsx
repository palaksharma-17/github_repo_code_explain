"use client";

import { useRef, useState } from "react";
import { Check, Copy, ExternalLink, FileCode, PanelRightOpen } from "lucide-react";
import type { Citation } from "@/lib/types";

interface CitationCardProps {
  citation: Citation;
  owner: string;
  repo: string;
  onOpenViewer?: (citation: Citation, triggerElement: HTMLElement) => void;
}

export function CitationCard({
  citation,
  owner,
  repo,
  onOpenViewer,
}: CitationCardProps) {
  const [copied, setCopied] = useState(false);
  const triggerButtonRef = useRef<HTMLButtonElement>(null);

  const githubUrl = `https://github.com/${encodeURIComponent(owner)}/${encodeURIComponent(
    repo
  )}/blob/HEAD/${citation.file_path}#L${citation.start_line}-L${citation.end_line}`;

  async function handleCopy(e: React.MouseEvent) {
    e.stopPropagation();
    try {
      await navigator.clipboard.writeText(citation.snippet);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard write failed or denied
    }
  }

  function handleTriggerClick(e: React.MouseEvent<HTMLButtonElement>) {
    if (onOpenViewer) {
      onOpenViewer(citation, e.currentTarget);
    }
  }

  const isSingleLine = citation.start_line === citation.end_line;
  const lineRangeText = isSingleLine
    ? `L${citation.start_line}`
    : `L${citation.start_line}-L${citation.end_line}`;

  return (
    <article className="group rounded-[var(--radius-md)] border border-border bg-bg-secondary p-3 text-xs transition-colors duration-150 hover:border-border-strong">
      <div className="flex items-center justify-between gap-2 pb-2 border-b border-border">
        {/* Clickable Citation Target */}
        <button
          ref={triggerButtonRef}
          type="button"
          onClick={handleTriggerClick}
          aria-haspopup="dialog"
          aria-label={`Open file ${citation.file_path} at lines ${citation.start_line} to ${citation.end_line} in side viewer`}
          className="flex items-center gap-1.5 min-w-0 font-mono text-left text-text-primary transition-colors duration-150 hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded-sm px-1 py-0.5"
        >
          <FileCode
            size={14}
            className="shrink-0 text-text-tertiary transition-colors duration-150 group-hover:text-accent"
            aria-hidden="true"
          />
          <span
            className="truncate font-medium underline underline-offset-2 decoration-border-strong group-hover:decoration-accent"
            title={citation.file_path}
          >
            {citation.file_path}
          </span>
          <span className="shrink-0 text-text-tertiary transition-colors duration-150 group-hover:text-accent">
            :{lineRangeText}
          </span>
        </button>

        {/* Action Buttons */}
        <div className="flex items-center gap-1.5 shrink-0">
          {onOpenViewer && (
            <button
              type="button"
              onClick={handleTriggerClick}
              aria-haspopup="dialog"
              aria-label={`Inspect ${citation.file_path} in side panel`}
              className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-accent/40 bg-accent/10 px-2 py-1 text-[11px] font-medium text-accent transition-colors duration-150 hover:bg-accent/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <PanelRightOpen size={12} aria-hidden="true" />
              <span>Inspect</span>
            </button>
          )}

          <button
            type="button"
            onClick={handleCopy}
            title="Copy cited snippet"
            aria-label="Copy cited code snippet"
            className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-1 text-[11px] text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {copied ? (
              <>
                <Check size={12} className="text-success" aria-hidden="true" />
                <span>Copied</span>
              </>
            ) : (
              <>
                <Copy size={12} aria-hidden="true" />
                <span>Copy</span>
              </>
            )}
          </button>

          <a
            href={githubUrl}
            target="_blank"
            rel="noopener noreferrer"
            title="Open on GitHub"
            aria-label={`Open ${citation.file_path} lines ${citation.start_line} to ${citation.end_line} on GitHub`}
            className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-1 text-[11px] text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <ExternalLink size={12} aria-hidden="true" />
            <span className="hidden sm:inline">GitHub</span>
          </a>
        </div>
      </div>

      {/* Code Snippet with Click-to-Inspect Capability */}
      <div
        className="mt-2 cursor-pointer overflow-x-auto"
        onClick={() => {
          if (triggerButtonRef.current && onOpenViewer) {
            onOpenViewer(citation, triggerButtonRef.current);
          }
        }}
        title="Click to inspect this file in the side panel"
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            if (triggerButtonRef.current && onOpenViewer) {
              onOpenViewer(citation, triggerButtonRef.current);
            }
          }
        }}
        aria-label={`Code snippet preview for ${citation.file_path}. Click to view file.`}
      >
        <pre className="p-2 text-[11px] leading-relaxed bg-bg-code rounded-[var(--radius-sm)] text-text-primary border border-border hover:border-accent/40 transition-colors">
          <code>{citation.snippet}</code>
        </pre>
      </div>
    </article>
  );
}
