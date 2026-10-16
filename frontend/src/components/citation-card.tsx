"use client";

import { useState } from "react";
import { Check, Copy, ExternalLink, FileCode } from "lucide-react";
import type { Citation } from "@/lib/types";

interface CitationCardProps {
  citation: Citation;
  owner: string;
  repo: string;
}

export function CitationCard({ citation, owner, repo }: CitationCardProps) {
  const [copied, setCopied] = useState(false);

  const githubUrl = `https://github.com/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}/blob/HEAD/${citation.file_path}#L${citation.start_line}-L${citation.end_line}`;

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(citation.snippet);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard write failed or denied
    }
  }

  return (
    <article className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-3 text-xs">
      <div className="flex items-center justify-between gap-2 pb-2 border-b border-border">
        <div className="flex items-center gap-1.5 min-w-0 font-mono text-text-primary">
          <FileCode size={14} className="shrink-0 text-text-tertiary" aria-hidden="true" />
          <span className="truncate" title={citation.file_path}>
            {citation.file_path}
          </span>
          <span className="shrink-0 text-text-tertiary">
            :L{citation.start_line}-L{citation.end_line}
          </span>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={handleCopy}
            title="Copy cited snippet"
            aria-label="Copy cited code snippet"
            className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-1 text-[11px] text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary"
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
            className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-1 text-[11px] text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary"
          >
            <ExternalLink size={12} aria-hidden="true" />
            <span>GitHub</span>
          </a>
        </div>
      </div>
      <div className="mt-2 overflow-x-auto">
        <pre className="p-2 text-[11px] leading-relaxed bg-bg-code rounded-[var(--radius-sm)] text-text-primary border border-border">
          <code>{citation.snippet}</code>
        </pre>
      </div>
    </article>
  );
}
