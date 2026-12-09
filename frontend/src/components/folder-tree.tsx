"use client";

import { useMemo, useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  FileCode,
  Folder,
  FolderOpen,
  Search,
  Sparkles,
} from "lucide-react";
import type { Citation, FileTreeNode, LanguageStat } from "@/lib/types";

interface FolderTreeProps {
  tree: FileTreeNode;
  totalFiles: number;
  languages: LanguageStat[];
  onOpenFile: (citation: Citation, triggerEl: HTMLElement) => void;
  onExplainItem?: (
    path: string,
    targetType: "file" | "dir",
    triggerEl: HTMLElement,
  ) => void;
}

function filterTreeNode(
  node: FileTreeNode,
  query: string,
): FileTreeNode | null {
  if (!query) return node;
  if (node.type === "file") {
    return node.path.toLowerCase().includes(query) ? node : null;
  }
  const matchedChildren = node.children
    .map((child) => filterTreeNode(child, query))
    .filter((child): child is FileTreeNode => child !== null);
  if (matchedChildren.length === 0) return null;
  return { ...node, children: matchedChildren };
}

interface TreeBranchProps {
  node: FileTreeNode;
  depth: number;
  expandedDirs: Set<string>;
  forceExpand: boolean;
  onToggleDir: (path: string) => void;
  onOpenFile: (citation: Citation, triggerEl: HTMLElement) => void;
  onExplainItem?: (
    path: string,
    targetType: "file" | "dir",
    triggerEl: HTMLElement,
  ) => void;
}

function TreeBranch({
  node,
  depth,
  expandedDirs,
  forceExpand,
  onToggleDir,
  onOpenFile,
  onExplainItem,
}: TreeBranchProps) {
  if (node.type === "file") {
    const lineCount = node.lines && node.lines > 0 ? node.lines : 1;
    const endLine = Math.min(30, lineCount);
    return (
      <li className="flex items-center gap-1">
        <button
          type="button"
          onClick={(e) =>
            onOpenFile(
              {
                file_path: node.path,
                start_line: 1,
                end_line: endLine,
                label:
                  endLine === 1
                    ? `${node.path}#L1`
                    : `${node.path}#L1-L${endLine}`,
                snippet: "",
              },
              e.currentTarget,
            )
          }
          style={{ paddingLeft: `${depth * 16 + 8}px` }}
          className="flex flex-1 min-w-0 items-center justify-between gap-2 rounded-[var(--radius-sm)] py-1.5 pr-2 text-left font-mono text-xs text-text-primary transition-colors hover:bg-bg-tertiary hover:text-accent-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          <span className="flex min-w-0 items-center gap-1.5">
            <FileCode
              size={13}
              className="shrink-0 text-text-secondary"
              aria-hidden="true"
            />
            <span className="truncate">{node.name}</span>
          </span>
          <span className="shrink-0 text-[11px] text-text-secondary">
            {node.lines ? `${node.lines}L` : ""}
          </span>
        </button>
        {onExplainItem && (
          <button
            type="button"
            onClick={(e) => onExplainItem(node.path, "file", e.currentTarget)}
            aria-label={`Explain file ${node.path}`}
            title={`Explain ${node.path}`}
            className="shrink-0 inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-1.5 py-0.5 text-[10px] font-medium text-text-secondary hover:border-accent-fg hover:text-accent-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <Sparkles size={10} aria-hidden="true" />
            <span>Explain</span>
          </button>
        )}
      </li>
    );
  }

  const isOpen = forceExpand || expandedDirs.has(node.path);

  return (
    <li>
      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={() => onToggleDir(node.path)}
          aria-expanded={isOpen}
          style={{ paddingLeft: `${depth * 16 + 8}px` }}
          className="flex flex-1 min-w-0 items-center gap-1.5 rounded-[var(--radius-sm)] py-1.5 pr-2 text-left font-mono text-xs font-medium text-text-primary transition-colors hover:bg-bg-tertiary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          {isOpen ? (
            <>
              <ChevronDown size={13} className="shrink-0 text-text-secondary" aria-hidden="true" />
              <FolderOpen size={14} className="shrink-0 text-accent" aria-hidden="true" />
            </>
          ) : (
            <>
              <ChevronRight size={13} className="shrink-0 text-text-secondary" aria-hidden="true" />
              <Folder size={14} className="shrink-0 text-text-secondary" aria-hidden="true" />
            </>
          )}
          <span className="truncate">{node.name}</span>
        </button>
        {onExplainItem && node.path && (
          <button
            type="button"
            onClick={(e) => onExplainItem(node.path, "dir", e.currentTarget)}
            aria-label={`Explain folder ${node.path}`}
            title={`Explain folder ${node.path}`}
            className="shrink-0 inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-secondary px-1.5 py-0.5 text-[10px] font-medium text-text-secondary hover:border-accent-fg hover:text-accent-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <Sparkles size={10} aria-hidden="true" />
            <span>Explain</span>
          </button>
        )}
      </div>

      {isOpen && node.children.length > 0 && (
        <ul className="list-none">
          {node.children.map((child) => (
            <TreeBranch
              key={child.path}
              node={child}
              depth={depth + 1}
              expandedDirs={expandedDirs}
              forceExpand={forceExpand}
              onToggleDir={onToggleDir}
              onOpenFile={onOpenFile}
              onExplainItem={onExplainItem}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

export function FolderTree({
  tree,
  totalFiles,
  languages,
  onOpenFile,
  onExplainItem,
}: FolderTreeProps) {
  const [filterText, setFilterText] = useState("");
  const [expandedDirs, setExpandedDirs] = useState<Set<string>>(() => {
    const initial = new Set<string>();
    for (const child of tree.children) {
      if (child.type === "dir") {
        initial.add(child.path);
      }
    }
    return initial;
  });

  const normalizedFilter = filterText.trim().toLowerCase();
  const filteredRoot = useMemo(
    () => filterTreeNode(tree, normalizedFilter),
    [tree, normalizedFilter],
  );

  function toggleDir(path: string) {
    setExpandedDirs((prev) => {
      const next = new Set(prev);
      if (next.has(path)) {
        next.delete(path);
      } else {
        next.add(path);
      }
      return next;
    });
  }

  return (
    <div className="space-y-3">
      {/* Language breakdown + file count */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {languages.slice(0, 6).map((lang) => (
            <span
              key={lang.language}
              className="rounded-full border border-border bg-bg-primary px-2.5 py-0.5 text-[11px] font-medium text-text-secondary"
            >
              {lang.language} ({lang.files})
            </span>
          ))}
        </div>
        <span className="text-xs text-text-secondary">
          {totalFiles} indexed {totalFiles === 1 ? "file" : "files"}
        </span>
      </div>

      {/* Filter input */}
      <div className="relative">
        <label htmlFor="folder-tree-filter" className="sr-only">
          Filter repository files
        </label>
        <Search
          size={14}
          className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-text-secondary"
          aria-hidden="true"
        />
        <input
          id="folder-tree-filter"
          type="text"
          value={filterText}
          onChange={(e) => setFilterText(e.target.value)}
          placeholder="Filter files by path (e.g. src/auth)..."
          className="w-full rounded-[var(--radius-md)] border border-border bg-bg-primary py-1.5 pr-3 pl-8 text-xs text-text-primary placeholder:text-text-tertiary focus:border-accent"
        />
      </div>

      {/* File tree list */}
      <div className="max-h-80 overflow-y-auto rounded-[var(--radius-md)] border border-border bg-bg-primary p-2">
        {filteredRoot && filteredRoot.children.length > 0 ? (
          <ul className="list-none space-y-0.5" aria-label="Repository file explorer">
            {filteredRoot.children.map((child) => (
              <TreeBranch
                key={child.path}
                node={child}
                depth={0}
                expandedDirs={expandedDirs}
                forceExpand={normalizedFilter.length > 0}
                onToggleDir={toggleDir}
                onOpenFile={onOpenFile}
                onExplainItem={onExplainItem}
              />
            ))}
          </ul>
        ) : (
          <p className="py-6 text-center text-xs text-text-secondary">
            {normalizedFilter
              ? `No indexed files match "${filterText.trim()}".`
              : "No file tree metadata recorded for this repository yet."}
          </p>
        )}
      </div>
    </div>
  );
}
