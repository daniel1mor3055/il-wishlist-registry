import Link from "next/link";
import { redirect } from "next/navigation";
import { Hero, HowItWorks } from "@/components/registry/Hero";
import { RegistryClient } from "@/components/registry/RegistryClient";
import {
  ClosedRegistrySummary,
  GuestBrandBar,
  GuestFooter,
} from "@/components/registry/RegistryShell";
import { Icon } from "@/components/ui/Sprite";
import { ThemeScope } from "@/components/ui/ThemeScope";
import { copy } from "@/lib/copy";
import { getOwnerRegistry } from "@/lib/owner";
import { ownerToPublicRegistry } from "@/lib/preview";
import { themeFromGender } from "@/lib/theme";

export const metadata = {
  title: copy.editor.preview.banner,
  robots: { index: false, follow: false },
};

export default async function PreviewPage() {
  const state = await getOwnerRegistry();
  if (!state.signedIn) redirect("/editor/enter");
  if (!state.registry) redirect("/editor/new");

  const registry = ownerToPublicRegistry(state.registry);
  const closed = registry.lifecycle === "closed";

  return (
    <ThemeScope
      theme={themeFromGender(state.registry.babyGender)}
      className="flex min-h-dvh flex-col bg-paper font-rubik text-charcoal antialiased"
    >
      <header className="sticky top-0 z-50 bg-brand-deep text-paper shadow-lift-sm">
        <div className="mx-auto flex h-14 max-w-[1392px] items-center gap-3 px-3 lg:h-16 lg:gap-5 lg:px-12">
          <Link
            href="/editor"
            className="press inline-flex h-10 shrink-0 items-center gap-1 rounded-pill bg-paper pe-4 ps-2 text-fine font-medium text-brand-deep shadow-lift-xs outline-none hover:bg-brand-softer focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-paper motion-safe:transition-colors lg:h-11 lg:pe-5 lg:ps-3 lg:text-copy"
          >
            <Icon name="ic-chev-start" className="size-5" />
            {copy.editor.preview.back}
          </Link>
          <div className="flex min-w-0 items-center gap-2">
            <Icon name="ic-eye" className="size-5 shrink-0 opacity-80 lg:size-[22px]" />
            <h1 className="min-w-0 truncate text-fine font-medium lg:text-copy">
              {copy.editor.preview.banner}
            </h1>
          </div>
        </div>
      </header>

      {closed ? (
        <ClosedRegistrySummary registry={registry} />
      ) : (
        <main className="flex flex-1 flex-col">
          <GuestBrandBar />
          <Hero registry={registry} titleAs="p" owner />
          <HowItWorks intoFilter={registry.items.length > 0} />
          <RegistryClient registry={registry} preview />
          <GuestFooter />
        </main>
      )}
    </ThemeScope>
  );
}
