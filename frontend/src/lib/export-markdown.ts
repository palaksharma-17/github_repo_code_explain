import { buildGitHubBlobUrl } from "@/lib/github-url";
import type {
  ChatMessage,
  Citation,
  FileTreeNode,
  RepoExplanationResponse,
  RepoTreeResponse,
  StatusResponse,
} from "@/lib/types";

function renderTreeLines(node: FileTreeNode, prefix = ""): string[] {
  const lines: string[] = [];
  node.children.forEach((child, idx) => {
    const isLast = idx === node.children.length - 1;
    const connector = isLast ? "└── " : "├── ";
    const meta =
      child.type === "file" && child.lines ? ` (${child.lines}L)` : "";
    lines.push(`${prefix}${connector}${child.name}${meta}`);
    if (child.type === "dir" && child.children.length > 0 && lines.length < 150) {
      lines.push(
        ...renderTreeLines(child, `${prefix}${isLast ? "    " : "│   "}`),
      );
    }
  });
  return lines;
}

function formatInlineCitation(
  owner: string,
  repo: string,
  rawRef: string,
  commitSha?: string | null,
  branch?: string | null,
): string {
  const cleaned = rawRef.trim().replace(/^`+|`+$/g, "");
  if (!cleaned) return "";
  const match = cleaned.match(/^(.+?)#L(\d+)(?:-L?(\d+))?$/);
  const filePath = match ? match[1] : cleaned;
  const startLine = match ? Number.parseInt(match[2], 10) : 1;
  const endLine = match?.[3] ? Number.parseInt(match[3], 10) : startLine;
  const url = buildGitHubBlobUrl(
    owner,
    repo,
    {
      file_path: filePath,
      start_line: startLine,
      end_line: endLine,
      commit_sha: commitSha ?? null,
    },
    branch,
  );
  return `[${cleaned}](${url})`;
}

/**
 * Serialize a structured repository explanation (+ optional folder tree/status)
 * into portable GitHub-Flavored Markdown with permanent commit permalinks.
 */
export function explanationToMarkdown(
  owner: string,
  repo: string,
  explanation: RepoExplanationResponse,
  treeData?: RepoTreeResponse | null,
  statusData?: StatusResponse | null,
): string {
  const sha = statusData?.commit_sha ?? null;
  const branch = statusData?.branch ?? null;
  const lines: string[] = [
    `# ${explanation.repo_id} — Repository Explanation`,
    "",
  ];

  const metaParts: string[] = [`- Model: \`${explanation.model}\``];
  if (sha) metaParts.push(`- Commit: \`${sha.slice(0, 12)}\``);
  if (branch && branch !== "HEAD") metaParts.push(`- Branch: \`${branch}\``);
  if (statusData?.files_indexed) {
    metaParts.push(`- Indexed Files: ${statusData.files_indexed}`);
  }
  lines.push(...metaParts, "");

  lines.push("## Summary", "", explanation.summary || "_No summary generated._", "");

  if (explanation.tech_stack.length > 0) {
    lines.push("## Tech Stack", "");
    for (const tech of explanation.tech_stack) {
      const link = tech.citation
        ? ` — ${formatInlineCitation(owner, repo, tech.citation, sha, branch)}`
        : "";
      lines.push(
        `- **${tech.name}** (${tech.category}): ${tech.details}${link}`,
      );
    }
    lines.push("");
  }

  lines.push("## Architecture", "");
  if (explanation.architecture.overview) {
    lines.push(explanation.architecture.overview, "");
  }
  if (explanation.architecture.data_flow) {
    lines.push("### Data Flow", "", explanation.architecture.data_flow, "");
  }
  if (explanation.architecture.components.length > 0) {
    lines.push("### Components", "");
    for (const comp of explanation.architecture.components) {
      const fileLinks = comp.files
        .map((f) => formatInlineCitation(owner, repo, f, sha, branch))
        .filter(Boolean)
        .join(", ");
      const suffix = fileLinks ? ` (${fileLinks})` : "";
      lines.push(`- **${comp.name}**: ${comp.responsibility}${suffix}`);
    }
    lines.push("");
  }

  lines.push("## Folder Structure", "");
  if (explanation.folder_structure_summary) {
    lines.push(explanation.folder_structure_summary, "");
  }
  if (treeData) {
    if (treeData.languages.length > 0) {
      const langLine = treeData.languages
        .slice(0, 8)
        .map((l) => `${l.language} (${l.files})`)
        .join(", ");
      lines.push(`**Languages:** ${langLine}`, "");
    }
    const ascii = renderTreeLines(treeData.tree);
    if (ascii.length > 0) {
      lines.push("```text", ...ascii.slice(0, 140), "```", "");
    }
  }

  lines.push("## How to Run It", "");
  if (explanation.how_to_run.prerequisites.length > 0) {
    lines.push(
      `**Prerequisites:** ${explanation.how_to_run.prerequisites.join(", ")}`,
      "",
    );
  }
  if (explanation.how_to_run.env_vars.length > 0) {
    lines.push(
      `**Environment Variables:** ${explanation.how_to_run.env_vars
        .map((v) => `\`${v}\``)
        .join(", ")}`,
      "",
    );
  }
  explanation.how_to_run.steps.forEach((step, idx) => {
    const link = step.citation
      ? ` (${formatInlineCitation(owner, repo, step.citation, sha, branch)})`
      : "";
    lines.push(`${idx + 1}. **${step.title}**${link}`);
    if (step.notes) lines.push(`   ${step.notes}`);
    if (step.command) {
      lines.push("   ```sh", `   ${step.command}`, "   ```");
    }
  });
  lines.push("");

  if (explanation.key_modules.length > 0) {
    lines.push("## Key Modules", "");
    for (const mod of explanation.key_modules) {
      const url = buildGitHubBlobUrl(
        owner,
        repo,
        {
          file_path: mod.file_path,
          start_line: mod.start_line,
          end_line: mod.end_line,
          commit_sha: sha,
        },
        branch,
      );
      const label =
        mod.start_line === mod.end_line
          ? `${mod.file_path}#L${mod.start_line}`
          : `${mod.file_path}#L${mod.start_line}-L${mod.end_line}`;
      lines.push(`- **${mod.title}** ([${label}](${url})): ${mod.description}`);
    }
    lines.push("");
  }

  if (
    explanation.notable_dependencies &&
    explanation.notable_dependencies.length > 0
  ) {
    lines.push("## Notable Dependencies", "");
    for (const dep of explanation.notable_dependencies) {
      const ver = dep.version ? ` \`${dep.version}\`` : "";
      const link = dep.citation
        ? ` — ${formatInlineCitation(owner, repo, dep.citation, sha, branch)}`
        : "";
      lines.push(`- **${dep.name}**${ver}: ${dep.purpose}${link}`);
    }
    lines.push("");
  }

  if (explanation.start_reading && explanation.start_reading.length > 0) {
    lines.push("## Where to Start Reading", "");
    for (const s of explanation.start_reading) {
      const label = `${s.file_path}#L${s.start_line}-L${s.end_line}`;
      const link = formatInlineCitation(owner, repo, label, sha, branch);
      lines.push(`${s.step}. **${s.category}** (${link}) — ${s.reason}`);
    }
    lines.push("");
  }

  if (explanation.diagrams?.architecture_mermaid) {
    lines.push(
      "## Architecture Diagram",
      "",
      "```mermaid",
      explanation.diagrams.architecture_mermaid,
      "```",
      "",
    );
  }

  if (explanation.diagrams?.dependency_mermaid) {
    lines.push(
      "## Dependency Diagram",
      "",
      "```mermaid",
      explanation.diagrams.dependency_mermaid,
      "```",
      "",
    );
  }

  return lines.join("\n").trim() + "\n";
}

export interface ExportableChatTurn extends ChatMessage {
  citations?: Citation[];
}

/**
 * Serialize a multi-turn repository Q&A thread with GitHub commit citations to Markdown.
 */
export function chatToMarkdown(
  owner: string,
  repo: string,
  turns: ExportableChatTurn[],
  commitSha?: string | null,
  branch?: string | null,
): string {
  const lines: string[] = [`# ${owner}/${repo} — Q&A Transcript`, ""];
  for (const turn of turns) {
    if (!turn.content.trim()) continue;
    lines.push(turn.role === "user" ? "## Question" : "## Answer", "");
    lines.push(turn.content.trim(), "");
    if (turn.role === "assistant" && turn.citations && turn.citations.length > 0) {
      lines.push("**Citations:**");
      for (const c of turn.citations) {
        const url = buildGitHubBlobUrl(owner, repo, c, commitSha || branch);
        lines.push(`- [${c.label}](${url})`);
      }
      lines.push("");
    }
  }
  return lines.join("\n").trim() + "\n";
}
