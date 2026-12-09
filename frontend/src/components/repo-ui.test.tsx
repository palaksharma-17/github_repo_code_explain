// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { FolderTree } from "@/components/folder-tree";
import { IndexedReposList } from "@/components/indexed-repos-list";
import { ItemExplainDrawer } from "@/components/item-explain-drawer";
import { MarkdownAnswer } from "@/components/markdown-answer";
import { MermaidDiagram } from "@/components/mermaid-diagram";
import { QASection } from "@/components/qa-section";
import { RepoExplanation } from "@/components/repo-explanation";
import { RepoForm } from "@/components/repo-form";
import { RepoStatusPanel } from "@/components/repo-status-panel";
import { chatToMarkdown, explanationToMarkdown } from "@/lib/export-markdown";
import { buildGitHubBlobUrl } from "@/lib/github-url";
import type { Citation, FileTreeNode } from "@/lib/types";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("MarkdownAnswer", () => {
  it("turns inline bracket and backtick citations into clickable citation buttons", () => {
    const onOpenCitation = vi.fn();
    render(
      <MarkdownAnswer
        content={
          "Authentication uses JWT [src/auth.py#L6-L10] and `src/models.py#L1-L5`."
        }
        onOpenCitation={onOpenCitation}
      />,
    );

    const jwtBtn = screen.getByRole("button", { name: "src/auth.py#L6-L10" });
    fireEvent.click(jwtBtn);
    expect(onOpenCitation).toHaveBeenCalledTimes(1);
    expect(onOpenCitation.mock.calls[0][0]).toMatchObject({
      file_path: "src/auth.py",
      start_line: 6,
      end_line: 10,
      label: "src/auth.py#L6-L10",
    });

    const modelBtn = screen.getByRole("button", { name: "src/models.py#L1-L5" });
    fireEvent.click(modelBtn);
    expect(onOpenCitation).toHaveBeenCalledTimes(2);
    expect(onOpenCitation.mock.calls[1][0]).toMatchObject({
      file_path: "src/models.py",
      start_line: 1,
      end_line: 5,
    });
  });
});

describe("FolderTree", () => {
  const sampleTree: FileTreeNode = {
    name: "/",
    path: "",
    type: "dir",
    children: [
      {
        name: "src",
        path: "src",
        type: "dir",
        children: [
          {
            name: "auth.py",
            path: "src/auth.py",
            type: "file",
            language: "python",
            lines: 20,
            size_bytes: 500,
            children: [],
          },
          {
            name: "server.py",
            path: "src/server.py",
            type: "file",
            language: "python",
            lines: 40,
            size_bytes: 900,
            children: [],
          },
        ],
      },
      {
        name: "README.md",
        path: "README.md",
        type: "file",
        language: "markdown",
        lines: 12,
        size_bytes: 200,
        children: [],
      },
    ],
  };

  it("filters files by path and triggers onOpenFile on click", () => {
    const onOpenFile = vi.fn();
    render(
      <FolderTree
        tree={sampleTree}
        totalFiles={3}
        languages={[
          { language: "python", files: 2 },
          { language: "markdown", files: 1 },
        ]}
        onOpenFile={onOpenFile}
      />,
    );

    expect(screen.getByText("python (2)")).toBeTruthy();
    expect(screen.getByText("3 indexed files")).toBeTruthy();

    const filterInput = screen.getByPlaceholderText(/Filter files by path/i);
    fireEvent.change(filterInput, { target: { value: "auth" } });

    expect(screen.getByText("auth.py")).toBeTruthy();
    expect(screen.queryByText("server.py")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /auth\.py/i }));
    expect(onOpenFile).toHaveBeenCalledTimes(1);
    expect(onOpenFile.mock.calls[0][0]).toMatchObject({
      file_path: "src/auth.py",
      start_line: 1,
      end_line: 20,
    });
  });
});

describe("RepoExplanation", () => {
  it("renders summary, tech stack, architecture, folder structure, how to run, and key modules", async () => {
    const onOpenCitation = vi.fn();
    const onSuggestedQuestions = vi.fn();

    const fetchMock = vi.fn().mockImplementation(async (url: string) => {
      if (url.endsWith("/tree")) {
        return {
          ok: true,
          json: async () => ({
            repo_id: "acme/app",
            total_files: 1,
            languages: [{ language: "python", files: 1 }],
            tree: {
              name: "/",
              path: "",
              type: "dir",
              children: [
                {
                  name: "main.py",
                  path: "main.py",
                  type: "file",
                  language: "python",
                  lines: 15,
                  size_bytes: 250,
                  children: [],
                },
              ],
            },
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          repo_id: "acme/app",
          summary: "Acme app serves HTTP routes [main.py#L1-L10].",
          tech_stack: [
            {
              name: "FastAPI",
              category: "Framework",
              details: "Web API framework",
              citation: "main.py#L1-L10",
            },
          ],
          architecture: {
            overview: "Modular API backend.",
            components: [
              {
                name: "API Router",
                responsibility: "Routes incoming requests",
                files: ["main.py"],
              },
            ],
            data_flow: "Client -> FastAPI -> Response",
          },
          folder_structure_summary: "Root contains main.py.",
          how_to_run: {
            prerequisites: ["Python 3.12"],
            env_vars: ["PORT"],
            steps: [
              {
                title: "Start server",
                command: "uvicorn main:app --port 8000",
                notes: "Runs locally",
                citation: "README.md#L5-L8",
              },
            ],
          },
          key_modules: [
            {
              file_path: "main.py",
              start_line: 1,
              end_line: 10,
              title: "Application Entry",
              description: "Defines FastAPI routes",
            },
          ],
          notable_dependencies: [
            {
              name: "fastapi",
              version: ">=0.115",
              purpose: "HTTP API framework",
              citation: "requirements.txt#L1-L2",
            },
          ],
          suggested_questions: ["How are routes configured?"],
          citations: [],
          model: "claude-test",
          cached: false,
        }),
      };
    });

    vi.stubGlobal("fetch", fetchMock);

    render(
      <RepoExplanation
        owner="acme"
        repo="app"
        onOpenCitation={onOpenCitation}
        onSuggestedQuestions={onSuggestedQuestions}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText(/Acme app serves HTTP routes/i)).toBeTruthy();
    });

    expect(screen.getByText("FastAPI")).toBeTruthy();
    expect(screen.getByText("Modular API backend.")).toBeTruthy();
    expect(screen.getByText("uvicorn main:app --port 8000")).toBeTruthy();
    expect(screen.getByText("Application Entry")).toBeTruthy();
    expect(screen.getByText("fastapi")).toBeTruthy();
    expect(screen.getByText("Root contains main.py.")).toBeTruthy();
    expect(onSuggestedQuestions).toHaveBeenCalledWith([
      "How are routes configured?",
    ]);

    fireEvent.click(screen.getByRole("button", { name: "requirements.txt#L1-L2" }));
    expect(onOpenCitation).toHaveBeenCalledWith(
      expect.objectContaining({
        file_path: "requirements.txt",
        start_line: 1,
        end_line: 2,
      }),
      expect.anything(),
    );

    fireEvent.click(screen.getByRole("button", { name: /Inspect Source/i }));
    expect(onOpenCitation).toHaveBeenCalledWith(
      expect.objectContaining({
        file_path: "main.py",
        start_line: 1,
        end_line: 10,
      }),
      expect.anything(),
    );

    fireEvent.click(screen.getByRole("button", { name: /Regenerate/i }));
    await waitFor(() => {
      const postCall = fetchMock.mock.calls.find(
        (call) => call[1]?.method === "POST",
      );
      expect(postCall).toBeTruthy();
    });
  });

  it("keeps folder structure accessible when /explain fails due to missing API key", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (url: string) => {
        if (url.endsWith("/tree")) {
          return {
            ok: true,
            json: async () => ({
              repo_id: "acme/app",
              total_files: 1,
              languages: [{ language: "python", files: 1 }],
              tree: {
                name: "/",
                path: "",
                type: "dir",
                children: [
                  {
                    name: "app.py",
                    path: "app.py",
                    type: "file",
                    language: "python",
                    lines: 10,
                    size_bytes: 100,
                    children: [],
                  },
                ],
              },
            }),
          };
        }
        return {
          ok: false,
          status: 502,
          statusText: "Bad Gateway",
          json: async () => ({
            error: {
              message: "Anthropic API key is not configured.",
            },
          }),
        };
      }),
    );

    render(
      <RepoExplanation
        owner="acme"
        repo="app"
        onOpenCitation={vi.fn()}
      />,
    );

    await waitFor(() => {
      expect(
        screen.getByText(/Claude API Key Required for AI Overview/i),
      ).toBeTruthy();
    });
    expect(screen.getByText("app.py")).toBeTruthy();
  });
});

describe("QASection multi-turn chat", () => {
  function makeSseResponse(answerText: string, citations: Citation[] = []) {
    const payload =
      `event: citations\ndata: ${JSON.stringify(citations)}\n\n` +
      `event: token\ndata: ${JSON.stringify({ text: answerText })}\n\n` +
      `event: done\ndata: [DONE]\n\n`;
    return {
      ok: true,
      body: new ReadableStream({
        start(controller) {
          controller.enqueue(new TextEncoder().encode(payload));
          controller.close();
        },
      }),
    };
  }

  it("sends prior conversation history on follow-up questions", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        makeSseResponse("First answer citing [src/auth.py#L1-L5].", [
          {
            file_path: "src/auth.py",
            start_line: 1,
            end_line: 5,
            label: "src/auth.py#L1-L5",
            snippet: "import jwt",
          },
        ]),
      )
      .mockResolvedValueOnce(makeSseResponse("Follow-up explanation."));

    vi.stubGlobal("fetch", fetchMock);

    render(
      <QASection
        owner="demo-corp"
        repo="user-service"
        suggestedQuestions={["How does auth work?"]}
        onOpenCitation={vi.fn()}
      />,
    );

    // Click suggested starter question
    fireEvent.click(screen.getByRole("button", { name: "How does auth work?" }));

    await waitFor(() => {
      expect(screen.getByText(/First answer citing/i)).toBeTruthy();
    });

    // Submit follow-up question
    const input = screen.getByPlaceholderText(/Ask a follow-up question/i);
    fireEvent.change(input, { target: { value: "What errors can it raise?" } });
    fireEvent.click(screen.getByRole("button", { name: /Ask Follow-Up/i }));

    await waitFor(() => {
      expect(screen.getByText("Follow-up explanation.")).toBeTruthy();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    const secondBody = JSON.parse(String(fetchMock.mock.calls[1][1].body));
    expect(secondBody.question).toBe("What errors can it raise?");
    expect(secondBody.history).toEqual([
      { role: "user", content: "How does auth work?" },
      {
        role: "assistant",
        content: "First answer citing [src/auth.py#L1-L5].",
      },
    ]);

    // Clear chat resets conversation
    fireEvent.click(screen.getByRole("button", { name: /Clear Chat/i }));
    expect(screen.queryByText("Follow-up explanation.")).toBeNull();
  });

  it("links citation cards to GitHub at the indexed commit SHA", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(
      makeSseResponse("Checked in [src/auth.py#L10-L25].", [
        {
          file_path: "src/auth.py",
          start_line: 10,
          end_line: 25,
          label: "src/auth.py#L10-L25",
          snippet: "def verify(): pass",
          commit_sha: "9fceb02abcdef123",
        },
      ]),
    );
    vi.stubGlobal("fetch", fetchMock);

    render(
      <QASection
        owner="acme"
        repo="web"
        commitSha="9fceb02abcdef123"
        branch="main"
        onOpenCitation={vi.fn()}
      />,
    );

    const input = screen.getByLabelText(/Ask a question/i);
    fireEvent.change(input, { target: { value: "Where is verify?" } });
    fireEvent.click(screen.getByRole("button", { name: /Ask Question/i }));

    await waitFor(() => {
      const ghLink = screen.getByRole("link", {
        name: /Open src\/auth\.py:L10-L25 on GitHub/i,
      });
      expect(ghLink.getAttribute("href")).toBe(
        "https://github.com/acme/web/blob/9fceb02abcdef123/src/auth.py#L10-L25",
      );
    });

    expect(
      buildGitHubBlobUrl(
        "acme",
        "web",
        {
          file_path: "src/single.py",
          start_line: 7,
          end_line: 7,
          commit_sha: "abc1234",
        },
        "main",
      ),
    ).toBe("https://github.com/acme/web/blob/abc1234/src/single.py#L7");
  });
});

describe("RepoStatusPanel ingestion progress and truncation", () => {
  it("renders progress percentage during embedding and truncation banner when ready", () => {
    const { rerender } = render(
      <RepoStatusPanel
        owner="acme"
        repo="big-repo"
        isPolling={true}
        onRefresh={vi.fn()}
        statusData={{
          repo_id: "acme/big-repo",
          status: "embedding",
          progress: 82,
          message: "Generating vector embeddings (40/50 chunks)...",
          commit_sha: null,
          branch: "main",
          files_indexed: 0,
          chunks_indexed: 0,
          total_bytes: 0,
          truncated: false,
          truncation_reason: null,
          duration_seconds: 2.4,
          error: null,
        }}
      />,
    );

    const progressbar = screen.getByRole("progressbar");
    expect(progressbar.getAttribute("aria-valuenow")).toBe("82");
    expect(screen.getByText("82%")).toBeTruthy();
    expect(
      screen.getByText("Generating vector embeddings (40/50 chunks)..."),
    ).toBeTruthy();

    rerender(
      <RepoStatusPanel
        owner="acme"
        repo="big-repo"
        isPolling={false}
        onRefresh={vi.fn()}
        statusData={{
          repo_id: "acme/big-repo",
          status: "ready",
          progress: 100,
          message: "Ready",
          commit_sha: "deadbeef12345",
          branch: "main",
          files_indexed: 500,
          chunks_indexed: 1200,
          total_bytes: 5000000,
          truncated: true,
          truncation_reason: "kept top 500 of 750 eligible text files.",
          duration_seconds: 12.1,
          error: null,
        }}
      />,
    );

    expect(screen.getByText("deadbeef".slice(0, 7))).toBeTruthy();
    expect(
      screen.getByText(/Repository Partially Indexed \(Truncated\)/i),
    ).toBeTruthy();
    expect(
      screen.getByText("kept top 500 of 750 eligible text files."),
    ).toBeTruthy();
  });
});

describe("Phase 5 Home states and Markdown export", () => {
  it("validates unsupported hosts and malformed shorthand on RepoForm", async () => {
    render(<RepoForm />);
    const input = screen.getByLabelText(/GitHub repository URL/i);
    const submitBtn = screen.getByRole("button", { name: /Index Repository/i });

    fireEvent.change(input, { target: { value: "https://gitlab.com/foo/bar" } });
    fireEvent.click(submitBtn);
    expect(screen.getByText(/Unsupported host 'gitlab\.com'/i)).toBeTruthy();

    fireEvent.change(input, { target: { value: "invalid-no-slash" } });
    fireEvent.click(submitBtn);
    expect(
      screen.getByText(/exact 'owner\/repo' shorthand/i),
    ).toBeTruthy();
  });

  it("renders loading, error with retry, empty, and ready states on IndexedReposList", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error("Failed to fetch"))
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ repos: [] }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          repos: [
            {
              repo_id: "acme/ready-app",
              commit_sha: "abc123456789",
              files_indexed: 12,
              chunks_indexed: 28,
              truncated: true,
              duration_seconds: 1.4,
              indexed_at: "2026-12-09T00:00:00Z",
              has_explanation: true,
            },
          ],
        }),
      });
    vi.stubGlobal("fetch", fetchMock);

    render(<IndexedReposList />);
    expect(
      screen.getByLabelText(/Loading indexed repositories/i),
    ).toBeTruthy();

    await waitFor(() => {
      expect(screen.getByText(/Failed to fetch/i)).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/No repositories are indexed yet/i),
      ).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /Refresh/i }));
    await waitFor(() => {
      expect(screen.getByText("acme/ready-app")).toBeTruthy();
      expect(screen.getByText(/12 files • 28 chunks • abc1234 • truncated/)).toBeTruthy();
    });
  });

  it("serializes explanation and Q&A transcript cleanly to Markdown and triggers Copy Markdown", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", {
      clipboard: { writeText },
    });

    const md = explanationToMarkdown(
      "acme",
      "app",
      {
        repo_id: "acme/app",
        summary: "FastAPI microservice [main.py#L1-L10].",
        tech_stack: [
          {
            name: "FastAPI",
            category: "Framework",
            details: "REST API",
            citation: "main.py#L1-L10",
          },
        ],
        architecture: {
          overview: "Clean API handler.",
          components: [
            {
              name: "Router",
              responsibility: "Handles HTTP",
              files: ["main.py"],
            },
          ],
          data_flow: "Client -> Router",
        },
        folder_structure_summary: "Single main module.",
        how_to_run: {
          prerequisites: ["Python 3.11+"],
          env_vars: ["PORT"],
          steps: [
            {
              title: "Start",
              command: "uvicorn main:app",
              notes: "Runs locally",
              citation: "README.md#L1-L5",
            },
          ],
        },
        key_modules: [
          {
            file_path: "main.py",
            start_line: 1,
            end_line: 10,
            title: "Entry",
            description: "Creates FastAPI app.",
          },
        ],
        notable_dependencies: [
          {
            name: "fastapi",
            version: ">=0.115",
            purpose: "API routing",
            citation: "requirements.txt#L1-L2",
          },
        ],
        suggested_questions: [],
        citations: [],
        model: "claude-sonnet-5-5",
        cached: false,
      },
      null,
      {
        repo_id: "acme/app",
        status: "ready",
        progress: 100,
        message: "Ready",
        commit_sha: "deadbeef1234",
        branch: "main",
        files_indexed: 3,
        chunks_indexed: 5,
        total_bytes: 500,
        truncated: false,
        truncation_reason: null,
        duration_seconds: 0.5,
        error: null,
      },
    );

    expect(md).toContain("# acme/app — Repository Explanation");
    expect(md).toContain("## Notable Dependencies");
    expect(md).toContain(
      "https://github.com/acme/app/blob/deadbeef1234/main.py#L1-L10",
    );

    const chatMd = chatToMarkdown(
      "acme",
      "app",
      [
        { role: "user", content: "Where is entry?" },
        {
          role: "assistant",
          content: "In main.py.",
          citations: [
            {
              file_path: "main.py",
              start_line: 1,
              end_line: 10,
              label: "main.py#L1-L10",
              snippet: "app = FastAPI()",
              commit_sha: "deadbeef1234",
            },
          ],
        },
      ],
      "deadbeef1234",
    );
    expect(chatMd).toContain("# acme/app — Q&A Transcript");
    expect(chatMd).toContain(
      "https://github.com/acme/app/blob/deadbeef1234/main.py#L1-L10",
    );

    const fetchMock = vi.fn().mockImplementation(async (url: string) => {
      if (url.endsWith("/tree")) {
        return {
          ok: true,
          json: async () => ({
            repo_id: "acme/app",
            total_files: 1,
            languages: [{ language: "python", files: 1 }],
            tree: { name: "/", path: "", type: "dir", children: [] },
          }),
        };
      }
      return {
        ok: true,
        json: async () => ({
          repo_id: "acme/app",
          summary: "Summary text",
          tech_stack: [],
          architecture: { overview: "Simple", components: [], data_flow: "" },
          folder_structure_summary: "",
          how_to_run: { prerequisites: [], env_vars: [], steps: [] },
          key_modules: [],
          notable_dependencies: [],
          suggested_questions: [],
          citations: [],
          model: "claude-sonnet-5-5",
          cached: true,
        }),
      };
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<RepoExplanation owner="acme" repo="app" onOpenCitation={vi.fn()} />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Copy Markdown/i })).toBeTruthy();
    });
    fireEvent.click(screen.getByRole("button", { name: /Copy Markdown/i }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledTimes(1);
    });
  });

  it("renders Mermaid diagrams, reading guide, and single file/folder on-click explanation", async () => {
    render(
      <MermaidDiagram
        title="Architecture Flow"
        code={'flowchart TD\n  a["src/server.py"]\n  b["src/auth.py"]\n  a --> b'}
      />,
    );
    expect(screen.getByRole("img", { name: "Architecture Flow" })).toBeTruthy();
    expect(screen.getByText("src/server.py")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Mermaid Source/i }));
    expect(screen.getByText(/flowchart TD/)).toBeTruthy();

    const onExplainItem = vi.fn();
    render(
      <FolderTree
        tree={{
          name: "/",
          path: "",
          type: "dir",
          children: [
            {
              name: "src",
              path: "src",
              type: "dir",
              children: [
                {
                  name: "auth.py",
                  path: "src/auth.py",
                  type: "file",
                  language: "python",
                  lines: 18,
                  size_bytes: 320,
                  children: [],
                },
              ],
            },
          ],
        }}
        totalFiles={1}
        languages={[{ language: "python", files: 1 }]}
        onOpenFile={vi.fn()}
        onExplainItem={onExplainItem}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Explain folder src" }));
    fireEvent.click(screen.getByRole("button", { name: "Explain file src/auth.py" }));
    expect(onExplainItem).toHaveBeenNthCalledWith(1, "src", "dir", expect.anything());
    expect(onExplainItem).toHaveBeenNthCalledWith(
      2,
      "src/auth.py",
      "file",
      expect.anything(),
    );

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          repo_id: "acme/app",
          path: "src/auth.py",
          target_type: "file",
          summary: "Handles JWT encoding and decoding.",
          key_symbols: ["function verify_access_token (src/auth.py#L12)"],
          dependencies: ["jwt"],
          citations: [],
          source: "structural",
          model: "static-ast",
        }),
      }),
    );

    render(
      <ItemExplainDrawer
        repoId="acme/app"
        target={{ path: "src/auth.py", type: "file" }}
        isOpen={true}
        onClose={vi.fn()}
        onOpenCitation={vi.fn()}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("Handles JWT encoding and decoding.")).toBeTruthy();
      expect(screen.getByText("function verify_access_token (src/auth.py#L12)")).toBeTruthy();
      expect(screen.getByText("jwt")).toBeTruthy();
    });
  });
});
