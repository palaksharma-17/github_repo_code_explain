"use client";

import { useMemo, useState } from "react";
import { Check, Code2, Copy } from "lucide-react";

interface MermaidDiagramProps {
  title: string;
  code: string;
}

interface ParsedNode {
  id: string;
  label: string;
  level: number;
}

interface ParsedEdge {
  from: string;
  to: string;
}

function parseFlowchart(code: string): {
  direction: "TD" | "LR";
  nodes: ParsedNode[];
  edges: ParsedEdge[];
} {
  const lines = code
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  const first = lines[0]?.toUpperCase() || "";
  const direction: "TD" | "LR" = first.includes("LR") ? "LR" : "TD";

  const labels = new Map<string, string>();
  const edges: ParsedEdge[] = [];
  const inDegree = new Map<string, number>();

  const defRe = /^([A-Za-z0-9_]+)\["([^"]+)"\]$/;
  const edgeRe = /^([A-Za-z0-9_]+)\s*--+>\s*([A-Za-z0-9_]+)$/;

  for (const line of lines.slice(1)) {
    const defMatch = line.match(defRe);
    if (defMatch) {
      labels.set(defMatch[1], defMatch[2]);
      if (!inDegree.has(defMatch[1])) inDegree.set(defMatch[1], 0);
      continue;
    }
    const edgeMatch = line.match(edgeRe);
    if (edgeMatch) {
      const from = edgeMatch[1];
      const to = edgeMatch[2];
      if (!labels.has(from)) labels.set(from, from);
      if (!labels.has(to)) labels.set(to, to);
      if (!inDegree.has(from)) inDegree.set(from, 0);
      inDegree.set(to, (inDegree.get(to) ?? 0) + 1);
      edges.push({ from, to });
    }
  }

  // BFS topological levels (bounded so cyclic imports never infinite-loop)
  const levelMap = new Map<string, number>();
  const queue: string[] = [];
  for (const [id, deg] of inDegree.entries()) {
    if (deg === 0) {
      levelMap.set(id, 0);
      queue.push(id);
    }
  }
  while (queue.length > 0) {
    const curr = queue.shift()!;
    const currLevel = levelMap.get(curr) ?? 0;
    for (const e of edges) {
      if (e.from !== curr) continue;
      const nextLevel = Math.min(currLevel + 1, 5);
      const prev = levelMap.get(e.to);
      if (prev === undefined || (prev < nextLevel && nextLevel <= 5)) {
        levelMap.set(e.to, nextLevel);
        if (prev === undefined) queue.push(e.to);
      }
    }
  }

  const nodes: ParsedNode[] = [];
  for (const [id, label] of labels.entries()) {
    nodes.push({ id, label, level: levelMap.get(id) ?? 0 });
  }
  return { direction, nodes, edges };
}

/**
 * Lightweight zero-dependency Mermaid flowchart renderer producing crisp SVG
 * node/edge graphs alongside toggleable copyable Mermaid syntax.
 */
export function MermaidDiagram({ title, code }: MermaidDiagramProps) {
  const [showSource, setShowSource] = useState(false);
  const [copied, setCopied] = useState(false);

  const parsed = useMemo(() => parseFlowchart(code), [code]);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard unavailable
    }
  }

  // Compute compact deterministic box coordinates inside an SVG canvas
  const byLevel = new Map<number, ParsedNode[]>();
  for (const node of parsed.nodes) {
    const list = byLevel.get(node.level) ?? [];
    list.push(node);
    byLevel.set(node.level, list);
  }

  const levels = [...byLevel.keys()].sort((a, b) => a - b);
  const maxPerLevel = Math.max(1, ...[...byLevel.values()].map((l) => l.length));
  const nodeWidth = 176;
  const nodeHeight = 38;
  const hGap = 28;
  const vGap = 42;
  const pad = 20;

  const isHorizontal = parsed.direction === "LR";
  const coords = new Map<string, { x: number; y: number }>();

  let svgWidth = 420;
  let svgHeight = 200;

  if (isHorizontal) {
    const cols = Math.max(1, levels.length);
    svgWidth = pad * 2 + cols * nodeWidth + Math.max(0, cols - 1) * hGap;
    svgHeight =
      pad * 2 + maxPerLevel * nodeHeight + Math.max(0, maxPerLevel - 1) * 18;
    levels.forEach((lvl, colIdx) => {
      const items = byLevel.get(lvl) ?? [];
      items.forEach((n, rowIdx) => {
        coords.set(n.id, {
          x: pad + colIdx * (nodeWidth + hGap),
          y: pad + rowIdx * (nodeHeight + 18),
        });
      });
    });
  } else {
    const rows = Math.max(1, levels.length);
    const colsPerRow = Math.min(3, maxPerLevel);
    svgWidth = Math.max(
      420,
      pad * 2 + colsPerRow * nodeWidth + Math.max(0, colsPerRow - 1) * hGap,
    );
    let currentY = pad;
    for (let rIdx = 0; rIdx < rows; rIdx++) {
      const items = byLevel.get(levels[rIdx]) ?? [];
      const subRows = Math.ceil(items.length / 3);
      items.forEach((n, idx) => {
        const subR = Math.floor(idx / 3);
        const subC = idx % 3;
        coords.set(n.id, {
          x: pad + subC * (nodeWidth + hGap),
          y: currentY + subR * (nodeHeight + 14),
        });
      });
      currentY += subRows * (nodeHeight + 14) + vGap;
    }
    svgHeight = Math.max(180, currentY);
  }

  return (
    <div className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-border">
        <h4 className="font-semibold text-text-primary">{title}</h4>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowSource((prev) => !prev)}
            className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-1 text-[11px] font-medium text-text-secondary hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <Code2 size={12} aria-hidden="true" />
            <span>{showSource ? "Diagram View" : "Mermaid Source"}</span>
          </button>
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1 rounded-[var(--radius-sm)] border border-border bg-bg-primary px-2 py-1 text-[11px] font-medium text-text-secondary hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {copied ? (
              <>
                <Check size={12} className="text-success" aria-hidden="true" />
                <span>Copied</span>
              </>
            ) : (
              <>
                <Copy size={12} aria-hidden="true" />
                <span>Copy Mermaid</span>
              </>
            )}
          </button>
        </div>
      </div>

      {showSource ? (
        <pre className="mt-3 overflow-x-auto rounded-[var(--radius-sm)] border border-border bg-bg-code p-3 font-mono text-[11px] text-text-primary">
          <code>{code}</code>
        </pre>
      ) : parsed.nodes.length > 0 ? (
        <div className="mt-3 overflow-x-auto">
          <svg
            viewBox={`0 0 ${svgWidth} ${svgHeight}`}
            className="w-full min-w-[360px] h-auto max-h-[340px]"
            role="img"
            aria-label={title}
          >
            <defs>
              <marker
                id={`arrow-${title.replace(/\W+/g, "")}`}
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto-start-reverse"
              >
                <path d="M 0 1 L 10 5 L 0 9 z" fill="currentColor" />
              </marker>
            </defs>

            {parsed.edges.map((edge, idx) => {
              const p1 = coords.get(edge.from);
              const p2 = coords.get(edge.to);
              if (!p1 || !p2) return null;
              const x1 = isHorizontal ? p1.x + nodeWidth : p1.x + nodeWidth / 2;
              const y1 = isHorizontal ? p1.y + nodeHeight / 2 : p1.y + nodeHeight;
              const x2 = isHorizontal ? p2.x : p2.x + nodeWidth / 2;
              const y2 = isHorizontal ? p2.y + nodeHeight / 2 : p2.y;
              return (
                <line
                  key={`${edge.from}-${edge.to}-${idx}`}
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  stroke="currentColor"
                  strokeWidth="1.5"
                  className="text-border-strong"
                  markerEnd={`url(#arrow-${title.replace(/\W+/g, "")})`}
                />
              );
            })}

            {parsed.nodes.map((node) => {
              const pos = coords.get(node.id);
              if (!pos) return null;
              const shortLabel =
                node.label.length > 22
                  ? `${node.label.slice(0, 20)}...`
                  : node.label;
              return (
                <g key={node.id} transform={`translate(${pos.x}, ${pos.y})`}>
                  <rect
                    width={nodeWidth}
                    height={nodeHeight}
                    rx="6"
                    className="fill-bg-primary stroke-border-strong"
                    strokeWidth="1.2"
                  />
                  <text
                    x={nodeWidth / 2}
                    y={nodeHeight / 2 + 4}
                    textAnchor="middle"
                    className="fill-text-primary font-mono text-[11px]"
                  >
                    {shortLabel}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      ) : (
        <pre className="mt-3 overflow-x-auto rounded-[var(--radius-sm)] border border-border bg-bg-code p-3 font-mono text-[11px] text-text-primary">
          <code>{code}</code>
        </pre>
      )}
    </div>
  );
}
