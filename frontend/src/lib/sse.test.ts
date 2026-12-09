import { describe, expect, it, vi } from "vitest";
import { streamAsk } from "@/lib/sse";
import type { Citation } from "@/lib/types";

describe("SSE Client streamAsk", () => {
  it("processes token and done events in order", async () => {
    const tokensReceived: string[] = [];
    let isDone = false;
    let citationsReceived: Citation[] = [];

    const mockCitations: Citation[] = [
      {
        file_path: "src/main.py",
        start_line: 1,
        end_line: 10,
        label: "src/main.py#L1-L10",
        snippet: "print('hello')",
      },
    ];

    const ssePayload =
      `event: citations\n` +
      `data: ${JSON.stringify(mockCitations)}\n\n` +
      `event: token\n` +
      `data: ${JSON.stringify({ text: "Hello " })}\n\n` +
      `event: token\n` +
      `data: ${JSON.stringify({ text: "world" })}\n\n` +
      `event: done\n` +
      `data: [DONE]\n\n`;

    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(ssePayload));
        controller.close();
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        body: stream,
      }),
    );

    await new Promise<void>((resolve, reject) => {
      streamAsk("owner/repo", "test question", {
        onCitations: (c) => {
          citationsReceived = c;
        },
        onToken: (t) => {
          tokensReceived.push(t);
        },
        onDone: () => {
          isDone = true;
          resolve();
        },
        onError: (err) => {
          reject(err);
        },
      });
    });

    expect(citationsReceived).toHaveLength(1);
    expect(citationsReceived[0].file_path).toBe("src/main.py");
    expect(tokensReceived.join("")).toBe("Hello world");
    expect(isDone).toBe(true);

    vi.unstubAllGlobals();
  });

  it("handles non-ok API responses cleanly", async () => {
    let capturedError: Error | null = null;

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
        statusText: "Not Found",
        json: async () => ({ detail: "Repository not indexed yet." }),
      }),
    );

    await new Promise<void>((resolve) => {
      streamAsk("owner/repo", "test question", {
        onCitations: () => {},
        onToken: () => {},
        onDone: () => {},
        onError: (err) => {
          capturedError = err;
          resolve();
        },
      });
    });

    expect(capturedError).not.toBeNull();
    expect((capturedError as Error | null)?.message).toBe("Repository not indexed yet.");

    vi.unstubAllGlobals();
  });

  it("handles backend error wrapper format with error.message", async () => {
    let capturedError: Error | null = null;

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        statusText: "Bad Request",
        json: async () => ({
          error: {
            code: "INVALID_REPO",
            message: "Repository not found or private.",
            details: null,
          },
        }),
      }),
    );

    await new Promise<void>((resolve) => {
      streamAsk("owner/repo", "test question", {
        onCitations: () => {},
        onToken: () => {},
        onDone: () => {},
        onError: (err) => {
          capturedError = err;
          resolve();
        },
      });
    });

    expect((capturedError as Error | null)?.message).toBe("Repository not found or private.");
    vi.unstubAllGlobals();
  });

  it("handles SSE error events, split chunks, and history forwarding", async () => {
    let capturedError: Error | null = null;
    let fetchBody = "";

    const stream = new ReadableStream({
      start(controller) {
        const encoder = new TextEncoder();
        // Split between event line and data line across chunks
        controller.enqueue(encoder.encode("event: error\n"));
        controller.enqueue(
          encoder.encode('data: {"message":"Anthropic API key is not configured."}\n\n'),
        );
        controller.close();
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(async (_url: string, init: RequestInit) => {
        fetchBody = String(init.body ?? "");
        return { ok: true, body: stream };
      }),
    );

    await new Promise<void>((resolve) => {
      streamAsk(
        "owner/repo",
        "What about error handling?",
        {
          onCitations: () => {},
          onToken: () => {},
          onDone: () => {},
          onError: (err) => {
            capturedError = err;
            resolve();
          },
        },
        5,
        [{ role: "user", content: "Explain routes.py" }],
      );
    });

    expect((capturedError as Error | null)?.message).toBe(
      "Anthropic API key is not configured.",
    );
    expect(JSON.parse(fetchBody).history).toEqual([
      { role: "user", content: "Explain routes.py" },
    ]);
    vi.unstubAllGlobals();
  });

  it("calls onError if stream closes prematurely without tokens or done", async () => {
    let capturedError: Error | null = null;
    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode("event: citations\ndata: []\n\n"));
        controller.close();
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, body: stream }),
    );

    await new Promise<void>((resolve) => {
      streamAsk("owner/repo", "Explain", {
        onCitations: () => {},
        onToken: () => {},
        onDone: () => {},
        onError: (err) => {
          capturedError = err;
          resolve();
        },
      });
    });

    expect((capturedError as Error | null)?.message).toContain("closed before completing");
    vi.unstubAllGlobals();
  });
});
