"use client";

import { useEffect } from "react";
import Link from "next/link";
import { AlertOctagon, Home, RotateCcw } from "lucide-react";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";

interface ErrorPageProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function ErrorPage({ error, reset }: ErrorPageProps) {
  useEffect(() => {
    // Log unexpected runtime exception for debugging
    console.error("Application runtime error:", error);
  }, [error]);

  return (
    <>
      <Header />
      <main className="flex flex-1 flex-col items-center justify-center px-6 py-20 text-center">
        <div className="mx-auto max-w-lg">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-danger/30 bg-danger/10 text-danger">
            <AlertOctagon size={28} aria-hidden="true" />
          </div>

          <h1 className="mt-5 text-2xl font-bold tracking-tight text-text-primary sm:text-3xl">
            Application Error (500)
          </h1>

          <div className="mt-4 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-5 text-left text-xs leading-relaxed">
            <p className="text-text-secondary">
              <strong className="font-semibold text-text-primary">What happened:</strong> An
              unexpected system error occurred while generating this page or communicating with the
              server.
            </p>
            {error.message && (
              <p className="mt-2 font-mono text-[11px] text-danger">
                Error details: {error.message}
              </p>
            )}
            <p className="mt-2 text-text-secondary">
              <strong className="font-semibold text-text-primary">What to do next:</strong> Click
              &apos;Try Again&apos; to re-attempt loading this view. If the problem persists, return to the home
              page or check your network connection.
            </p>
          </div>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <button
              type="button"
              onClick={() => reset()}
              className="inline-flex items-center gap-2 rounded-[var(--radius-md)] bg-accent px-4 py-2 text-xs font-medium text-accent-text transition-colors duration-150 hover:bg-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <RotateCcw size={14} aria-hidden="true" />
              <span>Try Again</span>
            </button>
            <Link
              href="/"
              className="inline-flex items-center gap-2 rounded-[var(--radius-md)] border border-border bg-bg-primary px-4 py-2 text-xs font-medium text-text-secondary transition-colors duration-150 hover:bg-bg-tertiary hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <Home size={14} aria-hidden="true" />
              <span>Return to Home</span>
            </Link>
          </div>
        </div>
      </main>
      <Footer />
    </>
  );
}
