import type { Metadata } from "next";
import { headers } from "next/headers";
import { notFound } from "next/navigation";
import { Hero, HowItWorks } from "@/components/registry/Hero";
import { RegistryClient } from "@/components/registry/RegistryClient";
import {
  ClosedRegistrySummary,
  GuestBrandBar,
  GuestFooter,
} from "@/components/registry/RegistryShell";
import { ThemeScope } from "@/components/ui/ThemeScope";
import { getPublicRegistry } from "@/lib/api";
import { copy } from "@/lib/copy";
import { coverIsCustom, coverSrc } from "@/lib/cover";
import { ogImageForCover } from "@/lib/og";
import { themeFromGender } from "@/lib/theme";

type Props = { params: Promise<{ slug: string }> };

/**
 * The Open Graph card for the WhatsApp share, which the PRD calls the
 * highest-traffic surface in the product. This is the entire reason the web app
 * is server-rendered.
 *
 * A closed registry must still return valid, non-error metadata, or the preview
 * dies and the link degrades to a bare URL. An unpublished one is not a case
 * here at all: it never resolves (D30).
 */
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const registry = await getPublicRegistry(slug);

  if (!registry) {
    return { title: copy.shell.notFound, robots: { index: false, follow: false } };
  }

  const title = copy.hero.titleFor(registry.coupleNames);
  const description =
    registry.lifecycle === "closed" ? copy.shell.closed : registry.story;
  const origin = await requestOrigin();

  return {
    title,
    description,
    robots: { index: false, follow: false },
    openGraph: {
      title,
      description,
      type: "website",
      locale: "he_IL",
      images: [
        {
          ...ogImageForCover(coverSrc(registry.cover, slug), origin),
          alt: coverIsCustom(registry.cover) ? title : copy.hero.defaultCoverAlt,
        },
      ],
    },
  };
}

async function requestOrigin(): Promise<string> {
  const headerList = await headers();
  const rawHost =
    headerList.get("x-forwarded-host") ?? headerList.get("host") ?? "localhost:3000";
  const host = rawHost.split(",")[0]?.trim() || "localhost:3000";
  const rawProto = headerList.get("x-forwarded-proto");
  const proto = rawProto
    ? rawProto.split(",")[0]?.trim() || "https"
    : host.startsWith("localhost") || host.startsWith("127.0.0.1")
      ? "http"
      : "https";
  return `${proto}://${host}`;
}

export default async function RegistryPage({ params }: Props) {
  const { slug } = await params;
  const registry = await getPublicRegistry(slug);

  if (!registry) notFound();

  const theme = themeFromGender(registry.babyGender);
  if (registry.lifecycle === "closed") {
    return (
      <ThemeScope theme={theme}>
        <ClosedRegistrySummary registry={registry} heading />
      </ThemeScope>
    );
  }

  return (
    <ThemeScope
      theme={theme}
      as="main"
      className="flex min-h-dvh flex-col overflow-x-clip bg-paper font-rubik text-charcoal antialiased"
    >
      <GuestBrandBar />
      <Hero registry={registry} />
      <HowItWorks intoFilter={registry.items.length > 0} />
      <RegistryClient registry={registry} />
      <GuestFooter />
    </ThemeScope>
  );
}
