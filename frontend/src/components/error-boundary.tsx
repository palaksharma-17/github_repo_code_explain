"use client";

import React, { Component, type ErrorInfo, type ReactNode } from "react";
import Link from "next/link";
import { AlertTriangle, RefreshCw } from "lucide-react";

interface Props {
  children: ReactNode;
  fallbackTitle?: string;
  componentName?: string;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public override state: State = {
    hasError: false,
    error: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public override componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    // Log error details for diagnostics
    console.error("ErrorBoundary caught an error:", error, errorInfo);
  }

  private handleRetry = () => {
    this.setState({ hasError: false, error: null });
  };

  public override render() {
    if (this.state.hasError) {
      const title =
        this.props.fallbackTitle ||
        (this.props.componentName
          ? `Error in ${this.props.componentName}`
          : "Component Failed to Load");

      return (
        <div
          role="alert"
          aria-live="assertive"
          className="my-4 rounded-[var(--radius-md)] border border-danger/30 bg-bg-secondary p-5 text-text-primary shadow-xs"
        >
          <div className="flex items-start gap-3">
            <div className="rounded-full bg-danger/10 p-2 text-danger">
              <AlertTriangle size={18} aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1">
              <h3 className="text-sm font-semibold text-text-primary">{title}</h3>
              <p className="mt-1 text-xs text-text-secondary">
                <strong className="font-medium text-text-primary">What happened:</strong> An
                unexpected error occurred while rendering this interface section. The rest of the
                application remains active.
              </p>
              {this.state.error?.message && (
                <p className="mt-1 font-mono text-[11px] text-danger">
                  {this.state.error.message}
                </p>
              )}
              <p className="mt-2 text-xs text-text-secondary">
                <strong className="font-medium text-text-primary">What to do next:</strong> Click
                &apos;Retry&apos; below to reload this section, or navigate back to the home page if the error
                continues.
              </p>

              <div className="mt-4 flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={this.handleRetry}
                  className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] bg-accent px-3 py-1.5 text-xs font-medium text-accent-text transition-colors hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <RefreshCw size={12} aria-hidden="true" />
                  <span>Retry Component</span>
                </button>
                <Link
                  href="/"
                  className="inline-flex items-center rounded-[var(--radius-sm)] border border-border bg-bg-primary px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  Back to Home
                </Link>
              </div>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
