import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description:
    "Privacy policy for Code Explainer. Explains how repository data, search queries, and vector embeddings are processed.",
  alternates: {
    canonical: "/privacy",
  },
};

export default function PrivacyPage() {
  return (
    <>
      <Header />
      <main className="flex flex-1 flex-col">
        <article className="mx-auto w-full max-w-3xl px-6 py-12">
          <div className="mb-8">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 text-xs text-text-secondary transition-colors duration-150 hover:text-text-primary"
            >
              <ArrowLeft size={14} aria-hidden="true" />
              <span>Back to Home</span>
            </Link>
          </div>

          <header className="border-b border-border pb-6">
            <h1 className="text-3xl font-bold tracking-tight text-text-primary">
              Privacy Policy
            </h1>
            <p className="mt-2 text-xs text-text-tertiary">
              Last updated: October 15, 2026
            </p>
          </header>

          <div className="mt-8 space-y-8 text-sm leading-relaxed text-text-secondary">
            <section>
              <h2 className="text-base font-semibold text-text-primary">
                1. Overview
              </h2>
              <p className="mt-2">
                Code Explainer processes public GitHub repositories to provide
                source-grounded answers to technical questions. This policy
                outlines what data is collected, how it is stored, and how you
                can remove it.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                2. Information Processed
              </h2>
              <p className="mt-2">
                When using the service, the following data is processed:
              </p>
              <ul className="mt-2 list-disc pl-5 space-y-1">
                <li>
                  <strong className="text-text-primary">Repository URLs:</strong> The
                  public GitHub URL or owner/repo identifier submitted for indexing.
                </li>
                <li>
                  <strong className="text-text-primary">Public Source Files:</strong> Code
                  files fetched from public GitHub branches for text chunking and vector embedding.
                </li>
                <li>
                  <strong className="text-text-primary">Questions:</strong> Natural-language
                  queries submitted through the interface.
                </li>
              </ul>
              <p className="mt-2">
                The service does not require account creation, and it does not
                collect personal identity records, email addresses, or payment data.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                3. How Data Is Used
              </h2>
              <p className="mt-2">
                Submitted repositories are split into text chunks and converted
                into vector embeddings stored in a local vector database. When a
                user asks a question, semantic similarity search retrieves the
                most relevant code chunks. Those chunks are sent to Anthropic Claude
                APIs solely to synthesize technical explanations with source citations.
              </p>
              <p className="mt-2">
                Repository content is not used to train proprietary foundational models.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                4. Data Retention and Deletion
              </h2>
              <p className="mt-2">
                Repository indexes and chunk embeddings remain in the vector database
                until deleted. You can delete an indexed repository at any time by
                using the &quot;Delete Index&quot; button on the repository status page.
                Deletion immediately purges all associated chunk vectors and tracking
                records from the vector store.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                5. Third-Party Services
              </h2>
              <p className="mt-2">
                The application interfaces with:
              </p>
              <ul className="mt-2 list-disc pl-5 space-y-1">
                <li>
                  <strong className="text-text-primary">GitHub:</strong> To fetch public repository files via Git or GitHub APIs.
                </li>
                <li>
                  <strong className="text-text-primary">Anthropic:</strong> To process retrieved context and stream answers.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                6. Contact
              </h2>
              <p className="mt-2">
                For questions regarding data processing or privacy requests, please
                open an issue on the project repository.
              </p>
            </section>
          </div>
        </article>
      </main>
      <Footer />
    </>
  );
}
