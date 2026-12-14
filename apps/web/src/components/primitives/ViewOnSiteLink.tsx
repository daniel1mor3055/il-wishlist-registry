import { copy } from "@/lib/copy";

/** Opens the shop listing in a new tab. Inspect, not the G4 purchase handoff. */
export function ViewOnSiteLink({
  href,
  chain,
  size = "tiny",
  label,
  testId,
}: {
  href: string;
  chain: string | null;
  size?: "tiny" | "small";
  label?: string;
  testId?: string;
}) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      data-testid={testId}
      className={`inline-flex min-h-11 items-center font-medium text-primary-ink underline decoration-primary-ink/40 underline-offset-4 transition-opacity active:opacity-70 ${
        size === "tiny" ? "text-tiny" : "text-small"
      }`}
    >
      {label ?? copy.editor.viewOnSite(chain)}
    </a>
  );
}
