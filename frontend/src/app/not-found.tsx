import Link from "next/link";
import { ArrowLeft, FileQuestion, Home } from "lucide-react";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";

export default function NotFound() {
  return (
    <>
      <Header />
      <main className="flex flex-1 flex-col items-center justify-center px-6 py-20 text-center">
        <div className="mx-auto max-w-md">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-border bg-bg-secondary text-text-tertiary">
            <FileQuestion size={28} aria-hidden="true" />
          </div>

          <h1 className="mt-5 text-2xl font-bold tracking-tight text-text-primary sm:text-3xl">
            Page Not Found (404)
          </h1>

          <div className="mt-4 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4 text-left text-xs leading-relaxed">
            <p className="text-text-secondary">
              <strong className="font-semibold text-text-primary">What happened:</strong> The page or
              repository path you requested does not exist on this server, or the URL may have been
              mistyped.
            </p>
            <p className="mt-2 text-text-secondary">
              <strong className="font-semibold text-text-primary">What to do next:</strong> Verify that
              the URL in your address bar is spelled correctly, or return to the home page to search
              for and index a public GitHub repository.
            </p>
          </div>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/"
              className="inline-flex items-center gap-2 rounded-[var(--radius-md)] bg-accent px-4 py-2 text-xs font-medium text-accent-text transition-colors duration-150 hover:bg-accent-hover"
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
