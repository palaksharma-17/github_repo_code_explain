"use client";

import { AlertOctagon, RotateCcw } from "lucide-react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col items-center justify-center bg-[#0f0f0f] px-6 text-[#e5e5e5]">
        <div className="mx-auto max-w-md text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-red-500/30 bg-red-500/10 text-red-400">
            <AlertOctagon size={28} aria-hidden="true" />
          </div>

          <h1 className="mt-5 text-2xl font-bold tracking-tight sm:text-3xl">
            Critical Application Error
          </h1>

          <div className="mt-4 rounded-md border border-[#2a2a2a] bg-[#171717] p-5 text-left text-xs leading-relaxed text-[#a3a3a3]">
            <p>
              <strong className="font-semibold text-[#e5e5e5]">What happened:</strong> The root
              application layout encountered an unhandled exception.
            </p>
            {error.message && (
              <p className="mt-2 font-mono text-[11px] text-red-400">
                {error.message}
              </p>
            )}
            <p className="mt-2">
              <strong className="font-semibold text-[#e5e5e5]">What to do next:</strong> Click
              &apos;Reload Application&apos; below to reinitialize the app. If the error continues, check server
              connectivity or refresh your browser.
            </p>
          </div>

          <div className="mt-6 flex justify-center">
            <button
              type="button"
              onClick={() => reset()}
              className="inline-flex items-center gap-2 rounded-md bg-[#3b82f6] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[#2563eb]"
            >
              <RotateCcw size={14} aria-hidden="true" />
              <span>Reload Application</span>
            </button>
          </div>
        </div>
      </body>
    </html>
  );
}
