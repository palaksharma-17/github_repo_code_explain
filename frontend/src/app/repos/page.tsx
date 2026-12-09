import type { Metadata } from "next";
import Link from "next/link";
import { GitFork } from "lucide-react";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";
import { IndexedReposList } from "@/components/indexed-repos-list";
import { RepoForm } from "@/components/repo-form";

export const metadata: Metadata = {
  title: "Repository Directory",
  description:
    "Explore indexed GitHub repositories or enter a new repository URL to analyze.",
  alternates: {
    canonical: "/repos",
  },
};

export default function ReposIndexPage() {
  return (
    <>
      <Header />
      <main className="flex flex-1 flex-col items-center justify-center px-6 py-16 text-center">
        <div className="mx-auto max-w-lg">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-border bg-bg-secondary text-text-tertiary">
            <GitFork size={28} aria-hidden="true" />
          </div>

          <h1 className="mt-5 text-2xl font-bold tracking-tight text-text-primary sm:text-3xl">
            Repository Directory
          </h1>

          <div className="mt-4 rounded-[var(--radius-md)] border border-border bg-bg-secondary p-4 text-left text-xs leading-relaxed">
            <p className="text-text-secondary">
              <strong className="font-semibold text-text-primary">What happened:</strong> You reached
              the repository section without specifying a target GitHub repository in the address.
            </p>
            <p className="mt-2 text-text-secondary">
              <strong className="font-semibold text-text-primary">What to do next:</strong> Enter any
              public GitHub repository URL below, or click an example repository to start exploring.
            </p>
          </div>

          <div className="mt-6 flex justify-center">
            <RepoForm />
          </div>

          <IndexedReposList />

          <div className="mt-6 text-xs text-text-tertiary">
            <span>Examples: </span>
            <Link
              href="/repos/pallets/flask"
              className="text-accent underline underline-offset-2 hover:text-accent-hover"
            >
              pallets/flask
            </Link>
            <span className="mx-2">•</span>
            <Link
              href="/repos/demo-corp/user-service"
              className="text-accent underline underline-offset-2 hover:text-accent-hover"
            >
              demo-corp/user-service
            </Link>
          </div>
        </div>
      </main>
      <Footer />
    </>
  );
}
