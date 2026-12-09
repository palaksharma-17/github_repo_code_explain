/**
 * Server-Sent Events client for streaming answers from the ask endpoint.
 *
 * Uses the fetch API instead of EventSource so we can send POST requests
 * with a JSON body (EventSource only supports GET).
 *
 * The backend emits three event types:
 *   - "citations": data is a JSON array of Citation objects
 *   - "token":     data is { "text": "..." }
 *   - "done":      data is "[DONE]"
 */

import { API_URL } from "@/lib/env";
import type {
  ChatMessage,
  Citation,
  SSETokenEvent,
  StreamCallbacks,
} from "@/lib/types";

/**
 * Start a streaming ask request.
 *
 * Returns an AbortController so the caller can cancel the stream.
 */
export function streamAsk(
  repoId: string,
  question: string,
  callbacks: StreamCallbacks,
  topK?: number,
  history?: ChatMessage[],
): AbortController {
  const controller = new AbortController();

  const url = `${API_URL}/repos/${encodeURIComponent(repoId)}/ask`;
  const body = JSON.stringify({
    question,
    top_k: topK,
    stream: true,
    ...(history && history.length > 0 ? { history } : {}),
  });

  (async () => {
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body,
        signal: controller.signal,
      });

      if (!res.ok) {
        let detail = res.statusText;
        try {
          const errBody = (await res.json()) as {
            detail?: string;
            error?: { message?: string };
          };
          if (errBody.error?.message) {
            detail = errBody.error.message;
          } else if (errBody.detail) {
            detail = errBody.detail;
          }
        } catch {
          // Keep statusText.
        }
        callbacks.onError(new Error(detail));
        return;
      }

      if (!res.body) {
        callbacks.onError(new Error("Response body is empty."));
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let currentEvent = "";
      let streamSettled = false;
      let receivedAnyToken = false;

      const wrappedCallbacks: StreamCallbacks = {
        onCitations: callbacks.onCitations,
        onToken: (text) => {
          receivedAnyToken = true;
          callbacks.onToken(text);
        },
        onDone: () => {
          if (streamSettled) return;
          streamSettled = true;
          callbacks.onDone();
        },
        onError: (err) => {
          if (streamSettled) return;
          streamSettled = true;
          callbacks.onError(err);
        },
      };

      const processLine = (line: string) => {
        if (line.startsWith("event: ")) {
          currentEvent = line.slice(7).trim();
        } else if (line.startsWith("data: ")) {
          const data = line.slice(6);
          handleEvent(currentEvent, data, wrappedCallbacks);
          currentEvent = "";
        }
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split(/\r?\n/);
        // Keep the last partial line in the buffer.
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          processLine(line);
        }
      }

      if (buffer.trim()) {
        processLine(buffer);
      }

      if (!streamSettled) {
        if (receivedAnyToken) {
          wrappedCallbacks.onDone();
        } else {
          wrappedCallbacks.onError(
            new Error("The answer stream closed before completing."),
          );
        }
      }
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === "AbortError") {
        // Caller cancelled the stream, not an error.
        return;
      }
      callbacks.onError(
        err instanceof Error ? err : new Error("Stream failed."),
      );
    }
  })();

  return controller;
}

function handleEvent(
  event: string,
  data: string,
  callbacks: StreamCallbacks,
): void {
  switch (event) {
    case "citations": {
      try {
        const citations = JSON.parse(data) as Citation[];
        callbacks.onCitations(citations);
      } catch {
        callbacks.onError(new Error("Failed to parse citations event."));
      }
      break;
    }
    case "token": {
      try {
        const payload = JSON.parse(data) as SSETokenEvent;
        callbacks.onToken(payload.text);
      } catch {
        callbacks.onError(new Error("Failed to parse token event."));
      }
      break;
    }
    case "error": {
      try {
        const payload = JSON.parse(data) as { message?: string };
        callbacks.onError(
          new Error(payload.message || "Streaming error from backend."),
        );
      } catch {
        callbacks.onError(new Error(data || "Streaming error from backend."));
      }
      break;
    }
    case "done": {
      callbacks.onDone();
      break;
    }
    default:
      // Unknown event type, ignore.
      break;
  }
}
