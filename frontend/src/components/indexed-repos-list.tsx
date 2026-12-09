"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, FolderGit2 } from "lucide-react";
import { listRepos } from "@/lib/api";
import type { RepoListItem } from "@/lib/types";

export function IndexedReposList() {
  const [repos, setRepos] = useState<RepoListItem[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let active = true;
    listRepos()
      .then((res) => {
        if (!active) return;
        setRepos(res.repos);
      })
      .catch(() => {
        // Backend offline or unavailable; fail quietly in directory list
      })
      .finally(() => {
        if (active) setLoaded(true);
      });
    return () => {
      active = false;
    };
  }, []);

  if (!loaded || repos.length === 0) return null;

  return (
    <section
      aria-label="Indexed repositories"
      className="mt-8 w-full text-left"
    >
      <h2 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">
        Indexed Repositories ({repos.length})
      </h2>
      <ul className="mt-2.5 grid gap-2 sm:grid-cols-2 list-none">
        {repos.map((item) => (
          <li key={item.repo_id}>
            <Link
              href={`/repos/${item.repo_id}`}
              className="flex items-center justify-between gap-3 rounded-[var(--radius-md)] border border-border bg-bg-secondary px-3.5 py-2.5 text-xs transition-colors hover:border-accent hover:bg-bg-tertiary"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 font-mono font-medium text-text-primary">
                  <FolderGit2
                    size={13}
                    className="shrink-0 text-accent"
                    aria-hidden="true"
                  />
                  <span className="truncate">{item.repo_id}</span>
                </div>
                <div className="mt-0.5 text-[11px] text-text-secondary">
                  {item.files_indexed > 0 ? `${item.files_indexed} files • ` : ""}
                  {item.chunks_indexed} chunks
                  {item.commit_sha ? ` • ${item.commit_sha.slice(0, 7)}` : ""}
                  {item.truncated ? " • truncated" : ""}
                </div>
              </div>
              <ArrowRight
                size={14}
                className="shrink-0 text-text-secondary"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
