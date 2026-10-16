/**
 * Centralized error categorization and user messaging utility.
 *
 * Ensures every error condition clearly explains:
 * 1. What happened
 * 2. What to do next
 * in plain, accessible language.
 */

export interface AppErrorInfo {
  title: string;
  whatHappened: string;
  whatToDoNext: string;
  retryable: boolean;
  status?: number;
}

export function categorizeError(error: unknown, fallbackAction?: string): AppErrorInfo {
  if (!error) {
    return {
      title: "Unknown Issue",
      whatHappened: "An unspecified error occurred.",
      whatToDoNext: fallbackAction || "Refresh the page or return to the home page.",
      retryable: true,
    };
  }

  const rawMsg =
    error instanceof Error
      ? error.message
      : typeof error === "string"
        ? error
        : JSON.stringify(error);
  const msg = rawMsg.toLowerCase();

  // 1. Backend service down / network disconnection
  if (
    msg.includes("failed to fetch") ||
    msg.includes("networkerror") ||
    msg.includes("connection refused") ||
    msg.includes("could not reach the server") ||
    msg.includes("err_connection_refused") ||
    msg.includes("network request failed")
  ) {
    return {
      title: "Backend Service Unavailable",
      whatHappened:
        "The frontend could not connect to the Code Explainer backend API server.",
      whatToDoNext:
        "Check that the backend server is running (port 8000) and that your internet connection is active, then click 'Retry Connection'.",
      retryable: true,
    };
  }

  // 2. Rate limit exceeded (429 or GitHub 403 rate limit)
  if (
    msg.includes("rate limit") ||
    msg.includes("too many requests") ||
    msg.includes("429") ||
    msg.includes("rate_limit_exceeded")
  ) {
    return {
      title: "Rate Limit Exceeded",
      whatHappened:
        "Too many requests have been sent to the server or GitHub API in a short timeframe.",
      whatToDoNext:
        "Please wait 60 seconds before making another request, or configure a personal GitHub access token in the backend environment to unlock higher limits.",
      retryable: true,
    };
  }

  // 3. Repository too large
  if (
    msg.includes("too large") ||
    msg.includes("exceeds") ||
    (msg.includes("limit") && (msg.includes("file") || msg.includes("500") || msg.includes("200000")))
  ) {
    return {
      title: "Repository Exceeds Size Limits",
      whatHappened:
        "This repository exceeds our maximum ingestion limit of 500 files or contains individual files larger than 200 KB.",
      whatToDoNext:
        "Choose a smaller repository, index a specific branch or sub-package, or fork the repository and keep only the core source directory.",
      retryable: false,
    };
  }

  // 4. Private or missing repository (404)
  if (
    msg.includes("not found") ||
    msg.includes("private") ||
    msg.includes("404") ||
    msg.includes("has not been submitted")
  ) {
    return {
      title: "Repository Not Found or Inaccessible",
      whatHappened:
        "We could not locate this repository on GitHub. It may be private, deleted, or mistyped.",
      whatToDoNext:
        "Check the spelling of the owner and repository name, confirm that the repository is public on GitHub, and verify that your GitHub access token has repository read permissions.",
      retryable: true,
    };
  }

  // 5. Invalid URL format (400)
  if (
    msg.includes("invalid") ||
    msg.includes("format") ||
    msg.includes("malformed") ||
    msg.includes("url")
  ) {
    return {
      title: "Invalid Repository URL",
      whatHappened:
        "The URL or format entered is not a recognized public GitHub repository address.",
      whatToDoNext:
        "Enter a full public GitHub repository URL (e.g. 'https://github.com/owner/repo') or shorthand format 'owner/repo'.",
      retryable: false,
    };
  }

  // 6. Slow network / timeout
  if (
    msg.includes("timeout") ||
    msg.includes("timed out") ||
    msg.includes("slow") ||
    msg.includes("aborted")
  ) {
    return {
      title: "Connection Timed Out",
      whatHappened:
        "The network request took longer than expected to complete due to high latency or a slow connection.",
      whatToDoNext:
        "Check your network speed and click 'Try Again'. Initial repository ingestion can take 10 to 30 seconds for larger codebases.",
      retryable: true,
    };
  }

  // Default fallback
  return {
    title: "Request Could Not Be Completed",
    whatHappened: rawMsg || "An unexpected error occurred while processing your request.",
    whatToDoNext:
      fallbackAction ||
      "Click 'Try Again' or refresh the page. If the issue persists, return to the home page.",
    retryable: true,
  };
}
