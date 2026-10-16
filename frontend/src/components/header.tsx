import Link from "next/link";

export function Header() {
  return (
    <header className="border-b border-border px-6 py-4">
      <div className="mx-auto flex max-w-4xl items-center justify-between">
        <Link
          href="/"
          className="text-lg font-semibold text-text-primary no-underline"
        >
          Code Explainer
        </Link>
        <nav aria-label="Main navigation">
          <ul className="flex list-none gap-6 text-sm">
            <li>
              <Link
                href="/privacy"
                className="text-text-secondary hover:text-text-primary transition-colors duration-150"
              >
                Privacy
              </Link>
            </li>
            <li>
              <Link
                href="/terms"
                className="text-text-secondary hover:text-text-primary transition-colors duration-150"
              >
                Terms
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </header>
  );
}
