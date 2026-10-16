import { Header } from "@/components/header";
import { Footer } from "@/components/footer";
import { RepoForm } from "@/components/repo-form";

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
            <a
              href="/repos/demo-corp/user-service"
              className="rounded-full border border-border bg-bg-secondary px-3 py-1 font-mono text-[11px] text-text-primary transition-colors hover:border-accent/50 hover:text-accent"
            >
              demo-corp/user-service
            </a>
            <a
              href="/repos/pallets/flask"
              className="rounded-full border border-border bg-bg-secondary px-3 py-1 font-mono text-[11px] text-text-primary transition-colors hover:border-accent/50 hover:text-accent"
            >
              pallets/flask
            </a>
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
                  The backend clones the repo and splits it into chunks.
                </p>
              </li>
              <li className="flex flex-col items-center text-center">
                <span className="flex h-10 w-10 items-center justify-center rounded-[var(--radius-md)] border border-border bg-bg-secondary text-sm font-semibold text-text-primary">
                  2
                </span>
                <h3 className="mt-4 text-sm font-semibold text-text-primary">
                  Wait for indexing
                </h3>
                <p className="mt-2 text-sm text-text-secondary">
                  Each chunk is embedded into a vector store. You can
                  track progress in real time on the status page.
                </p>
              </li>
              <li className="flex flex-col items-center text-center">
                <span className="flex h-10 w-10 items-center justify-center rounded-[var(--radius-md)] border border-border bg-bg-secondary text-sm font-semibold text-text-primary">
                  3
                </span>
                <h3 className="mt-4 text-sm font-semibold text-text-primary">
                  Ask questions
                </h3>
                <p className="mt-2 text-sm text-text-secondary">
                  Type a question in plain language. The answer is generated
                  from retrieved code and includes cited file paths with line
                  ranges.
                </p>
              </li>
            </ol>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
