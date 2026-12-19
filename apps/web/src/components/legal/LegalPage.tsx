import { GuestBrandBar, GuestFooter } from "@/components/registry/RegistryShell";
import { ThemeScope } from "@/components/ui/ThemeScope";
import { copy } from "@/lib/copy";
import { legalDocuments } from "@/lib/legal";

export function LegalPage({ page }: { page: keyof typeof legalDocuments }) {
  const { title, contact, sections } = legalDocuments[page];
  return (
    <ThemeScope
      theme="unset"
      className="flex min-h-dvh flex-col bg-paper font-rubik text-charcoal antialiased"
    >
      <GuestBrandBar />
      <main className="mx-auto w-full max-w-[640px] flex-1 px-5 pb-16 pt-8 text-copy leading-relaxed lg:pt-14">
        <h1 className="text-[30px] font-medium leading-tight text-graphite lg:text-[40px]">
          {title}
        </h1>
        <p className="mt-4 text-lead">{copy.privacy.operator}</p>
        <p className="mt-2">{contact}</p>
        <a
          href={`mailto:${copy.privacy.email}`}
          dir="ltr"
          className="focus-ring inline-block min-h-11 max-w-full py-2 font-medium text-brand-link underline underline-offset-4 [overflow-wrap:anywhere] hover:text-brand-deep"
        >
          {copy.privacy.email}
        </a>
        {sections.map(({ heading, paragraphs }) => (
          <section key={heading} className="mt-8 space-y-3">
            <h2 className="text-title font-medium text-graphite">{heading}</h2>
            {paragraphs.map((paragraph) => (
              <p key={paragraph}>{paragraph}</p>
            ))}
          </section>
        ))}
      </main>
      <GuestFooter curve={false} currentPage={page} />
    </ThemeScope>
  );
}
