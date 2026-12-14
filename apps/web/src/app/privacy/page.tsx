import { GuestBrandBar, GuestFooter } from "@/components/registry/RegistryShell";
import { ThemeScope } from "@/components/ui/ThemeScope";
import { copy } from "@/lib/copy";

export const metadata = {
  title: copy.privacy.title,
};

export default function PrivacyPage() {
  return (
    <ThemeScope
      theme="unset"
      className="flex min-h-dvh flex-col bg-paper font-rubik text-charcoal antialiased"
    >
      <GuestBrandBar />
      <main className="mx-auto w-full max-w-[560px] flex-1 px-5 pb-16 pt-8 lg:pt-14">
        <h1 className="text-[30px] font-medium leading-tight text-graphite lg:text-[40px]">
          {copy.privacy.title}
        </h1>
        <p className="mt-6 text-copy">
          {copy.privacy.operator}
          <a
            href={`mailto:${copy.privacy.email}`}
            className="ltr-token focus-ring font-medium text-brand-link underline hover:text-brand-hover"
          >
            {copy.privacy.email}
          </a>
        </p>
        <p className="mt-4 text-copy">{copy.privacy.money}</p>
      </main>
      <GuestFooter curve={false} privacyLink={false} />
    </ThemeScope>
  );
}
