# Frontend Deployment Guide

For the full-stack deployment guide covering **Vercel**, **Render**, **Fly.io**, and **Docker Compose + Reverse Proxy**, see [../DEPLOYMENT.md](../DEPLOYMENT.md).

## Environment Variables

Configure the following build/runtime variables (note `NEXT_PUBLIC_*` variables are baked at build time in Next.js):

| Variable | Description | Example |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Public HTTPS base URL of the FastAPI backend (trailing slashes automatically normalized) | `https://api.yourdomain.com` |
| `NEXT_PUBLIC_SITE_URL` | Canonical public URL of the frontend | `https://yourdomain.com` |

## Vercel Setup ([vercel.json](vercel.json))

1. Import this repository in Vercel with **Root Directory** set to `frontend`.
2. Add `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_SITE_URL` under **Project Settings -> Environment Variables**.
3. Ensure the backend `ALLOWED_ORIGINS` includes your Vercel domain (`https://your-app.vercel.app`).
4. `vercel.json` sets `framework: "nextjs"` and production HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

## Standalone Docker Build ([Dockerfile](Dockerfile))

`next.config.ts` uses `output: "standalone"` with `poweredByHeader: false` so the `node:22-alpine` runtime stage runs `node server.js` as non-root `nextjs` (`uid 1001`) with a built-in HTTP healthcheck.
