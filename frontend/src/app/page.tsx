import type { Metadata } from "next";
import Link from "next/link";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";
import { IndexedReposList } from "@/components/indexed-repos-list";
import { RepoForm } from "@/components/repo-form";

export const metadata: Metadata = {
  title: "Code Explainer - Ask questions about any GitHub repository",
  description:
    "Paste a public GitHub repo URL to index and ask plain-language questions with source citations.",
  alternates: {
    canonical: "/",
  },
};

export default function Home() {
  return (
    <>
      <Header />
      <main className="flex flex-1 flex-col">
        {/* Hero */}
        <section className="flex flex-col items-center px-6 pt-24 pb-16 text-center">
          <h1 className="max-w-2xl text-3xl font-bold tracking-tight text-text-primary sm:text-4xl">
            Ask questions about any GitHub repository
          </h1>
          <p className="mt-4 max-w-lg text-base text-text-secondary">
            Paste a public repo URL. The codebase is indexed into searchable
            chunks. Then ask plain-language questions and get answers with
            exact file paths and line numbers.
          </p>
          <div className="mt-8 w-full flex justify-center">
            <RepoForm />
          </div>

          {/* First visit helpful suggestions */}
          <div className="mt-6 flex flex-wrap items-center justify-center gap-2 text-xs text-text-tertiary">
            <span>First time? Try an example repository:</span>
            <Link
              href="/repos/demo-corp/user-service"
              className="rounded-full border border-border bg-bg-secondary px-3 py-1 font-mono text-[11px] text-text-primary transition-colors hover:border-accent-fg/60 hover:text-accent-fg"
            >
              demo-corp/user-service
            </Link>
            <Link
              href="/repos/pallets/flask"
              className="rounded-full border border-border bg-bg-secondary px-3 py-1 font-mono text-[11px] text-text-primary transition-colors hover:border-accent-fg/60 hover:text-accent-fg"
            >
              pallets/flask
            </Link>
            <Link
              href="/repos"
              className="rounded-full border border-border bg-bg-secondary px-3 py-1 text-[11px] text-text-secondary transition-colors hover:border-accent-fg/60 hover:text-accent-fg"
            >
              View Indexed Repos
            </Link>
          </div>
        </section>


        {/* How it works */}
        <section className="border-t border-border px-6 py-16">
          <div className="mx-auto max-w-3xl">
            <h2 className="text-center text-xl font-semibold text-text-primary">
              How it works
            </h2>
            <ol className="mt-10 grid gap-8 sm:grid-cols-3">
              <li className="flex flex-col items-center text-center">
                <span className="flex h-10 w-10 items-center justify-center rounded-[var(--radius-md)] border border-border bg-bg-secondary text-sm font-semibold text-text-primary">
                  1
                </span>
                <h3 className="mt-4 text-sm font-semibold text-text-primary">
                  Submit a repository
                </h3>
                <p className="mt-2 text-sm text-text-secondary">
                  Enter any public GitHub URL or an owner/repo shorthand.
                  The backend fetches files, chunks the code, and indexes them.
                </p>
              </li>
              <li className="flex flex-col items-center text-center">
                <span className="flex h-10 w-10 items-center justify-center rounded-[var(--radius-md)] border border-border bg-bg-secondary text-sm font-semibold text-text-primary">
                  2
                </span>
                <h3 className="mt-4 text-sm font-semibold text-text-primary">
                  Explore the overview
                </h3>
                <p className="mt-2 text-sm text-text-secondary">
                  Get a structured breakdown covering summary, tech stack,
                  architecture, folder structure, how to run it, and key modules.
                </p>
              </li>
              <li className="flex flex-col items-center text-center">
                <span className="flex h-10 w-10 items-center justify-center rounded-[var(--radius-md)] border border-border bg-bg-secondary text-sm font-semibold text-text-primary">
                  3
                </span>
                <h3 className="mt-4 text-sm font-semibold text-text-primary">
                  Chat with citations
                </h3>
                <p className="mt-2 text-sm text-text-secondary">
                  Ask follow-up questions in plain language. Answers are grounded
                  in retrieved code chunks with clickable line-level citations.
                </p>
              </li>
            </ol>
          </div>
        </section>

        {/* Live indexed repositories directory (placed below fold for zero CLS on hero) */}
        <section className="border-t border-border px-6 py-12">
          <div className="mx-auto max-w-3xl">
            <IndexedReposList />
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
