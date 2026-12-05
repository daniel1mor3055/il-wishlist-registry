import { GuestBrandBar, GuestFooter } from "@/components/registry/RegistryShell";
import { copy } from "@/lib/copy";

export const metadata = {
  title: copy.privacy.title,
};

function Mailto() {
  return (
    <a
      href={`mailto:${copy.privacy.email}`}
      className="ltr-token focus-ring font-medium text-brand-link underline hover:text-brand-hover"
    >
      {copy.privacy.email}
    </a>
  );
}

export default function PrivacyPage() {
  return (
    <div
      data-theme="unset"
      className="flex min-h-dvh flex-col bg-paper font-rubik text-charcoal antialiased"
    >
      <GuestBrandBar />
      <main className="mx-auto w-full max-w-[560px] flex-1 px-5 pb-16 pt-8 lg:pt-14">
        <h1 className="text-[30px] font-medium leading-tight text-graphite lg:text-[40px]">
          {copy.privacy.title}
        </h1>
        <p className="mt-2 text-lead text-graphite">{copy.privacy.lead}</p>

        {copy.privacy.sections.map((section) => (
          <section key={section.heading} className="mt-8">
            <h2 className="text-title font-medium text-graphite">{section.heading}</h2>
            {section.body ? (
              <p className="mt-2 text-copy">
                {section.body}
                {section.mailto ? (
                  <>
                    {" "}
                    <Mailto />
                  </>
                ) : null}
              </p>
            ) : null}
            {section.list ? (
              <ul className="mt-2 space-y-2 text-copy">
                {section.list.map((entry) => (
                  <li key={entry.lead}>
                    <span className="font-medium text-graphite">{entry.lead}: </span>
                    {entry.text}
                  </li>
                ))}
              </ul>
            ) : null}
          </section>
        ))}

        <p className="mt-10 text-fine text-slate">{copy.privacy.updated}</p>
      </main>
      <GuestFooter curve={false} privacyLink={false} />
    </div>
  );
}
