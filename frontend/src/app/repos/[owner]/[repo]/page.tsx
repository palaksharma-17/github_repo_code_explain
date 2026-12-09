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
            <div className="flex flex-1 items-center justify-center p-12">
              <span className="text-xs text-text-secondary">
                Loading repository...
              </span>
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
