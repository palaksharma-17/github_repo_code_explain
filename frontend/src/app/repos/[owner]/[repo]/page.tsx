import { Suspense } from "react";
import type { Metadata } from "next";
import { Header } from "@/components/header";
import { Footer } from "@/components/footer";
import { RepoClient } from "./repo-client";

interface PageProps {
  params: Promise<{
    owner: string;
    repo: string;
  }>;
}

export async function generateStaticParams() {
  return [
    { owner: "demo-corp", repo: "user-service" },
  ];
}

export async function generateMetadata({
  params,
}: PageProps): Promise<Metadata> {
  const { owner, repo } = await params;
  const path = `/repos/${owner}/${repo}`;
  return {
    title: `${owner}/${repo}`,
    description: `Inspect code and ask questions about the ${owner}/${repo} repository with line-level source citations.`,
    alternates: {
      canonical: path,
    },
    openGraph: {
      title: `${owner}/${repo} | Code Explainer`,
      description: `Inspect code and ask questions about ${owner}/${repo} with line-level source citations.`,
      url: path,
    },
    twitter: {
      card: "summary_large_image",
      title: `${owner}/${repo} | Code Explainer`,
      description: `Inspect code and ask questions about ${owner}/${repo} with line-level source citations.`,
    },
  };
}

async function RepoContent({
  params,
}: {
  params: Promise<{ owner: string; repo: string }>;
}) {
  const { owner, repo } = await params;
  return <RepoClient owner={owner} repo={repo} />;
}

export default function RepoPage({ params }: PageProps) {
  return (
    <>
      <Header />
      <main className="flex flex-1 flex-col">
        <Suspense
          fallback={
            <div className="mx-auto w-full max-w-4xl px-6 py-8">
              <div className="mb-6 h-4 w-24 rounded bg-bg-tertiary" />
              <div className="min-h-[980px] space-y-6">
                <div className="rounded-[var(--radius-md)] border border-border bg-bg-secondary p-5">
                  <div className="h-7 w-56 animate-pulse rounded bg-bg-tertiary" />
                  <div className="mt-2 h-4 w-72 animate-pulse rounded bg-bg-tertiary" />
                </div>
                <div className="min-h-[540px] rounded-[var(--radius-md)] border border-border bg-bg-primary p-6">
                  <span className="text-xs text-text-secondary">
                    Loading repository details...
                  </span>
                </div>
              </div>
            </div>
          }
        >
          <RepoContent params={params} />
        </Suspense>
      </main>
      <Footer />
    </>
  );
}
