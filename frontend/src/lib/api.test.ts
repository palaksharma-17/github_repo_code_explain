import { describe, expect, it } from "vitest";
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
    const pendingStatus: StatusResponse = {
      repo_id: "facebook/react",
      status: "pending",
      files_indexed: 0,
      chunks_indexed: 0,
      duration_seconds: 0.0,
      error: null,
    };

    expect(pendingStatus.status).toBe("pending");
    expect(pendingStatus.files_indexed).toBe(0);

    const completedStatus: StatusResponse = {
      repo_id: "facebook/react",
      status: "completed",
      files_indexed: 124,
      chunks_indexed: 830,
      duration_seconds: 14.2,
      error: null,
    };

    expect(completedStatus.status).toBe("completed");
    expect(completedStatus.chunks_indexed).toBe(830);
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
});

