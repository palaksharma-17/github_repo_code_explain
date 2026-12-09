// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { FolderTree } from "@/components/folder-tree";
import { MarkdownAnswer } from "@/components/markdown-answer";
import { QASection } from "@/components/qa-section";
import { RepoExplanation } from "@/components/repo-explanation";
import type { Citation, FileTreeNode } from "@/lib/types";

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
    expect(screen.getByText("Root contains main.py.")).toBeTruthy();
    expect(onSuggestedQuestions).toHaveBeenCalledWith([
      "How are routes configured?",
    ]);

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
});
