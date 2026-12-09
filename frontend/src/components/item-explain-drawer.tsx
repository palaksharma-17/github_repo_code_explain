"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  FileCode,
  Folder,
  Loader2,
  Sparkles,
  X,
} from "lucide-react";
import { explainRepoItem } from "@/lib/api";
import type { Citation, ExplainItemResponse } from "@/lib/types";
import { MarkdownAnswer } from "@/components/markdown-answer";

interface ItemExplainDrawerProps {
  repoId: string;
  target: { path: string; type: "file" | "dir" } | null;
  commitSha?: string | null;
  isOpen: boolean;
  onClose: () => void;
  onOpenCitation: (citation: Citation, triggerEl: HTMLElement) => void;
  triggerRef?: React.RefObject<HTMLElement | null>;
}

export function ItemExplainDrawer({
  repoId,
  target,
  commitSha,
  isOpen,
  onClose,
  onOpenCitation,
  triggerRef,
}: ItemExplainDrawerProps) {
  const [data, setData] = useState<ExplainItemResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!isOpen || !target) return;
    let active = true;
    const triggerEl = triggerRef?.current ?? null;

    Promise.resolve().then(() => {
      if (!active) return;
      setLoading(true);
      setError(null);
      setData(null);
    });

    explainRepoItem(repoId, target.path, target.type)
      .then((res) => {
        if (!active) return;
        setData(res);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error
            ? err.message
            : `Failed to explain ${target.type} '${target.path}'.`,
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    requestAnimationFrame(() => closeBtnRef.current?.focus());

    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    }
    window.addEventListener("keydown", handleKey);
    return () => {
      active = false;
      window.removeEventListener("keydown", handleKey);
      triggerEl?.focus();
    };
  }, [isOpen, repoId, target, triggerRef, onClose]);

  if (!isOpen || !target) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-hidden" role="presentation">
      <div
        className="fixed inset-0 bg-black/60 backdrop-blur-xs"
        aria-hidden="true"
        onClick={onClose}
      />

      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="item-explain-title"
        className="fixed inset-x-0 bottom-0 z-50 flex max-h-[85vh] flex-col rounded-t-2xl border-t border-border bg-bg-primary shadow-2xl sm:inset-y-0 sm:right-0 sm:left-auto sm:max-h-full sm:w-[36rem] sm:max-w-[90vw] sm:rounded-none sm:border-t-0 sm:border-l"
      >
        <header className="flex items-center justify-between border-b border-border px-5 py-4">
          <div className="flex min-w-0 items-center gap-2 pr-3">
            {target.type === "dir" ? (
              <Folder size={16} className="shrink-0 text-accent-fg" aria-hidden="true" />
            ) : (
              <FileCode size={16} className="shrink-0 text-accent-fg" aria-hidden="true" />
            )}
            <h2
              id="item-explain-title"
              className="truncate font-mono text-sm font-semibold text-text-primary"
            >
              {target.path}
              {target.type === "dir" ? "/" : ""}
            </h2>
          </div>

          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Close explanation panel"
            className="inline-flex h-8 w-8 items-center justify-center rounded-[var(--radius-sm)] border border-border bg-bg-secondary text-text-secondary hover:bg-bg-tertiary hover:text-text-primary"
          >
            <X size={15} aria-hidden="true" />
          </button>
        </header>

        <div className="flex-1 overflow-y-auto p-5 text-xs space-y-4">
          {loading && (
            <div className="flex items-center gap-2 py-8 text-text-secondary">
              <Loader2 size={16} className="animate-spin text-accent-fg" aria-hidden="true" />
              <span>Analyzing {target.path}...</span>
            </div>
          )}

          {!loading && error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-3.5 text-danger"
            >
              <AlertCircle size={15} className="mt-0.5 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {!loading && data && (
            <>
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-full border border-border bg-bg-secondary px-2.5 py-0.5 font-mono text-[11px] text-text-secondary">
                  <Sparkles size={11} aria-hidden="true" />
                  <span>
                    {data.source === "claude"
                      ? `AI Explanation • ${data.model}`
                      : "Static AST & Import Summary"}
                  </span>
                </span>
              </div>

              <div className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4">
                <MarkdownAnswer
                  content={data.summary}
                  citations={data.citations}
                  onOpenCitation={(cit, el) =>
                    onOpenCitation(
                      cit.commit_sha ? cit : { ...cit, commit_sha: commitSha ?? null },
                      el,
                    )
                  }
                />
              </div>

              {data.key_symbols.length > 0 && (
                <div>
                  <h3 className="font-semibold text-text-primary">Key Symbols</h3>
                  <ul className="mt-2 space-y-1 font-mono text-[11px] text-text-secondary list-none">
                    {data.key_symbols.map((sym) => (
                      <li
                        key={sym}
                        className="rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2.5 py-1"
                      >
                        {sym}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {data.dependencies.length > 0 && (
                <div>
                  <h3 className="font-semibold text-text-primary">
                    Imports & Dependencies
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {data.dependencies.map((dep) => (
                      <span
                        key={dep}
                        className="rounded-full border border-border bg-bg-secondary px-2.5 py-0.5 font-mono text-[11px] text-text-primary"
                      >
                        {dep}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {data.citations.length > 0 && (
                <div>
                  <h3 className="font-semibold text-text-primary">
                    Referenced Files
                  </h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {data.citations.map((c) => (
                      <button
                        key={c.label}
                        type="button"
                        onClick={(e) => onOpenCitation(c, e.currentTarget)}
                        className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-2 py-1 font-mono text-[11px] text-accent-fg hover:border-accent-fg"
                      >
                        <FileCode size={11} aria-hidden="true" />
                        <span>{c.label}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </aside>
    </div>
  );
}
