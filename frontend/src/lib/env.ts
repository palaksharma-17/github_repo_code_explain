/**
 * Typed access to public environment variables.
 *
 * In Next.js client bundles, environment variables must be accessed
 * statically (process.env.NEXT_PUBLIC_*) so the compiler can inline them.
 */

const rawApiUrl = process.env.NEXT_PUBLIC_API_URL;

if (!rawApiUrl) {
  throw new Error(
    "Missing environment variable: NEXT_PUBLIC_API_URL. " +
      "Copy .env.example to .env.local and fill in the values.",
  );
}

/** Base URL for the FastAPI backend, normalized without a trailing slash. */
export const API_URL: string = rawApiUrl.trim().replace(/\/+$/, "");
