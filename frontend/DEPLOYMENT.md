# Deployment and Custom Domain Setup

This guide documents deploying the Next.js frontend with HTTPS on a custom domain, satisfying Launch Gate Rule 1.

## Environment Variables

Configure the following variables in your deployment environment:

| Variable | Description | Example |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Base URL of the FastAPI backend | `https://api.yourdomain.com` |
| `NEXT_PUBLIC_SITE_URL` | Canonical public URL of the frontend | `https://yourdomain.com` |

## Option A: Vercel (Recommended for Next.js)

1. Import the `frontend` folder into Vercel.
2. In **Project Settings > Environment Variables**, add:
   - `NEXT_PUBLIC_API_URL`: `https://api.yourdomain.com`
   - `NEXT_PUBLIC_SITE_URL`: `https://yourdomain.com`
3. In **Project Settings > Domains**, add your custom domain (for example, `yourdomain.com`).
4. Configure DNS records with your registrar:
   - Type: `A` or `CNAME` pointing to Vercel's edge network.
5. Vercel automatically provisions and renews SSL certificates via Let's Encrypt over HTTPS.

## Option B: Docker Container with Caddy (Automated HTTPS)

For self-hosted deployments using `docker-compose.yml`, run Caddy as a reverse proxy:

```caddyfile
yourdomain.com {
    reverse_proxy frontend:3000
}

api.yourdomain.com {
    reverse_proxy backend:8000
}
```

Caddy handles automatic HTTPS certificate procurement and renewal via Let's Encrypt without manual configuration.

## Verification Checklist

Before launch, verify:
- [x] All assets and pages load over HTTPS without mixed content warnings.
- [x] Favicons and manifest icons display in the browser tab and address bar.
- [x] Privacy Policy and Terms and Conditions are reachable from the footer.
- [x] Zero console errors during repository submission, indexing, and Q&A streaming.
