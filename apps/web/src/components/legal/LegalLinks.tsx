import Link from "next/link";
import { copy } from "@/lib/copy";

const links = [
  { page: "privacy", label: copy.privacy.title },
  { page: "terms", label: copy.privacy.termsTitle },
] as const;

export function LegalLinks({
  current,
  footer = false,
}: {
  current?: "privacy" | "terms";
  footer?: boolean;
}) {
  return (
    <nav
      aria-label={copy.privacy.navigation}
      className={`flex flex-wrap justify-center gap-x-2 ${footer ? "mt-2" : "mt-6"}`}
    >
      {links
        .filter(({ page }) => page !== current)
        .map(({ page, label }) => (
          <Link
            key={page}
            href={`/${page}`}
            data-testid={`${page}-link`}
            className={`inline-flex min-h-11 items-center rounded-pill px-2 text-fine underline ${
              footer
                ? "text-paper outline-none focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-paper"
                : "focus-ring text-slate hover:text-graphite"
            }`}
          >
            {label}
          </Link>
        ))}
    </nav>
  );
}
