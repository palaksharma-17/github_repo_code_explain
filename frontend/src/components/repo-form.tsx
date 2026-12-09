"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { AlertCircle, ArrowRight, Loader2, RefreshCw } from "lucide-react";
import { submitRepo } from "@/lib/api";
import { type AppErrorInfo, categorizeError } from "@/lib/error-utils";

export function RepoForm() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [errorInfo, setErrorInfo] = useState<AppErrorInfo | null>(null);
  const [loading, setLoading] = useState(false);

  function validateUrl(input: string): string | null {
    const trimmed = input.trim();
    if (!trimmed) {
      return "The repository URL field is empty. Please enter a public GitHub repository link (e.g. 'https://github.com/owner/repo') or shorthand 'owner/repo'.";
    }

    if (/\s/.test(trimmed)) {
      return "Repository URLs cannot contain spaces. Use 'https://github.com/owner/repo' or 'owner/repo'.";
    }

    if (trimmed.includes("://")) {
      try {
        const parsed = new URL(trimmed);
        if (
          parsed.hostname !== "github.com" &&
          parsed.hostname !== "www.github.com"
        ) {
          return `Unsupported host '${parsed.hostname}'. Only github.com repository URLs are supported.`;
        }
        const segments = parsed.pathname.split("/").filter(Boolean);
        if (segments.length < 2) {
          return "The GitHub URL is missing the repository name. Use 'https://github.com/owner/repo'.";
        }
        return null;
      } catch {
        return "Malformed repository URL. Use 'https://github.com/owner/repo' or 'owner/repo'.";
      }
    }

    const parts = trimmed.replace(/^\/+|\/+$/g, "").split("/");
    if (parts.length !== 2 || !parts[0] || !parts[1]) {
      return "Enter either a full GitHub URL ('https://github.com/owner/repo') or exact 'owner/repo' shorthand.";
    }

    return null;
  }

  async function handleSubmit(e?: React.FormEvent) {
    if (e) e.preventDefault();
    setErrorInfo(null);

    const validationMsg = validateUrl(url);
    if (validationMsg) {
      setErrorInfo({
        title: "Invalid Repository URL",
        whatHappened: validationMsg,
        whatToDoNext:
          "Provide a valid public GitHub URL such as 'https://github.com/pallets/flask' or 'owner/repo'.",
        retryable: false,
      });
      return;
    }

    setLoading(true);
    try {
      const res = await submitRepo({ url: url.trim() });
      router.push(`/repos/${res.repo_id}`);
    } catch (err) {
      const info = categorizeError(
        err,
        "Verify that the repository URL is spelled correctly and that the backend server is running."
      );
      setErrorInfo(info);
      setLoading(false);
    }
  }

  return (
    <div className="w-full max-w-xl">
      <form onSubmit={handleSubmit}>
        <div className="flex flex-col gap-3 sm:flex-row">
          <label htmlFor="repo-url" className="sr-only">
            GitHub repository URL
          </label>
          <input
            id="repo-url"
            type="text"
            value={url}
            onChange={(e) => {
              setUrl(e.target.value);
              if (errorInfo) setErrorInfo(null);
            }}
            placeholder="https://github.com/owner/repo, .../tree/branch, or owner/repo"
            disabled={loading}
            autoComplete="url"
            aria-invalid={errorInfo !== null}
            aria-describedby={errorInfo ? "repo-form-error" : undefined}
            className={`flex-1 rounded-[var(--radius-md)] border bg-bg-primary px-4 py-2.5 text-sm text-text-primary placeholder:text-text-tertiary transition-colors duration-150 focus:border-accent disabled:opacity-60 ${
              errorInfo ? "border-danger focus:border-danger" : "border-border hover:border-border-strong"
            }`}
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-[var(--radius-md)] bg-accent px-5 py-2.5 text-sm font-medium text-accent-text transition-colors duration-150 hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-bg-tertiary disabled:text-text-tertiary disabled:border disabled:border-border focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {loading ? (
              <>
                <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                <span>Indexing Repository...</span>
              </>
            ) : (
              <>
                <span>Index Repository</span>
                <ArrowRight size={16} aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </form>

      {/* Loading status text (No spinner without text) */}
      {loading && (
        <div className="mt-3 flex items-center justify-center gap-2 text-xs text-text-secondary" aria-live="polite">
          <Loader2 size={14} className="animate-spin text-accent" aria-hidden="true" />
          <span>Connecting to backend and fetching repository structure...</span>
        </div>
      )}

      {/* Comprehensive error banner with What Happened & What To Do Next */}
      {errorInfo && !loading && (
        <div
          id="repo-form-error"
          role="alert"
          aria-live="assertive"
          className="mt-4 rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-4 text-left text-xs text-text-primary shadow-xs"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle size={16} className="shrink-0 text-danger mt-0.5" aria-hidden="true" />
            <div className="flex-1 min-w-0">
              <h4 className="font-semibold text-text-primary">{errorInfo.title}</h4>
              <p className="mt-1 text-text-secondary">
                <strong className="font-medium text-text-primary">What happened:</strong>{" "}
                {errorInfo.whatHappened}
              </p>
              <p className="mt-1.5 text-text-secondary">
                <strong className="font-medium text-text-primary">What to do next:</strong>{" "}
                {errorInfo.whatToDoNext}
              </p>

              {errorInfo.retryable && (
                <div className="mt-3">
                  <button
                    type="button"
                    onClick={() => handleSubmit()}
                    className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] bg-accent px-3 py-1.5 text-xs font-medium text-accent-text transition-colors hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    <RefreshCw size={12} aria-hidden="true" />
                    <span>Try Again</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
