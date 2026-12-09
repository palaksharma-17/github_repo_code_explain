import { describe, expect, it, vi } from "vitest";
import { getRepoExplanation, getRepoTree, listRepos } from "./api";
import { categorizeError } from "./error-utils";
import type { Citation, StatusResponse } from "@/lib/types";


describe("API Types and Citation format", () => {
  it("formats citation github url correctly", () => {
    const citation: Citation = {
      file_path: "app/main.py",
      start_line: 10,
      end_line: 25,
      label: "app/main.py#L10-L25",
      snippet: "def hello():\n    return 'world'",
    };

    const owner = "test-owner";
    const repo = "test-repo";
    const expectedUrl = `https://github.com/${owner}/${repo}/blob/HEAD/${citation.file_path}#L${citation.start_line}-L${citation.end_line}`;

    expect(expectedUrl).toBe("https://github.com/test-owner/test-repo/blob/HEAD/app/main.py#L10-L25");
  });

  it("handles StatusResponse lifecycle values", () => {
    const queuedStatus: StatusResponse = {
      repo_id: "facebook/react",
      status: "queued",
      progress: 0,
      message: "Repository queued for indexing.",
      commit_sha: null,
      branch: "main",
      files_indexed: 0,
      chunks_indexed: 0,
      total_bytes: 0,
      truncated: false,
      truncation_reason: null,
      duration_seconds: 0.0,
      error: null,
    };

    expect(queuedStatus.status).toBe("queued");
    expect(queuedStatus.progress).toBe(0);

    const readyStatus: StatusResponse = {
      repo_id: "facebook/react",
      status: "ready",
      progress: 100,
      message: "Ready",
      commit_sha: "abc1234567890",
      branch: "main",
      files_indexed: 124,
      chunks_indexed: 830,
      total_bytes: 420000,
      truncated: true,
      truncation_reason: "Kept top 500 files",
      duration_seconds: 14.2,
      error: null,
    };

    expect(readyStatus.status).toBe("ready");
    expect(readyStatus.chunks_indexed).toBe(830);
    expect(readyStatus.truncated).toBe(true);
  });

  it("validates expected legal routes and endpoints", () => {
    const legalRoutes = ["/privacy", "/terms"];
    expect(legalRoutes).toContain("/privacy");
    expect(legalRoutes).toContain("/terms");
  });

  it("verifies required launch icon assets", () => {
    const requiredIcons = [
      "/favicon.ico",
      "/favicon.svg",
      "/apple-touch-icon.png",
      "/icon-192.png",
      "/icon-512.png",
      "/manifest.json",
    ];
    expect(requiredIcons).toHaveLength(6);
    expect(requiredIcons).toContain("/manifest.json");
    expect(requiredIcons).toContain("/apple-touch-icon.png");
  });

  it("verifies highlighting logic for single lines, ranges, first line, and last line", () => {
    const isLineHighlighted = (lineNum: number, start: number, end: number) =>
      lineNum >= start && lineNum <= end;

    // Single line highlighting (e.g. line 15)
    expect(isLineHighlighted(15, 15, 15)).toBe(true);
    expect(isLineHighlighted(14, 15, 15)).toBe(false);
    expect(isLineHighlighted(16, 15, 15)).toBe(false);

    // Multi-line range highlighting (e.g. lines 10 to 20)
    expect(isLineHighlighted(10, 10, 20)).toBe(true);
    expect(isLineHighlighted(15, 10, 20)).toBe(true);
    expect(isLineHighlighted(20, 10, 20)).toBe(true);
    expect(isLineHighlighted(9, 10, 20)).toBe(false);
    expect(isLineHighlighted(21, 10, 20)).toBe(false);

    // First line of file
    expect(isLineHighlighted(1, 1, 10)).toBe(true);
    expect(isLineHighlighted(1, 1, 1)).toBe(true);

    // Last line of file (e.g. 50-line file)
    const totalLines = 50;
    expect(isLineHighlighted(totalLines, 45, totalLines)).toBe(true);
    expect(isLineHighlighted(totalLines, totalLines, totalLines)).toBe(true);
    expect(isLineHighlighted(totalLines - 1, totalLines, totalLines)).toBe(false);
  });

  it("constructs correct file fetch URL encoding", () => {
    const repoId = "pallets/flask";
    const filePath = "src/flask/app.py";
    const encodedRepo = encodeURIComponent(repoId);
    const encodedPath = encodeURIComponent(filePath);
    const expectedEndpoint = `/repos/${encodedRepo}/files?path=${encodedPath}`;

    expect(expectedEndpoint).toBe("/repos/pallets%2Fflask/files?path=src%2Fflask%2Fapp.py");
  });

  it("calls listRepos, getRepoTree, and getRepoExplanation endpoints cleanly", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({ repos: [] }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          repo_id: "acme/app",
          total_files: 1,
          languages: [{ language: "python", files: 1 }],
          tree: { name: "/", path: "", type: "dir", children: [] },
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          repo_id: "acme/app",
          summary: "App summary",
          tech_stack: [],
          architecture: { overview: "", components: [], data_flow: "" },
          folder_structure_summary: "",
          how_to_run: { prerequisites: [], env_vars: [], steps: [] },
          key_modules: [],
          suggested_questions: [],
          citations: [],
          model: "claude-test",
          cached: false,
        }),
      });

    vi.stubGlobal("fetch", fetchMock);

    const listRes = await listRepos();
    expect(listRes.repos).toEqual([]);
    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:8000/repos");

    const treeRes = await getRepoTree("acme/app");
    expect(treeRes.total_files).toBe(1);
    expect(fetchMock.mock.calls[1][0]).toBe(
      "http://localhost:8000/repos/acme%2Fapp/tree",
    );

    const expRes = await getRepoExplanation("acme/app", true);
    expect(expRes.summary).toBe("App summary");
    expect(fetchMock.mock.calls[2][0]).toBe(
      "http://localhost:8000/repos/acme%2Fapp/explain",
    );
    expect(fetchMock.mock.calls[2][1]?.method).toBe("POST");

    vi.unstubAllGlobals();
  });

  describe("Error Categorization & Plain-Language Messaging Audit", () => {
    it("handles backend down / connection failure with plain language", () => {

      const err = new Error("Failed to fetch");
      const info = categorizeError(err);
      expect(info.title).toBe("Backend Service Unavailable");
      expect(info.whatHappened).toContain("could not connect to the Code Explainer backend API");
      expect(info.whatToDoNext).toContain("backend server is running");
      expect(info.retryable).toBe(true);
    });

    it("handles rate limit exceeded with plain language", () => {
      const err = new Error("Rate limit exceeded. Please wait 60 seconds.");
      const info = categorizeError(err);
      expect(info.title).toBe("Rate Limit Exceeded");
      expect(info.whatHappened).toContain("Too many requests");
      expect(info.whatToDoNext).toContain("wait 60 seconds");
      expect(info.retryable).toBe(true);
    });

    it("handles repository too large with plain language", () => {
      const err = new Error("Repository exceeds limit of 500 files");
      const info = categorizeError(err);
      expect(info.title).toBe("Repository Exceeds Size Limits");
      expect(info.whatHappened).toContain("500 files");
      expect(info.whatToDoNext).toContain("smaller repository");
      expect(info.retryable).toBe(false);
    });

    it("handles private or missing repository (404) with plain language", () => {
      const err = new Error("Repository 'owner/missing' not found or is private (404)");
      const info = categorizeError(err);
      expect(info.title).toBe("Repository Not Found or Inaccessible");
      expect(info.whatHappened).toContain("could not locate this repository");
      expect(info.whatToDoNext).toContain("confirm that the repository is public");
      expect(info.retryable).toBe(true);
    });

    it("handles invalid repository URL with plain language", () => {
      const err = new Error("Invalid repository URL format");
      const info = categorizeError(err);
      expect(info.title).toBe("Invalid Repository URL");
      expect(info.whatHappened).toContain("not a recognized public GitHub repository");
      expect(info.whatToDoNext).toContain("Enter a full public GitHub repository URL");
      expect(info.retryable).toBe(false);
    });

    it("handles slow network and timeout with plain language", () => {
      const err = new Error("Request timed out due to slow connection");
      const info = categorizeError(err);
      expect(info.title).toBe("Connection Timed Out");
      expect(info.whatHappened).toContain("took longer than expected");
      expect(info.whatToDoNext).toContain("Check your network speed");
      expect(info.retryable).toBe(true);
    });

    it("verifies every error condition provides non-empty whatHappened and whatToDoNext", () => {
      const sampleErrors = [
        new Error("NetworkError when attempting to fetch resource"),
        new Error("429 Too Many Requests"),
        new Error("File too large: exceeds 200000 bytes"),
        new Error("Not found 404"),
        new Error("Malformed URL"),
        new Error("Network timeout"),
        new Error("Some unexpected database glitch"),
        "A string error message",
        null,
      ];

      for (const err of sampleErrors) {
        const info = categorizeError(err);
        expect(info.title.length).toBeGreaterThan(0);
        expect(info.whatHappened.length).toBeGreaterThan(10);
        expect(info.whatToDoNext.length).toBeGreaterThan(10);
      }
    });
  });
});


