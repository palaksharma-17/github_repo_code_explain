import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-border px-6 py-6 mt-auto">
      <div className="mx-auto flex max-w-4xl flex-col items-center justify-between gap-4 sm:flex-row">
        <p className="text-sm text-text-tertiary">
          Code Explainer
        </p>
        <nav aria-label="Footer navigation">
          <ul className="flex list-none gap-6 text-sm">
            <li>
              <Link
                href="/privacy"
                className="text-text-tertiary hover:text-text-primary transition-colors duration-150"
              >
                Privacy Policy
              </Link>
            </li>
            <li>
              <Link
                href="/terms"
                className="text-text-tertiary hover:text-text-primary transition-colors duration-150"
              >
                Terms
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </footer>
  );
}
