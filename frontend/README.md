# GitHub Code Repo Explainer — Frontend

Next.js 16 (App Router, `output: "standalone"`), React 19, Tailwind CSS v4 web client for repository indexing, architectural exploration, Mermaid code diagrams, Markdown export, and commit-cited streaming Q&A.

## Project Structure

```text
frontend/
├── public/                 # Static favicons, PWA manifest, and icons
├── src/
│   ├── app/                # App Router pages (/, /repos, /repos/[owner]/[repo], /privacy, /terms)
│   ├── components/         # Interactive UI (RepoForm, FolderTree, RepoExplanation, QASection, Drawers)
│   └── lib/                # API client, SSE parser, Markdown exporter, GitHub permalink builder
├── .env.example            # Frontend public environment variable template
├── Dockerfile              # Non-root Next.js standalone production image
├── vercel.json             # Vercel framework & security header config
└── next.config.ts          # Next.js build settings (standalone output)
```

## Local Development

```bash
cp .env.example .env.local   # Set NEXT_PUBLIC_API_URL=http://localhost:8000
npm ci
npm run dev
```

Open `http://localhost:3000`.

## Checks & Production Build

```bash
npm run test        # Vitest + React Testing Library
npm run typecheck   # TypeScript strict check
npm run lint        # ESLint
npm run build       # Production standalone build (.next/standalone)
```

For production hosting on Vercel or Docker, see [../DEPLOYMENT.md](../DEPLOYMENT.md).
