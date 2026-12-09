import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";

export const metadata: Metadata = {
  title: "Terms and Conditions",
  description:
    "Terms and conditions for Code Explainer. Outlines acceptable use, ownership, citations, and service disclaimers.",
  alternates: {
    canonical: "/terms",
  },
};

export default function TermsPage() {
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
              Terms and Conditions
            </h1>
            <p className="mt-2 text-xs text-text-tertiary">
              Last updated: October 15, 2026
            </p>
          </header>

          <div className="mt-8 space-y-8 text-sm leading-relaxed text-text-secondary">
            <section>
              <h2 className="text-base font-semibold text-text-primary">
                1. Acceptance of Terms
              </h2>
              <p className="mt-2">
                By accessing or using Code Explainer, you agree to be bound by
                these Terms and Conditions. If you do not agree, do not use the
                service.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                2. Acceptable Use
              </h2>
              <p className="mt-2">
                You may submit public GitHub repository URLs for indexing and analysis.
                You agree not to:
              </p>
              <ul className="mt-2 list-disc pl-5 space-y-1">
                <li>
                  Submit proprietary or private source code without proper authorization.
                </li>
                <li>
                  Attempt to overwhelm, disrupt, or degrade service operations via automated denial of service attacks.
                </li>
                <li>
                  Use the service to parse or extract confidential credentials, tokens, or private secrets.
                </li>
              </ul>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                3. Intellectual Property and Source Attribution
              </h2>
              <p className="mt-2">
                Repository authors retain all intellectual property rights to their
                original source code. Code Explainer indexes public repositories
                for query retrieval and provides precise citations referencing the
                original file paths and line ranges. You remain responsible for
                complying with the source license of any repository you index.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                4. Disclaimer of Warranties
              </h2>
              <p className="mt-2">
                The service is provided on an &quot;as is&quot; and &quot;as available&quot; basis
                without warranties of any kind. AI-generated explanations and
                code citations are provided for reference only. You should always
                verify critical logic directly against the authoritative source code.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                5. Limitation of Liability
              </h2>
              <p className="mt-2">
                To the fullest extent permitted by applicable law, Code Explainer
                and its maintainers will not be liable for any indirect, incidental,
                or consequential damages arising from the use or inability to use
                the service.
              </p>
            </section>

            <section>
              <h2 className="text-base font-semibold text-text-primary">
                6. Changes to Terms
              </h2>
              <p className="mt-2">
                Terms may be updated periodically to reflect service changes.
                Continued use of the service following modifications constitutes
                acceptance of the revised terms.
              </p>
            </section>
          </div>
        </article>
      </main>
      <Footer />
    </>
  );
}
